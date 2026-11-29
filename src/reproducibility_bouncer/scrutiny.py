"""A5b — statistical & methodological scrutiny (opt-in).

Two propose->judge passes behind the --stats and --methodology
flags (specs/methodology-robustness-plan.md):

- ``stat_claim_checks`` replaces reliance on the APA-regex
  ``doc.inline_stats``: the generator flags every unit carrying a
  statistical claim (any phrasing, not just APA reports), then JEV
  checks each claim's test-design match and reporting completeness.

- ``methodology_checks`` is a BARS-inspired forensic pass
  (veg/BARS REVIEW_TEMPLATE.md 7-pillar audit + PROTOCOL.md failure
  taxonomy): the generator proposes candidate defects with cited
  units; JEV adjudicates each one before it becomes a finding.
  Propose -> judge throughout — the LLM never decides severity.

``blind_document`` implements BARS Part-0 t0 de-identification for
the proposer and judge: metadata fields are cleared and author
surnames / the journal name are redacted inside unit texts.
Prompts only ever see numbered units, so clearing the header plus
in-text redaction is the effective boundary.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .auditrecord import (
    AnalysisUnit,
    Document,
    Finding,
    Slot,
    _new_id,
)
from .extract import (
    _PROMPT_BUDGET,
    _cite,
    _cites,
    _numbered,
    _unit_texts,
)
from .llm import LlmError

log = logging.getLogger(__name__)


# same chunk budget as a2 extraction — tune via
# REPRO_EXTRACT_BLOCK_CHARS (kept shared: prompt-size constraints
# are identical for every propose pass)
def _budget() -> int:
    return int(os.environ.get("REPRO_EXTRACT_BLOCK_CHARS")
               or _PROMPT_BUDGET)


_NOUL_SUPPORT = 0.6     # P(substantiated) to accept a proposal
_SCORE_LOW = 0.5        # judged rubric threshold -> warning
_JEV_STATE_CHARS = 60_000  # mirror extract.py: JEV state char cap

_STAT_SECTIONS = {
    "abstract", "methods", "results", "discussion", "captions",
    "supplement",
}
_METHOD_SECTIONS = {
    "abstract", "intro", "methods", "results", "discussion",
    "captions", "supplement",
}

# methodology issue category -> axis (PLAN axes; statistical issues
# feed the same axis as the stat-claim pass)
_CATEGORY_AXIS = {
    "wrong_methods": "methodology",
    "inconsistency": "methodology",
    "statistical": "statistical_rigor",
    "data_bug": "methodology",
}


# ------------------------------------------------------------ blinding


def blind_document(doc: Document) -> Document:
    """Deep copy with identifying metadata cleared and author
    surnames / journal name redacted inside unit texts (BARS
    Part-0 anti-prestige-halo). Propose/judge prompts only contain
    numbered units, so the header strip plus in-text surname
    redaction is the effective boundary. Heuristic: surnames are
    the last whitespace token of each author string, len >= 4 —
    short surnames stay (too many false positives)."""
    d = doc.model_copy(deep=True)
    d.title, d.authors, d.journal, d.year = "", [], "", None
    d.source = {}

    needles = [
        n for n in (
            a.strip().split()[-1] for a in doc.authors)
        if len(n) >= 4
    ]
    if doc.journal and len(doc.journal) >= 4:
        needles.append(doc.journal)
    if not needles:
        return d
    pat = re.compile(
        r"\b(" + "|".join(re.escape(n) for n in needles) + r")\b")
    for sec in d.sections:
        for u in sec.units:
            u.text = pat.sub("[REDACTED]", u.text)
    return d


# -------------------------------------------------------- block split


def _blocks(doc: Document, names: set[str]) -> list[str]:
    """Numbered units for `names`, split at section boundaries when
    over the shared prompt budget. Same splitting rule as
    extract._prompt_blocks without the context-section prelude —
    every flagged/proposed item cites the block it was shown."""
    full = _numbered(doc, names)
    if len(full) <= _budget():
        return [full]
    blocks, cur = [], ""
    for si, sec in enumerate(doc.sections):
        if sec.name not in names:
            continue
        part = f"## section {si} ({sec.name})\n" + "\n".join(
            f"[{si}.{u.index}] {u.text}" for u in sec.units
        )
        if len(cur) + len(part) > _budget() and cur.strip():
            blocks.append(cur)
            cur = ""
        cur += part + "\n"
    if cur.strip():
        blocks.append(cur)
    return blocks


# ------------------------------------------------------------ stat flag


_STAT_SYSTEM = """You flag statistical claims in a scientific paper.
For every unit that reports a statistical result or quantitative
inference — p-values, adjusted p/FDR, correlations, confidence
intervals, fold-changes, odds/hazard ratios, regression or model
fits, model-selection criteria (AIC/BIC), or claims of "no
significant difference" — report:

