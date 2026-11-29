# Methodology, Statistics & Perturbation Robustness — implementation plan

Drafted 2026-11-25; decisions confirmed by the user same day.
Companion docs: `specs/data-model.md`, `specs/jev-questions.md`,
`PLAN.md` (A0–A7 pipeline). Source of inspiration for the review
rubric: `veg/BARS` `REVIEW_TEMPLATE.md` (7-pillar audit checklist,
1–10 rubric, claim tags) and `PROTOCOL.md` (failure taxonomy).

## 0. Confirmed decisions

- **Default `reprobouncer audit <input>` = reproducibility only**:
  the existing static A0–A5 pipeline (artifact access, input binding,
  sample metadata, methods placement, executability,
  result-verifiability-reporting). Verdict stays `NA` unless
  `--reproduce`/`--full` runs Orbit.
- **New passes are opt-in via separate boolean flags** — no
  `--checks a,b,c` list:
  - `--stats` — LLM stat-claim flagging + JEV design/consistency checks
  - `--methodology` — BARS-inspired conceptual issue proposer → JEV gate
  - `--reproduce` (alias for existing `--full`; A6 Orbit baseline runs)
  - `--robustness` — A6b perturbation trials (requires a baseline)
- **Blinding on by default** for the stats/methodology proposer
  (strip title, authors, affiliations, journal, year, DOI/PMCID before
  the text reaches the generator — BARS `t_0` de-identification).
  **`--no-blind`** keeps the flag available so we can later measure
  blinding's impact on evals.
- **Build order**: Step 1 (flagger + proposer→JEV + axes + flags) →
  Step 2 (proposer-variant evals) → Step 3 (perturbation harness).

## 1. `--stats`: LLM stat-claim flagging (replaces regex reliance)

Problem: `document._inline_stats` only catches APA-style
`t(12)=3.4, p=.002`; bio papers rarely write that, so `inline_stats`
is usually empty and `a5_test_design` never fires.

Design — same chunked `[sec.unit]` block machinery as `extract.py`
(`_prompt_blocks`, `REPRO_EXTRACT_BLOCK_CHARS`, per-block failure →
coverage note):

- **Propose (generator)**: chunk sections `results`, `methods`,
  `abstract`, `discussion`, `captions`, `supplement`; ask for every
  unit carrying a statistical claim or quantitative inference:
  p-values, adjusted p/FDR, correlations, CIs, fold-changes,
  OR/HR, regression/model fits, AIC/BIC, "no significant
  difference" / null-claim phrasing. Each item:
  `{unit_ref, test_or_method, reported_stats, design_context_refs[]}`
  — cites `[sec.unit]` ids exactly like A2, verbatim verified.
- **JEV-direct fast path**: when the numbered doc fits inside
  `_JEV_STATE_CHARS` (60k), JEV may answer `a5_test_design` directly
  over the full state; when larger, the propose→judge path is used.
- **Verify (JEV)**: per flagged claim, state = flagged sentence +
  linked methods/design units; questions:
  - `a5_test_design` (existing): does the named test match the
    described design (paired vs independent, n, distribution)?
  - `a5_stat_reporting` (new): multiplicity correction present?
    effect size / uncertainty reported? null stated as
    "no difference" vs "no evidence"?
- Findings land on new axis `statistical_rigor`,
  `mechanism="proposed+judged"`, `source_units` citations on the
  subject refs, `confidence` from JEV.
