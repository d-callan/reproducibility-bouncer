"""A6b perturbation-trial tests (specs/methodology-robustness-plan.md §4)."""
import json

import pytest

from reproducibility_bouncer import robustness
from reproducibility_bouncer.auditrecord import (
    AnalysisUnit,
    Artifact,
    Audit,
    BoundInstance,
    Concordance,
    Identifier,
    Milestone,
    OutputSpec,
    Perturbation,
    ReproRun,
    Resolved,
    Slot,
)
from reproducibility_bouncer.clients import ClientError
from reproducibility_bouncer.reproduce import verdict_stats


def _artifact(avail="public", ident="GSE1"):
    return Artifact(
        id="a1", kind="dataset",
        identifier=Identifier(family="accession", raw=ident,
                              normalized=ident),
        resolved=Resolved(repo="geo", object_id=ident, version="",
                          url="u"),
        availability=avail,
    )


def _audit():
    a = Audit(id="aud1", mode="published")
    a.units = [AnalysisUnit(
        id="u1", headline=True,
        outputs=[OutputSpec(result_key="fig1.a", kind="scalar",
                            expected={"value": 2.0})],
        inputs=["slot:s1"], methods=["slot:s2"],
    )]
    s1 = Slot(id="s1", unit_id="analysis_unit:u1", name="reads",
              slot_type="dataset", declared_value="GSE1")
    s1.bound_instance = BoundInstance(
        artifact_id="artifact:a1", instance="")
    s2 = Slot(id="s2", unit_id="analysis_unit:u1", name="de_method",
              slot_type="software", declared_value="DESeq2")
    a.slots = [s1, s2]
    a.artifacts = [_artifact()]
    a.meta["stages_run"] = ["a0", "a1", "a2", "a3", "a4", "a5", "a6"]
    return a


def _baseline(status="indeterminate", produced=2.0, verdict="match"):
    r = ReproRun(id="base1", kind="baseline", status=status)
    r.milestones = [
        Milestone(m=m, status="reached") for m in ("M1", "M2", "M3")
    ] + [Milestone(m="M4",
                   status="reached" if status == "pass" else "unchecked")]
    r.concordance = [Concordance(
        result_key="fig1.a", expected=2.0, produced=produced,
        verdict=verdict)]
    return r


def _audit_with_baseline():
    a = _audit()
    a.runs = [_baseline()]
    return a


def _trial(produced=2.0, verdict="match", m3="reached"):
    r = ReproRun(id="t1", kind="perturbation", status="pass")
    r.milestones = [
        Milestone(m="M1", status="reached"),
        Milestone(m="M2", status="reached"),
        Milestone(m="M3", status=m3),
        Milestone(m="M4", status="reached"),
    ]
    r.concordance = [Concordance(
        result_key="fig1.a", expected=2.0, produced=produced,
        verdict=verdict)]
    return r


class _Llm:
    enabled = True

    def __init__(self, payload):
        self.payload = payload

    def complete(self, system, user, temperature=None):
        return self.payload


class _Jev:
    def __init__(self, noul=0.9):
        self.noul = noul

    def ask(self, state, q, stage=""):
        return {k: {"noul": self.noul} for k in q}


def _invoke(produced=None, milestones=None):
    def fn(prompt, workdir, session_dir, argv=None, timeout_s=None):
        return {
            "status": "ok", "wall_s": 1.0,
            "result": {
                "milestones": milestones or {
                    m: "reached" for m in ("M1", "M2", "M3", "M4")},
                "produced": produced or {"fig1.a": 2.0},
                "stall": None, "clarifications": [],
            },
        }
    return fn


_VARIANTS = json.dumps({"variants": [
    {"slot_id": "s2", "axis_of_variation": "de_method",
     "to_value": "edgeR", "justification": "canonical alternative"},
    {"slot_id": "bogus", "axis_of_variation": "x",
     "to_value": "limma", "justification": "ungrounded slot id"},
    {"slot_id": "s2", "axis_of_variation": "x",
     "to_value": "DESeq2", "justification": "no change"},
]})


# ---- gate ------------------------------------------------------------


def test_gate_requires_baseline():
    g = robustness.gate_robustness(_audit())
    assert not g["passed"]
    assert "no-baseline" in g["failed_criteria"]


def test_gate_passes_with_indeterminate_baseline():
    g = robustness.gate_robustness(_audit_with_baseline())
    assert g["passed"]


def test_baseline_needs_produced_values():
    a = _audit()
    b = _baseline(produced=None)
    b.concordance = [Concordance(result_key="fig1.a", expected=2.0)]
    a.runs = [b]
    assert robustness.baseline_run(a) is None
    assert not robustness.gate_robustness(a)["passed"]


def test_baseline_prefers_pass_over_indeterminate():
    a = _audit()
    a.runs = [_baseline("indeterminate"), _baseline("pass")]
    assert robustness.baseline_run(a).status == "pass"


# ---- planner ---------------------------------------------------------


def test_planner_grounded_only():
    a = _audit_with_baseline()
    perts = robustness.propose_perturbations(
        a, llm=_Llm(_VARIANTS), jev=_Jev(0.9))
    assert len(perts) == 1
    p = perts[0]
    assert p.slot_ref == "slot:s2"
    assert p.from_value == "DESeq2" and p.to_value == "edgeR"
    assert p.status == "validated"