- unit: source unit id like "2.3"
- test: the named test/method if any (else null)
- stats: the reported statistic(s) exactly as written
- design_cites: unit ids describing the data/design the claim
  draws on (n, paired vs independent, grouping) if shown

Rules: flag ONLY unit ids shown. Quote nothing; cite unit ids.
Reply JSON {"claims": [...]}."""


def _propose_stat_claims(doc: Document, llm) -> list[dict[str, Any]]:
    """Generator pass: every unit with a statistical claim."""
    claims: list[dict[str, Any]] = []
    for bi, block in enumerate(_blocks(doc, _STAT_SECTIONS)):
        try:
            data = json.loads(llm.complete(
                _STAT_SYSTEM,
                "SOURCE UNITS (id = section.unit):\n\n" + block))
        except (json.JSONDecodeError, TypeError) as e:
            log.warning("a5_stats: bad generator JSON (block %d): %s",
                        bi, e)
            doc.coverage_notes.append(
                f"stat-claim flagging block {bi} returned unparseable "
                "output")
            continue
        except LlmError as e:
            log.warning("a5_stats: generator failed on block %d: %s",
                        bi, e)
            doc.coverage_notes.append(
                f"stat-claim flagging skipped block {bi}: {e}")
            continue
        for c in data.get("claims") or []:
            if isinstance(c, dict) and (r := _cite(c.get("unit"), doc)):
                c["unit_ref"] = r
                claims.append(c)
    # dedupe blocks overlap: same unit + same test/stats
    seen, out = set(), []
    for c in claims:
        key = (c["unit_ref"].section, c["unit_ref"].unit_index,
               str(c.get("test")), str(c.get("stats")))
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


def stat_claim_checks(
    doc: Document,
    slots: list[Slot],
    *,
    jev,
    llm,
) -> list[Finding]:
    """--stats: LLM-flagged statistical claims -> JEV design &
    reporting checks -> findings on axis `statistical_rigor`."""
    findings: list[Finding] = []
    if llm is None or not getattr(llm, "enabled", True):
        doc.coverage_notes.append(
            "stat-claim flagging skipped: no generator")
        return findings

    claims = _propose_stat_claims(doc, llm)
    if not claims:
        return findings

    # judge state: claim texts + their design-cited unit texts
    state_units: dict[str, str] = {}
    for c in claims:
        r = c["unit_ref"]
        for ur, t in zip([r, *_cites(c.get("design_cites"), doc)],
                         _unit_texts(
                             doc, [r, *_cites(c.get("design_cites"), doc)])):
            state_units[f"{ur.section}.{ur.unit_index}"] = t
    # cap the judge state — drop least-cited extras first
    while sum(len(t) for t in state_units.values()) > _JEV_STATE_CHARS \
            and state_units:
        state_units.pop(next(reversed(state_units)))

    q: dict[str, dict[str, Any]] = {}
    for i, c in enumerate(claims):
        r = c["unit_ref"]
        unit_key = f"{r.section}.{r.unit_index}"
        q[f"a5_stat_design:{i}"] = {
            "type": "choice",
            "instructions": (
                f"Claim in unit {unit_key}: test "
                f"'{c.get('test')}', stats '{c.get('stats')}'. "
                "Does the test match the described design "
                "(paired vs independent, n, distribution)?"),
            "criteria": {
                "matched": "test matches the design",
                "mismatch": "test does not match the design",
                "unclear": "cannot determine",
            },
        }
        q[f"a5_stat_reporting:{i}"] = {
            "type": "score",
            "instructions": (
                f"Claim in unit {unit_key}: is the statistical "
                "reporting complete — named test, statistic with "
                "df/n, exact or bounded p, effect size or CI, and "
                "multiplicity correction where many tests are "
                "reported?"),
            "criteria": ["0 none", "1 minimal", "2 partial",
                         "3 most", "4 complete"],
        }
    answers = jev.ask(
        {"units": state_units,
         "claims": [{"unit": f"{c['unit_ref'].section}."
                             f"{c['unit_ref'].unit_index}",
                     "test": c.get("test"),
                     "stats": c.get("stats")}
                    for c in claims]},
        q, stage="a5_stats")

    for i, c in enumerate(claims):
        ref = f"document:{doc.id}"
        unit_lbl = f"{c['unit_ref'].section}.{c['unit_ref'].unit_index}"
        a = answers.get(f"a5_stat_design:{i}", {})
        if a.get("choice") == "mismatch":
            findings.append(Finding(
                id=_new_id("finding", f"statdesign:{i}"),
                axis="statistical_rigor", severity="warning",
                subject=[ref],
                mechanism="proposed+judged",
                jev_question_id="a5_stat_design",
                confidence=float(a.get("confidence", 0.5)),
                description=(
                    f"test '{c.get('test')}' in unit {unit_lbl} "
                    "judged mismatched to the described design "
                    f"(stats: {c.get('stats')})"),
            ))
        a = answers.get(f"a5_stat_reporting:{i}", {})
        if "score" in a and a["score"] / 4.0 < _SCORE_LOW:
            findings.append(Finding(
                id=_new_id("finding", f"statrep:{i}"),
                axis="statistical_rigor", severity="warning",
                subject=[ref],
                mechanism="proposed+judged",
                jev_question_id="a5_stat_reporting",
                confidence=float(a.get("confidence", 0.5)),
                description=(
                    f"incomplete statistical reporting in unit "
                    f"{unit_lbl} (score {a['score']}/4: test "
                    f"'{c.get('test')}', stats '{c.get('stats')}')"),
            ))
    return findings


# ---------------------------------------------------- methodology pass


_METHOD_PREAMBLE = """You are a forensic peer reviewer flagging
candidate methodological and statistical defects in a manuscript.
For each candidate issue report:

- cites: unit ids that evidence the defect
- category: wrong_methods | inconsistency | statistical | data_bug
- pillar: 1-7 (checklist below)
- title: one-line name for the defect
- rationale: what the cited units show and why it is a defect
- claim_impact: which headline claim it undermines (if any)
"""

_METHOD_TAXONOMY = """Categories:
1. wrong_methods — the model or test violates the data-generating
   process: i.i.d. violations, pseudoreplication, unidentifiable
   parameterization, circular conditioning, train/test leakage
2. inconsistency — headline claims unsupported by or contradicted
   by the manuscript's own tables/figures/text; shifting
   denominators; asymmetric control interpretation
3. statistical — uncorrected multiple testing, an underpowered
   null reported as absence of effect, inconsistent
   statistic/df/p arithmetic, missing uncertainty propagation
4. data_bug — label misalignment, duplicated samples,
   contamination or carryover, post-hoc threshold or filter tuning

Pillars: (1) scope/framing vs the analysis performed, (2) sampling
bias, leakage, provenance, (3) model specification & internal
consistency, (4) statistical calibration, power, uncertainty,
(5) baselines & symmetric controls, (6) biological/physical
plausibility, (7) reproducibility & numeric sanity checks."""

_METHOD_RULES = """Rules: cite ONLY unit ids shown. Propose only defects the cited
units concretely substantiate — a judge verifies every citation.
Prefer few strong issues over many speculative ones.
Never flag: (a) data placed in controlled-access or consent-
mandated repositories (dbGaP, EGA, UK Biobank, GISAID) with
documented access procedures — ethical privacy protection earns
full availability credit; (b) standard published, versioned
pipelines used with documented parameters — only novel
unreleased software must ship code.
Reply JSON {"issues": [...]}."""

_METHOD_SYSTEM = (
    _METHOD_PREAMBLE + "\n" + _METHOD_TAXONOMY + "\n\n"
    + _METHOD_RULES
)

# Variant B for the proposer eval (plan §3): five specialist
# prompts, each scoped to a category/pillar subset. Category
# labels stay identical to the unified prompt so the same JEV
# adjudication and axis mapping apply — only recall breadth
# differs.
_LENS_FOCUS = {
    "stats": (
        "Focus ONLY on category 3 (statistical) and the "
        "test/design-mismatch parts of wrong_methods — pillar 4 "
        "(calibration, power, uncertainty). Ignore framing, "
        "provenance, and data-integrity concerns."),
    "validity": (
        "Focus ONLY on category 1 (wrong_methods) — pillars 3 and "
        "5: model specification, i.i.d. violations, "
        "pseudoreplication, leakage, unidentifiability, and "
        "analysis-side baselines/comparators. Ignore purely "
        "statistical-reporting gaps and bench-level control "
        "completeness."),
    "provenance": (
        "Focus ONLY on category 4 (data_bug) and pillar 6 "
        "(biological/physical plausibility), plus pillar 2 — "
        "ascertainment bias, temporal/spatial skew, "
        "unacknowledged filtering, sampling/provenance issues "
        "that corrupt inputs. Ignore framing and statistical-"
        "reporting concerns."),
    "claims": (
        "Focus ONLY on category 2 (inconsistency) — pillars 1 and "
        "7: claim-to-evidence mismatches, contradictions with the "
        "manuscript's own results, shifting denominators, and "
        "technical sanity checks — numbers in text that "
        "contradict tables, broken figure/table cross-"
        "references, mislabeled axes, truncated citations. "
        "Ignore validity and data-integrity concerns."),
    "design": (
        "Focus ONLY on bench-side experimental-design "
        "completeness — pillar 5's control half plus pillar 6: "
        "missing or incomplete experimental controls (no "
        "live/dead or viability marker in flow gating, no "
        "isotype/matched/mock controls, no rescue or "
        "complementation construct, single-sgRNA or "
        "single-antibody validation, asymmetric reagent or "
        "strain selection, missing dose-response), and assay "
        "design gaps that make a result uninterpretable. For "
        "omission findings cite the unit describing the assay — "
        "a control not mentioned there counts as omitted. "
        "Ignore statistical tests, framing, and data-integrity "
        "concerns."),
}

_LENS_SYSTEMS = {
    name: _METHOD_PREAMBLE + focus + "\n\n" + _METHOD_TAXONOMY
    + "\n\n" + _METHOD_RULES
    for name, focus in _LENS_FOCUS.items()
}


# Ablation for the proposer eval: four independent unified passes
# at temperature>0 instead of the default 0. Separates "more
# samples of the model" from "different specialist prompts" —
# unified's own prompt is reused verbatim.
_UNIFIED4_TEMPERATURE = 0.7
_UNIFIED4_REPS = 4


def _propose_issues(
    doc: Document, llm, proposer: str = "lenses", rep: int = 0,
) -> list[dict[str, Any]]:
    """Generator pass: candidate defects with cited units.

    `proposer` selects the prompt set — "lenses" (five specialist
    passes per block, merged and deduped downstream; default since
    the Step-2 eval showed ~2.5x confirmed-issue recall at equal
    JEV precision), "unified" (one 7-pillar pass per block), or
    "unified4" (four independent unified passes at temp>
    {_UNIFIED4_TEMPERATURE}; eval-only ablation — the replicate
    marker on the user prompt keeps the response cache from
    collapsing the samples)."""
    if proposer == "unified":
        systems = {"unified": (_METHOD_SYSTEM, None, "")}
    elif re.fullmatch(r"unified\d+(@\S+)?", proposer):
        base, _, t = proposer.partition("@")
        reps_n = int(base[len("unified"):])
        try:
            temp = float(t) if t else _UNIFIED4_TEMPERATURE
        except ValueError as e:
            raise ValueError(
                f"unified4 temperature must be numeric: "
                f"{proposer!r}") from e
        # `rep` enters the suffix so eval replicates and loop
        # rounds actually re-sample — identical suffixes would
        # replay the response cache and make run-to-run stability
        # trivially perfect.
        systems = {
            f"unified_r{i}": (
                _METHOD_SYSTEM, temp,
                f"\n\n(replicate {i + 1} of {reps_n}"
                + (f" — run {rep}" if rep else "")
                + " — propose independently)")
            for i in range(reps_n)
        }
    elif proposer == "lenses":
        systems = {k: (s, None, "") for k, s in _LENS_SYSTEMS.items()}
    else:
        # unknown names used to silently fall through to lenses —
        # fail loudly so "unifiedloop" or a typo can't mislabel a
        # run
        raise ValueError(
            f"unknown methodology proposer: {proposer!r}")
    issues: list[dict[str, Any]] = []
    for bi, block in enumerate(_blocks(doc, _METHOD_SECTIONS)):
        base = "SOURCE UNITS (id = section.unit):\n\n" + block
        for lens, (system, temp, suffix) in systems.items():
            tag = f"block {bi}/{lens}"
            try:
                data = json.loads(llm.complete(
                    system, base + suffix, temperature=temp))
            except (json.JSONDecodeError, TypeError) as e:
                log.warning("a5_methods: bad generator JSON (%s): %s",
                            tag, e)
                doc.coverage_notes.append(
                    f"methodology pass {tag} returned unparseable "
                    "output")
                continue
            except LlmError as e:
                log.warning("a5_methods: generator failed (%s): %s",
                            tag, e)
                doc.coverage_notes.append(
                    f"methodology pass skipped {tag}: {e}")
                continue
            for it in data.get("issues") or []:
                if not isinstance(it, dict):
                    continue
                refs = _cites(it.get("cites"), doc)
                if refs:
                    it["refs"] = refs
                    it["lens"] = lens
                    issues.append(it)
    # dedupe on identical title + cited-unit set
    seen, out = set(), []
    for it in issues:
        key = _issue_key(it)
        if key not in seen:
            seen.add(key)
            out.append(it)
    return out


def _issue_key(it: dict[str, Any]) -> tuple:
    """Dedup key for a proposed issue: normalized title + the
    sorted set of cited units. Shared by `_propose_issues` and the
    `unifiedloop` driver so a proposal re-surfacing in a later
    round is recognized as already seen."""
    return (str(it.get("title")).lower(),
            tuple(sorted((r.section, r.unit_index)
                         for r in it["refs"])))


# Topic buckets for `a5_issue_topic`: the five lens names are
# reused verbatim so a lens x topic contingency table reads
# directly — if the lenses genuinely specialize, lens-produced
# findings should concentrate in their own bucket. The extras
# catch what the lens taxonomy misses.
_TOPICS = {
    "stats": "statistical inference issues — test choice/usage, "
             "multiplicity, power, calibration, uncertainty",
    "validity": "methodological/analysis-design flaws — "
                "pseudoreplication, confounds, leakage, bad "
                "comparators",
    "design": "experimental-design completeness — missing or "
              "incomplete bench-level controls, assay-design gaps",
    "provenance": "data integrity/provenance — corrupted or "
                  "implausible inputs, sampling problems",
    "claims": "claim-evidence mismatch — overinterpretation, "
              "contradicted or unsupported conclusions",
    "reporting": "methods/reporting gaps — missing parameters, "
                 "ambiguous procedures, unauditable detail",
    "data": "data/code availability or access problems",
    "other": "none of the above",
}


def _topic_question(issue: dict[str, Any]) -> dict[str, Any]:
    """JEV choice question assigning a proposed defect to a topic
    bucket (lens names + reporting/data/other). Self-contained
    like `_impact_question` so the eval can annotate serialized
    findings post-hoc."""
    return {
        "type": "choice",
        "instructions": (
            f"Proposed defect '{issue.get('title')}' "
            f"({issue.get('category')}): {issue.get('rationale')} "
            "Which single topic bucket best describes it?"),
        "criteria": _TOPICS,
    }


def _impact_question(issue: dict[str, Any]) -> dict[str, Any]:
    """0-4 JEV score question rating a defect's impact on the
    reliability of the study's reported results. Embeds the issue
    text so the question is self-contained (the eval's annotate
    mode grades serialized findings without the proposal state)."""
    return {
        "type": "score",
        "instructions": (
            f"Proposed defect '{issue.get('title')}' "
            f"({issue.get('category')}): {issue.get('rationale')} "
            "Assume this defect is real. Rate its impact on the "
            "reliability of the study's reported results."),
        "criteria": [
            "0 no reported result affected (cosmetic/editorial)",
            "1 a peripheral detail is affected",
            "2 a secondary result should be softened/rechecked",
            "3 a primary result is compromised",
            "4 the headline conclusion is undermined",
        ],
    }


def methodology_checks(
    doc: Document,
    units: list[AnalysisUnit],
    slots: list[Slot],
    *,
    jev,
    llm,
    proposer: str = "lenses",
    proposals: list[dict[str, Any]] | None = None,
    max_loops: int = 8,
    rep: int = 0,
    stats: dict[str, Any] | None = None,
) -> list[Finding]:
    """--methodology: LLM proposes candidate defects -> JEV verifies
    substantiation + assigns severity -> findings on `methodology`
    (or `statistical_rigor` for statistical-category issues).

    `proposer`: "lenses" five specialist passes (default),
    "unified" one 7-pillar pass, "unifiedN[@T]" N sampled passes,
    or "unifiedloop[@T]" — repeat sampled passes, dedup each
    round, and stop when a round yields only low-impact confirmed
    findings or `max_loops` is hit (r4 showed each sampled round
    draws a near-disjoint finding set, so looping until
    convergence trades determinism for coverage).

    `proposals`: pre-computed output of `_propose_issues` — the
    eval harness passes its own copy so it can count
    confirmed/proposed without a second generator pass.

    `rep`: eval replicate index — forwarded to `_propose_issues`
    so sampled proposers (unifiedN, unifiedloop) re-draw per rep
    instead of replaying the response cache.

    `stats`: optional dict populated with {proposed, rounds} for
    the loop proposer so callers can report marginal yield."""
    if proposals is None:
        if llm is None or not getattr(llm, "enabled", True):
            doc.coverage_notes.append(
                "methodology pass skipped: no generator")
            return []
        if proposer.startswith("unifiedloop"):
            return _loop_checks(
                doc, jev, llm, proposer, max_loops, rep, stats)
        proposals = _propose_issues(
            doc, llm, proposer=proposer, rep=rep)
    if stats is not None:
        stats.update(proposed=len(proposals), rounds=1)
    return _adjudicate_issues(doc, proposals, jev)


# A loop round that contributes no confirmed finding at or above
# this impact threshold is treated as exhausted — same cutoff the
# eval uses for "high impact" counts.
_LOOP_STOP_IMPACT = 3


def _loop_checks(
    doc: Document, jev, llm, proposer: str, max_loops: int,
    rep: int, stats: dict[str, Any] | None,
) -> list[Finding]:
    """`unifiedloop[@T]` — sample one unified pass per round at
    temp T (default 0.7), dedup against all previously seen
    proposals, JEV-adjudicate only the new ones, and stop when a
    round adds no confirmed finding with impact >= 3 or
    `max_loops` rounds ran."""
    _, _, t = proposer.partition("@")
    try:
        temp = float(t) if t else _UNIFIED4_TEMPERATURE
    except ValueError as e:
        raise ValueError(
            f"unifiedloop temperature must be numeric: "
            f"{proposer!r}") from e
    seen: set[tuple] = set()
    findings: list[Finding] = []
    n_proposed, rounds_run = 0, 0
    for rnd in range(max_loops):
        # rep*max_loops offsets the suffix space so a second eval
        # replicate re-draws rather than replaying rep 0's cached
        # proposal responses (same trick as the eval rep param).
        proposals = _propose_issues(
            doc, llm, proposer=f"unified1@{temp}",
            rep=rep * max_loops + rnd)
        n_proposed += len(proposals)
        new = []
        for it in proposals:
            key = _issue_key(it)
            if key not in seen:
                seen.add(key)
                it["lens"] = f"loop{rnd}"
                new.append(it)
        if not new:
            break  # round surfaced nothing new — converged
        rounds_run = rnd + 1
        round_findings = _adjudicate_issues(
            doc, new, jev, priors=findings)
        for f in round_findings:
            f.meta["round"] = rnd
        findings += round_findings
        if not any((f.meta.get("impact_score") or 0) >= _LOOP_STOP_IMPACT
                   for f in round_findings):
            break  # marginal round yielded only low-impact finds
    if stats is not None:
        stats.update(proposed=n_proposed, rounds=rounds_run)
    return findings


def _adjudicate_issues(
    doc: Document, issues: list[dict[str, Any]], jev,
    priors: list[Finding] | None = None,
) -> list[Finding]:
    """One JEV adjudication batch over proposed issues ->
    findings. Shared by `methodology_checks` (single batch) and
    `_loop_checks` (one batch per round).

    `priors`: already-accepted findings from earlier loop rounds —
    new findings citing overlapping units get a JEV `same_as`
    dedup check against them (and against each other)."""
    findings: list[Finding] = []
    if not issues:
        return findings

    q: dict[str, dict[str, Any]] = {}
    state_issues = []
    for i, it in enumerate(issues):
        cited = {
            f"{r.section}.{r.unit_index}": t
            for r, t in zip(it["refs"], _unit_texts(doc, it["refs"]))
        }
        state_issues.append({
            "title": it.get("title"),
            "category": it.get("category"),
            "rationale": it.get("rationale"),
            "cited_units": cited,
        })
        q[f"a5_issue_substantiated:{i}"] = {
            "type": "noul",
            "instructions": (
                f"Proposed defect '{it.get('title')}' "
                f"({it.get('category')}): {it.get('rationale')} "
                "Do the cited units substantiate this specific "
                "defect?"),
        }
        q[f"a5_issue_severity:{i}"] = {
            "type": "choice",
            "instructions": (
                "If substantiated, what severity does this defect "
                "have for the paper's conclusions?"),
            "criteria": {
                "blocking": "headline conclusion likely unsupported "
                            "or a fatal flaw",
                "warning": "material caveat needing re-analysis or "
                           "hedged claims",
                "informational": "minor or stylistic",
            },
        }
        # finer-grained impact rating — the trinary severity above
        # compresses toward "blocking" on serious-issue corpora;
        # this 0-4 score discriminates findings by how much of the
        # reported result set they actually threaten.
        q[f"a5_issue_impact:{i}"] = _impact_question(it)
        q[f"a5_issue_topic:{i}"] = _topic_question(it)
    answers = jev.ask({"issues": state_issues}, q, stage="a5_methods")

    for i, it in enumerate(issues):
        a = answers.get(f"a5_issue_substantiated:{i}", {})
        if a.get("noul", 0.0) < _NOUL_SUPPORT:
            continue
        sev_a = answers.get(f"a5_issue_severity:{i}", {})
        sev = sev_a.get("choice", "warning")
        if sev not in ("blocking", "warning", "informational"):
            sev = "warning"
        cat = str(it.get("category") or "")
        axis = _CATEGORY_AXIS.get(cat, "methodology")
        subject = [
            f"unit:{r.section}.{r.unit_index}" for r in it["refs"]
        ]
        imp = answers.get(f"a5_issue_impact:{i}", {})
        top = answers.get(f"a5_issue_topic:{i}", {})
        findings.append(Finding(
            id=_new_id("finding", f"issue:{i}"),
            axis=axis, severity=sev,
            subject=subject,
            mechanism="proposed+judged",
            jev_question_id="a5_issue_substantiated",
            confidence=float(a.get("confidence", 0.5)),
            meta={
                "substantiated": float(a.get("noul", 0.0)),
                "severity_choice": sev,
                "impact_score": imp.get("score"),
                "impact_confidence": imp.get("confidence"),
                "topic": top.get("choice"),
                "pillar": it.get("pillar"),
                "lens": it.get("lens"),
            },
            description=(
                f"{it.get('title')} [{cat}]: {it.get('rationale')}"
                + (f" — impacts: {it['claim_impact']}"
                   if it.get("claim_impact") else "")),
        ))
    return _jev_dedup(findings, list(priors or []), jev)


def _jev_dedup(
    new: list[Finding], accepted: list[Finding], jev,
) -> list[Finding]:
    """JEV arbitrates semantic duplication for every proposer —
    the exact-title dedup in `_propose_issues` can't catch
    paraphrases, and r5 showed ~90% of sampled-run 'new' finds
    are the same defects re-sliced. For each new confirmed
    finding, candidates = accepted findings sharing >=1 cited
    unit (distinct defects almost never cite overlapping
    evidence, so zero overlap means certainly-new and skips the
    question). JEV picks 'new' or 'same_as_<k>'; on a match the
    new finding is folded into the kept one's
    meta["also_seen_in"] so re-surfaced defects record their
    recurrence instead of inflating the finding count.

    `accepted` is a copy of the caller's prior findings plus
    earlier-kept items from this batch — the same object is
    mutated to annotate cross-round recurrence."""
    keep: list[Finding] = []
    q: dict[str, dict[str, Any]] = {}
    cand_of: dict[str, list[Finding]] = {}
    pending: list[tuple[str, Finding]] = []
    for f in new:
        us = set(f.subject)
        cands = [p for p in accepted + keep if us & set(p.subject)]
        if not cands:
            keep.append(f)
            continue
        qid = f"a5_issue_duplicate:{len(pending)}"
        cand_of[qid] = cands
        pending.append((qid, f))
        q[qid] = {
            "type": "choice",
            "instructions": (
                f"A newly proposed defect: '{f.description}'. "
                "Does it restate an already-accepted defect?"),
            "criteria": {
                "new": "distinct defect — not covered by any of "
                       "the already-accepted findings",
                **{f"same_as_{k}": c.description.split(" [")[0][:150]
                   for k, c in enumerate(cands)},
            },
        }
    if q:
        state = {"dedup": [
            {"title": f.description.split(" [")[0],
             "known": [c.description.split(" [")[0]
                      for c in cand_of[qid]]}
            for qid, f in pending]}
        ans = jev.ask(state, q, stage="a5_methods")
        for qid, f in pending:
            ch = ans.get(qid, {}).get("choice")
            cands = cand_of[qid]
            hit = None
            if (isinstance(ch, str) and ch.startswith("same_as_")
                    and ch[len("same_as_"):].isdigit()):
                k = int(ch[len("same_as_"):])
                if k < len(cands):
                    hit = cands[k]
            if hit is None:  # "new", missing, or invalid -> keep
                keep.append(f)
            else:
                hit.meta.setdefault("also_seen_in", []).append({
                    "title": f.description.split(" [")[0],
                    "lens": f.meta.get("lens"),
                    "round": f.meta.get("round")})
    return keep
