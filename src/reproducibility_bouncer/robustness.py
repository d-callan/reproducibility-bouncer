"""A6b — perturbation trials (--robustness).

Spec: specs/methodology-robustness-plan.md §4. Empirically tests
whether the paper's headline conclusions survive JEV-validated
analytical substitutions — different tool, same estimand (e.g.
DESeq2→edgeR), not mere stringency tweaks that predictably rescale.

Gate = the A6 gate plus a baseline prerequisite: some baseline A6 run
must have reached M3 with produced values (same audit, or a saved one
via --from-audit). Without a baseline, execution failure can't be
distinguished from analytical fragility — an unrunnable variant is
`unchecked`, never fragility evidence.

Planner scope is grounded-only for now: every variant must substitute
the declared value of a real bound slot (clean attribution; free-form
proposals are dropped). Proposals are JEV-validated
(a6_perturbation_defensible) before an Orbit run is spent.
"""

from __future__ import annotations

import json
import logging
import statistics
from pathlib import Path
from typing import Any

from .auditrecord import (
    AnalysisUnit,
    Audit,
    Finding,
    Perturbation,
    ReproRun,
    RobustnessSummary,
    Slot,
    _new_id,
)
from . import orbit, reproduce

log = logging.getLogger(__name__)

# slots whose declared value an agent could realistically substitute:
# tools/methods/params. Input slots (datasets, references) are NOT
# perturbable — swapping the data tests something else entirely.
_PERTURBABLE = {"software", "parameter", "reference_genome",
                "versioned_identifier", "other"}

_DEFENSIBLE_MIN = 0.5


# ------------------------------------------------------------ gate


def baseline_run(audit: Audit) -> ReproRun | None:
    """Best baseline: a baseline-kind run that reached M3 with at least
    one produced value. `pass` preferred over `indeterminate`."""
    cands = [
        r for r in audit.runs
        if r.kind == "baseline"
        and r.status in ("pass", "indeterminate")
        and any(c.produced is not None for c in r.concordance)
    ]
    passes = [r for r in cands if r.status == "pass"]
    if passes:
        return passes[0]
    return cands[0] if cands else None


def gate_robustness(audit: Audit) -> dict[str, Any]:
    """A6 gate + baseline prerequisite. `no-baseline` predicts an M3
    stall class for the summary (never a reproduction stall — A6b runs
    don't exist yet)."""
    g = reproduce.gate(audit)
    failed = list(g["failed_criteria"])
    stall = dict(g["expected_stall"])
    if baseline_run(audit) is None:
        failed.append("no-baseline")
        stall["no-baseline"] = "M3"
    return {
        "passed": not failed,
        "failed_criteria": failed,
        "expected_stall": stall,
        "detail": g["detail"],
    }


# ------------------------------------------------------------ planner


def _perturbable_slots(unit: AnalysisUnit,
                       slots: dict[str, Slot]) -> list[Slot]:
    out = []
    for ref in unit.methods + unit.inputs:
        s = slots.get(ref)
        if s is None or s.slot_type not in _PERTURBABLE:
            continue
        if s.declared_value:
            out.append(s)
    return out


_PLAN_SYSTEM = (
    "You propose robustness variants for a reproduction audit. For the "
    "analysis unit described below, propose up to {k} DEFENSIBLE "
    "analytical substitutions — a different tool/method that estimates "
    "the SAME quantity (e.g. DESeq2→edgeR, HISAT2→STAR, an alternative "
    "normalization or multiple-testing method). Each variant MUST "
    "substitute exactly one slot listed below — copy its slot id "
    "verbatim. Do NOT propose stringency/threshold changes "
    "(q<0.01→0.05, larger n, different p cutoff): they predictably "
    "rescale results and test nothing about methodological fragility. "
    "Do NOT swap the input data. Reply ONLY with JSON: "
    '{{"variants":[{{"slot_id":"…","axis_of_variation":"short label",'
    '"to_value":"the substitute","justification":"why defensible"}}]}}'
)


def _plan_prompt(unit: AnalysisUnit, slots: dict[str, Slot],
                 k: int) -> tuple[str, str]:
    subst = [
        {"slot_id": s.id, "name": s.name, "type": s.slot_type,
         "declared_value": s.declared_value}
        for s in _perturbable_slots(unit, slots)
    ]
    user = json.dumps({
        "unit": unit.id,
        "claims": [c.text for c in unit.claims],
        "outputs": [{"result_key": o.result_key,
                     "expected": o.expected} for o in unit.outputs],
        "substitutable_slots": subst,
    }, indent=2)
    return _PLAN_SYSTEM.format(k=k), user