def test_planner_strawman_rejected():
    a = _audit_with_baseline()
    perts = robustness.propose_perturbations(
        a, llm=_Llm(_VARIANTS), jev=_Jev(0.1))
    assert len(perts) == 1 and perts[0].status == "rejected"


def test_planner_no_llm_json_no_crash():
    a = _audit_with_baseline()
    perts = robustness.propose_perturbations(
        a, llm=_Llm("not json"), jev=_Jev())
    assert perts == []


# ---- trials ----------------------------------------------------------


def test_trials_gate_blocked_without_baseline(monkeypatch, tmp_path):
    monkeypatch.setenv("REPRO_RUNS_DIR", str(tmp_path))
    p = Perturbation(id="p1", unit_id="analysis_unit:u1",
                     slot_ref="slot:s2", to_value="edgeR",
                     status="validated")
    runs = robustness.run_trials(_audit(), [p], invoke=_invoke())
    assert len(runs) == 1
    assert runs[0].status == "gate_blocked"
    assert "no-baseline" in runs[0].gate["failed_criteria"]


def test_trial_runs_share_orbit_contract(monkeypatch, tmp_path):
    monkeypatch.setenv("REPRO_RUNS_DIR", str(tmp_path))
    a = _audit_with_baseline()
    p = Perturbation(id="p1", unit_id="analysis_unit:u1",
                     slot_ref="slot:s2", to_value="edgeR",
                     status="validated")
    runs = robustness.run_trials(a, [p], invoke=_invoke())
    r = runs[0]
    assert r.kind == "perturbation" and r.status == "pass"
    assert (tmp_path / f"audit-{a.id}-robust" / "perturb0"
            / "perturbation_spec.json").exists()


def test_exec_failure_is_unchecked(monkeypatch, tmp_path):
    def boom(*a, **kw):
        raise ClientError("orbit exploded")
    monkeypatch.setenv("REPRO_RUNS_DIR", str(tmp_path))
    a = _audit_with_baseline()
    p = Perturbation(id="p1", unit_id="analysis_unit:u1",
                     slot_ref="slot:s2", to_value="edgeR",
                     status="validated")
    runs = robustness.run_trials(a, [p], invoke=boom)
    assert runs[0].status == "error"
    s = robustness.summarize(a, [p], runs, tau=1)
    assert s.n_runnable == 0 and s.n_unchecked == 1
    assert s.verdict == "unchecked"  # unrunnable != fragile


# ---- summary ---------------------------------------------------------


def test_flip_verdict_is_fragile():
    a = _audit_with_baseline()
    p = Perturbation(id="p1", status="validated")
    runs = [_trial(produced=-2.0, verdict="mismatch")]
    s = robustness.summarize(a, [p], runs, tau=1)
    assert s.verdict == "fragile" and s.n_flip_runs == 1


def test_mismatch_vs_matched_baseline_is_a_flip():
    a = _audit_with_baseline()
    p = Perturbation(id="p1", status="validated")
    # 2.4 vs expected 2.0 → mismatch under rel-0.05 where baseline
    # matched — a defensible choice that no longer reproduces
    runs = [_trial(produced=2.4, verdict="mismatch")]
    s = robustness.summarize(a, [p], runs, tau=1)
    assert s.verdict == "fragile"
    assert s.max_rel_dev == pytest.approx(0.2)


def test_stable_variants_ok():
    a = _audit_with_baseline()
    p = Perturbation(id="p1", status="validated")
    runs = [_trial(produced=2.01)] * 3
    s = robustness.summarize(a, [p], runs, tau=3)
    assert s.verdict == "ok" and s.n_runnable == 3


def test_few_runnable_is_warning():
    a = _audit_with_baseline()
    p = Perturbation(id="p1", status="validated")
    runs = [_trial(produced=2.01)]
    s = robustness.summarize(a, [p], runs, tau=3)
    assert s.verdict == "warning"


def test_perturbation_runs_excluded_from_verdict():
    runs = [_baseline("pass"), _trial(produced=-9.0)]
    stats = verdict_stats(runs)
    assert stats["passing_runs"] == 1 and stats["checked_runs"] == 1


# ---- driver ----------------------------------------------------------


def test_run_robustness_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("REPRO_RUNS_DIR", str(tmp_path))
    a = _audit_with_baseline()
    trials = robustness.run_robustness(
        a, k=3, jev=_Jev(0.9), llm=_Llm(_VARIANTS),
        invoke=_invoke(produced={"fig1.a": 2.05}), tau=1)
    assert len(a.perturbations) == 1
    assert len(trials) == 1 and trials[0].kind == "perturbation"
    assert a.robustness is not None
    assert "a6_robust" in a.meta["stages_run"]
    assert any(f.axis == "robustness" for f in a.findings)


def test_from_audit_json_roundtrip(monkeypatch, tmp_path):
    """--from-audit premise: a serialized audit keeps enough state to
    skip A0-A6 and go straight to trials."""
    monkeypatch.setenv("REPRO_RUNS_DIR", str(tmp_path))
    a = _audit_with_baseline()
    payload = json.loads(a.to_json())
    saved = Audit.model_validate(payload)
    trials = robustness.run_robustness(
        saved, k=3, jev=_Jev(0.9), llm=_Llm(_VARIANTS),
        invoke=_invoke(), tau=1)
    assert len(trials) == 1
    assert saved.robustness is not None