- `doc.inline_stats` (regex) stays as a *deterministic supplement* —
  APA hits are still checked even if the LLM misses one, and it costs
  nothing. a5_test_design's population becomes `inline_stats ∪
  LLM-flagged claims` (deduped by unit_ref).

## 2. `--methodology`: conceptual issue proposer → JEV gate

Propose→judge discipline throughout (like A4 `proposed+judged` in
`materialize._propose_groups`): the LLM flags candidates, JEV decides
whether each is real.

### Stage A — blinding (default on, `--no-blind` to disable)

`document`-level helper produces a blinded copy for the proposer:
replace title/authors/affiliations/journal/year/DOI/PMCID with
`[REDACTED FOR BLINDED REVIEW]` (BARS Part 0). The `Audit.document`
record keeps full provenance; blinding only affects generator/JEV
prompt text.

### Stage B — propose (generator, chunked over full text + supplements
### + A2 unit manifests)

Prompt encodes the BARS 7-pillar checklist + `PROTOCOL.md` failure
taxonomy. Each proposed issue:
`{cites: ["sec.unit"...], category, pillar, claim_impact, rationale}`

Categories (from PROTOCOL.md §2):
1. Wrong methods / model invalidity — i.i.d. violations,
   pseudoreplication, unidentifiability, circular conditioning,
   train/test leakage
2. Fatal inconsistencies — headline claims unsupported by or
   contradicted by own tables/figures, shifting denominators,
   asymmetric control interpretation
3. Statistical failures — uncorrected multiplicity, underpowered
   null-as-evidence, inconsistent stat/df/p arithmetic
4. Code & data bugs — label misalignment, duplicated rows,
   contamination/carryover, post-hoc threshold tuning

Claim tags (BARS): `Well Supported | Moderately Supported | Fragile |
Overstated | Methodologically Flawed` — applied per headline claim,
not globally.

### Stage C — adjudicate (JEV `a5_conceptual_issue`)

Per proposal, state = verbatim cited `[sec.unit]` texts + the unit's
slot manifest (compact, well under the state cap):
1. `noul`: "Do the cited units substantiate this specific defect?"
   — drops unverifiable proposals.
2. `choice`: severity (`blocking|warning|informational`) + category
   confirmation.

Survivors → `Finding{axis="methodology"|"statistical_rigor",
mechanism="proposed+judged", jev_question_id="a5_conceptual_issue",
severity, subject=[cited unit refs], confidence}`.

## 3. BARS harness — what it actually is, and the proposer eval

Correction on the earlier sketch: `veg/BARS/harness` contains **four
cohort-specific variants of one 7-pillar single-agent reviewer**
(`forensic-`, `anon-`, `secular-`, `open-reviewer.md`) — not four
specialist axes agents. All score `Rigor/3.5 + Claims/2.5 +
Biology/2.0 + Reproducibility/2.0` per `REVIEW_TEMPLATE.md`.

We can still test whether **specialist proposers** beat one unified
proposer:

- **Variant A**: single chunked proposer covering all 7 pillars.
- **Variant B**: four focused proposers — (1) statistical design &
  uncertainty, (2) model validity/leakage/controls, (3) data
  provenance & biological plausibility, (4) claim-to-evidence &
  internal consistency — then dedup/merge → same JEV gate.

### Eval (Step 2, before defaulting Variant B)

Corpus: `livny` (known truth), `blasi` (naive), + small slice of
BARS `PROTOCOL.md` Cohort A (known-flawed) / Cohort B (controls).
Conditions: A vs B × blinded vs unblinded.
Metrics: JEV-confirmed precision, known-defect recall, cross-run
stability (issue-set Jaccard), cost/latency. Ship B only if
JEV-confirmed F1 meaningfully beats A.

**Outcome (2026-11-25/26, `evals/results/proposer_r2_NOTES.md`):**
Variant B (`lenses`) beat A (`unified`) — ~2.5x JEV-confirmed
recall at equal-or-better precision — and **`lenses` is the
default** for `--methodology-proposer`. A `unified4` ablation
(4 independent unified passes at temp 0.7) then showed the gain
is mostly **sampling, not specialization**: unified4 produced
~1.8x lenses' confirmed findings at ~equal precision and ~4x
lower wall time — but is non-deterministic, so `lenses` stays
default unless that trade is accepted explicitly. A 0-4
`a5_issue_impact` JEV question (added with `Finding.meta`)
grades confirmed findings by reliability impact — unified4's
extra findings were NOT diluted (same ~3.3 mean, ~75% high
impact as lenses). `a5_issue_topic` buckets each finding
(stats/validity/provenance/claims/reporting/data/other); a
lens×topic cross-tab confirms the specialists DO specialize
(84/55/47/32% diagonal) — but a unified4 temp sweep
(`unified4@{0.3,0.7,1.0}`, evals/results/proposer_r3.jsonl)
shows every temp out-finds lenses 1.6-1.8x with 1.3-1.9x more
high-impact issues at ~equal precision; temp 0.7 maximizes
yield. A `--reps 2` run (proposer_r4.jsonl, rep-aware unified4
suffix) then measured the determinism cost directly: lenses'
confirmed finding sets are identical across reps (Jaccard 1.0)
while unified4@0.7's are near-disjoint (title-J ~0, token-J
~0.36) — sampling trades a stable audit checklist for yield,
so `lenses` remains the default on determinism grounds. The
`unifiedloop[@T]` proposer (sample->dedup->JEV rounds, stop on a
round of only <3-impact finds, `--methodology-max-loops` cap)
therefore did NOT converge: all 4 cells in
evals/results/proposer_loop1.jsonl hit the 8-round cap with
roughly flat marginal yield (14-17 new confirmed finds in round
7 vs 12-18 in round 0, mean impact ~2.94 throughout, ~90% of
later-round finds distinct by token-J 0.6) — the temp-0.7
finding distribution far exceeds one 4-pass sample, so the
loop's real stop is the cap, not convergence. Open
items:
K>=2 reps for Jaccard, BARS cohort labels for real defect
recall, rerun of cells that lost calls to TACC 504s.

## 4. `--robustness`: A6b perturbation trials (Step 3)

Current `a5_robustness` (0–4 score) only asks whether sensitivity
analyses were **reported**. Rename semantics: keep it as
`robustness_reporting` / informational under `--stats`; the real
`robustness` axis is empirical.

Mirrors `reproduce.py`:

1. **Gate**: same A6 gate (public inputs, no blocking questions)
   **plus baseline prerequisite** — a successful baseline
   reproduction (same audit's A6 run reaching M3, or
   `--from-audit <baseline.json>` reusing a saved run/workdir).
   Without a baseline we can't distinguish execution failure from
   analytical fragility.
2. **Perturbation plan (LLM proposes → JEV validates)**:
   per headline AnalysisUnit, propose K (default 5) defensible,
   domain-appropriate analytical alternatives — e.g. RNA-seq DE:
   DESeq2 vs edgeR vs limma-voom; aligner/quantifier swaps;
   alternative filtering, FDR method, covariate set, or seed.
   `a6_perturbation_defensible` (JEV `noul` + category) rejects
   strawmen/non-equivalents before burning Orbit runs.
3. **K Orbit runs**: isolated workdir + staged baseline bundle +
   `perturbation_spec.json` `{axis_of_variation, substitution,
   justification}`; same `REPRO_RESULT:` contract, same result_keys.
4. **RobustnessSummary** (new record) feeding axis `robustness`:
   - execution rate (defensible variants reaching M3/M4; `unchecked`
     never counts as robust)
   - direction/significance flip rate across headline result_keys
   - quantitative spread: median & max relative deviation vs.
     baseline/reported
   - qualitative concordance (JEV): do primary conclusions hold?
   - Gate: `ok` = conclusions stable over ≥τ variants; `warning` =
     numeric sensitivity w/o conclusion flip or <τ runnable;
     `blocking`/`fragile` = headline conclusion flips under a
     JEV-validated defensible choice.

## 5. Axes & CLI surface

`Finding.axis` and `report.AXES` extend to:

| axis | stage | CLI |
|---|---|---|
| artifact_access, input_binding, sample_metadata, methods_placement, executability, result_verifiability | A3–A5 (default) | `audit <input>` |
| `statistical_rigor` | a5_stats | `--stats` |
| `methodology` | a5_methods | `--methodology` |
| result_verifiability (empirical) + self_sufficiency | a6 | `--reproduce`/`--full` |
| `robustness` | a6_robust | `--robustness` |

- `_axis_domain` maps the new axes to their stage ids; axes whose
  stage didn't run already render `unchecked` — targeted runs are
  self-describing.
- `verdict` stays `NA` whenever `--reproduce` wasn't run.
  `--robustness` produces an independent `robustness` summary block —
  it never alters the reproduction PASS/FAIL.
- `--from-audit <path>`: load a saved `{audit, report}` JSON to skip
  A0–A6 and go straight to robustness trials.
- `--no-blind`: disable the Part-0 de-identification for
  `--stats`/`--methodology` prompts (default: blinded).

## 6. Test plan per step

- Step 1: unit tests for stat-claim flagging (FakeLlm proposes,
  JEV mock verifies), blinding helper, dedup vs inline_stats, new
  axes `unchecked` vs fired, CLI flag routing. End-to-end static run
  on livny/blasi fixtures (mock JEV) asserting `statistical_rigor`
  and `methodology` findings carry `proposed+judged` mechanism +
  unit citations.
- Step 2: `evals/` script producing a precision/recall/stability
  table across the 4 conditions; results doc committed.
- Step 3: perturbation planner tests (strawman rejected, defensible
  accepted), Orbit-run mapping tests reusing `invoke=` injection,
  RobustnessSummary aggregation tests.