def propose_perturbations(audit: Audit, *, llm, jev=None, k: int = 3
                          ) -> list[Perturbation]:
    """LLM proposes grounded variants per headline unit; JEV validates
    defensibility (noul >= _DEFENSIBLE_MIN). Ungrounded proposals —
    slot_id naming a slot that isn't substitutable for this unit — are
    dropped before validation, same pattern as materialize's
    hallucinated-vocabulary drop."""
    slots = {s.ref(): s for s in audit.slots}
    slots_by_id = {s.id: s for s in audit.slots}
    headline = [u for u in audit.units if u.headline] or audit.units
    perts: list[Perturbation] = []
    for u in headline:
        substitutable = {s.id for s in _perturbable_slots(u, slots)}
        if not substitutable:
            continue
        system, user = _plan_prompt(u, slots, k)
        try:
            raw = json.loads(llm.complete(system, user))
        except Exception as e:
            log.warning("perturbation planner bad JSON (unit %s): %s",
                        u.id, e)
            continue
        for v in raw.get("variants") or []:
            sid = str(v.get("slot_id") or "")
            to_val = str(v.get("to_value") or "").strip()
            # grounded required: the variant must name a substitutable
            # slot and actually change its value
            if sid not in substitutable or not to_val:
                continue
            s = slots_by_id[sid]
            if to_val == s.declared_value:
                continue
            perts.append(Perturbation(
                id=_new_id("perturbation", f"{u.id}:{sid}:{to_val}"),
                unit_id=u.ref(),
                axis_of_variation=str(v.get("axis_of_variation") or ""),
                slot_ref=s.ref(),
                from_value=s.declared_value or "",
                to_value=to_val,
                justification=str(v.get("justification") or ""),
            ))
    if jev is not None and perts:
        _validate_perts(audit, perts, jev)
    return perts


def _validate_perts(audit: Audit, perts: list[Perturbation],
                    jev) -> None:
    q = {}
    for p in perts:
        slot = audit.find(p.slot_ref or "")
        q[f"a6_perturbation_defensible:{p.id}"] = {
            "type": "noul",
            "instructions": (
                f"A reproduction audit proposes re-running an analysis "
                f"with slot '{getattr(slot, 'name', '?')}' changed from "
                f"'{p.from_value}' to '{p.to_value}' "
                f"(axis: {p.axis_of_variation}; "
                f"justification: {p.justification}). Is this a "
                f"defensible, non-strawman analytical alternative that "
                f"estimates the same quantity — i.e. would a reasonable "
                f"reviewer accept either choice? Also reply with a "
                f"'category' field: equivalent_tool | "
                f"equivalent_method | param_alternative | "
                f"threshold_tweak | strawman | non_equivalent."
            ),
        }
    state = {
        "units": {u.id: {"claims": [c.text for c in u.claims],
                         "result_keys": [o.result_key
                                         for o in u.outputs]}
                  for u in audit.units},
    }
    answers = jev.ask(state, q, stage="a6_robust")
    for p in perts:
        a = answers.get(f"a6_perturbation_defensible:{p.id}", {})
        p.defensible_conf = float(a.get("noul", 0.0))
        p.category = a.get("category")
        p.status = ("validated"
                    if p.defensible_conf >= _DEFENSIBLE_MIN
                    else "rejected")


# ------------------------------------------------------------ runs


def stage_perturbation(audit: Audit, workdir: Path,
                       pert: Perturbation) -> None:
    workdir.mkdir(parents=True, exist_ok=True)
    reproduce.stage(audit, workdir)
    (workdir / "perturbation_spec.json").write_text(json.dumps({
        "unit": pert.unit_id,
        "axis_of_variation": pert.axis_of_variation,
        "slot": pert.slot_ref,
        "from_value": pert.from_value,
        "to_value": pert.to_value,
        "justification": pert.justification,
    }, indent=2))


def build_perturb_prompt(audit: Audit, pert: Perturbation) -> str:
    return reproduce.build_prompt(audit) + (
        "\nIMPORTANT — this is a ROBUSTNESS VARIANT run: the baseline "
        "reproduction already succeeded. Reproduce the headline "
        "analyses as instructed above EXCEPT apply the single "
        "substitution in `perturbation_spec.json`: use the `to_value` "
        "where the named slot's declared value would otherwise be "
        "used. Everything else stays identical. Report produced values "
        "under the SAME result_keys as the baseline run. If the "
        "substituted tool/method cannot be made to work, report "
        "milestones honestly — an unrunnable variant is itself a "
        "finding, not something to paper over.\n"
    )


def run_trials(
    audit: Audit,
    perts: list[Perturbation],
    *,
    jev=None,
    invoke=orbit.run_orbit,
    argv: list[str] | None = None,
    orbit_version: str = "",
    pi_version: str = "",
    timeout_s: int = orbit.RUN_TIMEOUT_S,
) -> list[ReproRun]:
    """One Orbit run per JEV-validated perturbation, mirroring
    reproduce.run_full's workdir/marker discipline. Gate-blocked
    trials are recorded as predicted stalls, one per perturbation."""
    g = gate_robustness(audit)
    models = reproduce._models()
    base = orbit.runs_dir() / f"audit-{audit.id}-robust"
    runs: list[ReproRun] = []

    def _mk_run(i: int) -> ReproRun:
        return ReproRun(
            id=_new_id("repro_run", f"{audit.id}:robust:{i}"),
            k_index=i, kind="perturbation",
            perturbation_ref=perts[i].ref() if i < len(perts) else None,
            model=models[i % len(models)],
            orbit_version=orbit_version, pi_version=pi_version,
            gate={"passed": g["passed"],
                  "failed_criteria": g["failed_criteria"],
                  "expected_stall": g["expected_stall"]},
        )

    if not g["passed"]:
        for i in range(len(perts)):
            r = _mk_run(i)
            r.status = "gate_blocked"
            runs.append(r)
        return runs

    for i, pert in enumerate(perts):
        workdir = base / f"perturb{i}"
        session_dir = workdir / "sessions"
        stage_perturbation(audit, workdir, pert)
        run = _mk_run(i)
        run.workdir = str(workdir)
        run.session_dir = str(session_dir)
        prompt = build_perturb_prompt(audit, pert)
        runs.append(reproduce.execute_run(
            audit, run, prompt, workdir, session_dir,
            jev=jev, invoke=invoke, argv=argv, timeout_s=timeout_s,
        ))
    return runs


# ------------------------------------------------------------ summary


def _flipped(c, base_prod: dict[str, Any],
             base_verdicts: dict[str, str]) -> bool:
    """A produced value counts as a flip when it sign-reverses vs the
    baseline-produced value, or when the variant's own tolerance
    concordance says 'mismatch' where the baseline run said 'match' —
    under the paper's own tolerance the variant no longer reproduces.
    Documented simplification: numeric flip-detection is sign-level,
    not a formal significance test."""
    pv = c.produced
    bv = base_prod.get(c.result_key)
    if isinstance(bv, (int, float)) and isinstance(pv, (int, float)):
        if bv and pv and (bv < 0) != (pv < 0):
            return True
    if (c.verdict == "mismatch"
            and base_verdicts.get(c.result_key) == "match"):
        return True
    return False


def summarize(audit: Audit, perts: list[Perturbation],
              trials: list[ReproRun], *, jev=None,
              tau: int = 3) -> RobustnessSummary:
    baseline = baseline_run(audit)
    base_prod = {
        c.result_key: c.produced
        for c in (baseline.concordance if baseline else [])
        if c.produced is not None
    }
    base_verdicts = {
        c.result_key: c.verdict
        for c in (baseline.concordance if baseline else [])
    }
    expected = {
        o.result_key: (o.expected or {}).get("value")
        for u in audit.units for o in u.outputs
    }

    n_runnable = 0
    n_unchecked = 0
    n_flip_runs = 0
    n_checked_keys = 0
    n_flip_keys = 0
    devs: list[float] = []
    for run in trials:
        ms = {m.m: m.status for m in run.milestones}
        if (run.status in ("gate_blocked", "error")
                or ms.get("M3") != "reached"):
            n_unchecked += 1
            continue
        n_runnable += 1
        run_flipped = False
        for c in run.concordance:
            if c.verdict == "unchecked":
                continue
            n_checked_keys += 1
            if _flipped(c, base_prod, base_verdicts):
                n_flip_keys += 1
                run_flipped = True
            # rel dev vs baseline produced, falling back to reported
            ref = base_prod.get(c.result_key)
            if ref is None:
                ref = expected.get(c.result_key)
            if (isinstance(ref, (int, float)) and ref != 0
                    and isinstance(c.produced, (int, float))):
                devs.append(abs(c.produced - ref) / abs(ref))
        n_flip_runs += int(run_flipped)

    qualitative = None
    if jev is not None and n_runnable:
        q = {}
        for i, run in enumerate(t for t in trials
                                if t.status
                                in ("pass", "fail", "indeterminate")):
            prod = {c.result_key: c.produced
                    for c in run.concordance
                    if c.produced is not None}
            if prod:
                q[f"a6_robust_holds:{i}"] = {
                    "type": "noul",
                    "instructions": (
                        f"A robustness variant of this analysis "
                        f"produced {prod}; the baseline/reported "
                        f"values are {base_prod or expected}. Do the "
                        f"headline conclusions still hold under the "
                        f"variant?"
                    ),
                }
        if q:
            answers = jev.ask(
                {"claims": [c.text for u in audit.units
                            for c in u.claims]},
                q, stage="a6_robust")
            nouls = [float(a.get("noul", 0.0))
                     for a in answers.values() if a]
            qualitative = (sum(nouls) / len(nouls)) if nouls else None

    s = RobustnessSummary(
        n_proposed=len(perts),
        n_validated=sum(p.status == "validated" for p in perts),
        n_rejected=sum(p.status == "rejected" for p in perts),
        n_runnable=n_runnable,
        n_unchecked=n_unchecked,
        n_flip_runs=n_flip_runs,
        flip_rate=(n_flip_keys / n_checked_keys)
        if n_checked_keys else 0.0,
        median_rel_dev=statistics.median(devs) if devs else None,
        max_rel_dev=max(devs) if devs else None,
        qualitative_holds=qualitative,
    )
    if n_runnable == 0:
        s.verdict = "unchecked"
    elif n_flip_keys > 0:
        s.verdict = "fragile"
    elif n_runnable < tau:
        s.verdict = "warning"
    else:
        s.verdict = "ok"
    return s


def _summary_finding(audit: Audit, s: RobustnessSummary) -> Finding:
    sev = {"fragile": "blocking", "warning": "warning",
           "ok": "informational", "unchecked": "informational",
           }[s.verdict]
    return Finding(
        id=_new_id("finding", f"{audit.id}:robustness"),
        axis="robustness", severity=sev, mechanism="deterministic",
        subject=[u.ref() for u in audit.units if u.headline],
        description=(
            f"A6b robustness: {s.n_validated} validated variants, "
            f"{s.n_runnable} runnable, {s.n_flip_runs} runs flipped a "
            f"headline result_key (flip_rate={s.flip_rate:.2f}, "
            f"max_rel_dev={s.max_rel_dev}); verdict={s.verdict}"
        ),
        suggestion=(
            "Headline conclusion is fragile to a defensible analytical "
            "choice — report sensitivity analyses or justify the "
            "declared method." if s.verdict == "fragile" else ""
        ),
    )


# ------------------------------------------------------------ driver


def run_robustness(
    audit: Audit,
    *,
    k: int = 3,
    jev=None,
    llm=None,
    invoke=orbit.run_orbit,
    argv: list[str] | None = None,
    orbit_version: str = "",
    pi_version: str = "",
    timeout_s: int = orbit.RUN_TIMEOUT_S,
    tau: int = 3,
) -> list[ReproRun]:
    """Gate -> planner -> JEV validation -> trials -> summary.
    Appends Perturbation records, perturbation-kind ReproRuns and the
    RobustnessSummary (+ a robustness-axis finding) to `audit`."""
    g = gate_robustness(audit)
    perts: list[Perturbation] = []
    if g["passed"] and llm is not None and llm.enabled:
        perts = propose_perturbations(audit, llm=llm, jev=jev, k=k)
    elif not g["passed"]:
        log.info("robustness gate failed: %s", g["failed_criteria"])
    audit.perturbations.extend(perts)
    trials = run_trials(
        audit, [p for p in perts if p.status == "validated"],
        jev=jev, invoke=invoke, argv=argv,
        orbit_version=orbit_version, pi_version=pi_version,
        timeout_s=timeout_s,
    )
    audit.runs.extend(trials)
    audit.robustness = summarize(
        audit, perts, trials, jev=jev, tau=tau)
    audit.findings.append(_summary_finding(audit, audit.robustness))
    audit.meta.setdefault("stages_run", []).append("a6_robust")
    return trials
