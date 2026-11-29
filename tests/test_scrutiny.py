"""Tests for scrutiny.py — the opt-in --stats/--methodology
propose->judge passes and the blinding helper."""

import re

import pytest

from reproducibility_bouncer.auditrecord import (
    Document,
    Section,
    SectionName,
    Unit,
)
from reproducibility_bouncer.jev import JevClient
from reproducibility_bouncer.scrutiny import (
    blind_document,
    methodology_checks,
    stat_claim_checks,
)

from fakes import FakeLlm


class _FakeJev:
    def __init__(self, answers=None):
        self.answers = answers or {}

    def ask(self, state, questions, stage=""):
        return {
            qid: self.answers.get(
                qid.split(":")[0],
                {"type": "noul", "noul": 0.5, "confidence": 0.5},
            )
            for qid in questions
        }


def _doc():
    return Document(
        id="d",
        title="A Study",
        authors=["Alice Smith", "Bob Jones"],
        journal="Nature",
        sections=[
            Section(name=SectionName.methods, units=[
                Unit(index=1, text="Paired samples (n=6) were compared."),
            ]),
            Section(name=SectionName.results, units=[
                Unit(index=1,
                     text="Smith et al. found expression increased "
                          "(t(5)=3.1, p=0.03)."),
            ]),
        ],
    )


# ---------------------------------------------------------- blinding


def test_blind_document_redacts_metadata_and_surnames():
    d = blind_document(_doc())
    assert d.title == "" and d.authors == [] and d.journal == ""
    assert d.year is None and d.source == {}
    assert "Smith" not in d.sections[1].units[0].text
    assert "[REDACTED]" in d.sections[1].units[0].text
    # unit numbering unchanged -> refs still resolve
    assert d.sections[1].units[0].index == 1


def test_blind_document_short_surnames_untouched():
    doc = _doc()
    doc.authors = ["Al Bo"]  # surname len < 4 -> no redaction pattern
    doc.journal = ""
    d = blind_document(doc)
    assert "[REDACTED]" not in d.sections[0].units[0].text
    assert "[REDACTED]" not in d.sections[1].units[0].text


# --------------------------------------------------------- stat flag


_CLAIMS_LLM = FakeLlm({"claims": [{
    "unit": "1.1", "test": "t-test",
    "stats": "t(5)=3.1, p=0.03", "design_cites": ["0.1"],
}]})


def test_stat_claim_design_mismatch_finding():
    jev = _FakeJev({
        "a5_stat_design": {"type": "choice", "choice": "mismatch",
                           "confidence": 0.9},
        "a5_stat_reporting": {"type": "score", "score": 4,
                              "confidence": 0.9},
    })
    findings = stat_claim_checks(_doc(), [], jev=jev, llm=_CLAIMS_LLM)
    assert len(findings) == 1
    f = findings[0]
    assert f.axis == "statistical_rigor"
    assert f.mechanism == "proposed+judged"
    assert f.jev_question_id == "a5_stat_design"
    assert "t-test" in f.description


def test_stat_claim_low_reporting_score_finding():
    jev = _FakeJev({
        "a5_stat_design": {"type": "choice", "choice": "matched",
                           "confidence": 0.9},
        "a5_stat_reporting": {"type": "score", "score": 1,
                              "confidence": 0.8},
    })
    findings = stat_claim_checks(_doc(), [], jev=jev, llm=_CLAIMS_LLM)
    assert len(findings) == 1
    assert findings[0].jev_question_id == "a5_stat_reporting"
    assert "1/4" in findings[0].description


def test_stat_claim_all_clean_no_findings():
    jev = _FakeJev({
        "a5_stat_design": {"type": "choice", "choice": "matched",
                           "confidence": 0.9},
        "a5_stat_reporting": {"type": "score", "score": 4,
                              "confidence": 0.9},
    })
    findings = stat_claim_checks(_doc(), [], jev=jev, llm=_CLAIMS_LLM)
    assert findings == []


def test_stat_claim_no_generator_coverage_note():
    doc = _doc()
    findings = stat_claim_checks(doc, [], jev=_FakeJev(), llm=None)
    assert findings == []
    assert any("no generator" in n for n in doc.coverage_notes)


def test_stat_claim_bad_json_tolerated():
    llm = FakeLlm({})
    llm.complete = lambda *a, **k: "not json{"
    doc = _doc()
    findings = stat_claim_checks(doc, [], jev=_FakeJev(), llm=llm)
    assert findings == []
    assert any("unparseable" in n for n in doc.coverage_notes)


# ------------------------------------------------------- methodology


_ISSUES_LLM = FakeLlm({"issues": [{
    "cites": ["1.1"], "category": "statistical", "pillar": "4",
    "title": "uncorrected multiple testing",
    "rationale": "many comparisons reported without FDR control",
    "claim_impact": "fig1 association",
}]})


def test_issue_substantiated_creates_finding():
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.9,
                                   "confidence": 0.8},
        "a5_issue_severity": {"type": "choice", "choice": "warning",
                              "confidence": 0.8},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=_ISSUES_LLM)
    assert len(findings) == 1
    f = findings[0]
    # statistical category -> statistical_rigor axis
    assert f.axis == "statistical_rigor"
    assert f.severity == "warning"
    assert f.mechanism == "proposed+judged"
    assert f.subject == ["unit:1.1"]
    assert "multiple testing" in f.description


def test_issue_unsubstantiated_dropped():
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.1,
                                   "confidence": 0.9},
        "a5_issue_severity": {"type": "choice", "choice": "blocking",
                              "confidence": 0.9},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=_ISSUES_LLM)
    assert findings == []


def test_issue_category_maps_to_methodology():
    llm = FakeLlm({"issues": [{
        "cites": ["0.1"], "category": "wrong_methods", "pillar": "3",
        "title": "pseudoreplication",
        "rationale": "paired samples treated as independent",
    }]})
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.9,
                                   "confidence": 0.9},
        "a5_issue_severity": {"type": "choice", "choice": "blocking",
                              "confidence": 0.9},
        "a5_issue_impact": {"type": "score", "score": 3,
                            "confidence": 0.8},
        "a5_issue_topic": {"type": "choice", "choice": "validity",
                           "confidence": 0.8},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=llm)
    assert findings[0].axis == "methodology"
    assert findings[0].severity == "blocking"
    assert findings[0].meta["impact_score"] == 3
    assert findings[0].meta["substantiated"] == 0.9
    assert findings[0].meta["topic"] == "validity"


def test_issue_bad_severity_defaults_warning():
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.9,
                                   "confidence": 0.9},
        "a5_issue_severity": {"type": "choice", "choice": "bogus",
                              "confidence": 0.5},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=_ISSUES_LLM)
    assert findings[0].severity == "warning"


def test_issue_no_valid_cites_dropped_pre_jev():
    llm = FakeLlm({"issues": [{
        "cites": ["9.9", "bogus"], "category": "statistical",
        "title": "phantom cites", "rationale": "nothing real",
    }]})
    findings = methodology_checks(
        _doc(), [], [], jev=_FakeJev(), llm=llm)
    assert findings == []


def test_lenses_proposer_merges_and_dedupes():
    """lenses = 4 generator calls per block; identical title+cites
    proposals from different lenses collapse to one."""
    from reproducibility_bouncer.scrutiny import _propose_issues

    calls = []

    class CountingLlm(FakeLlm):
        def complete(self, system, user, temperature=None):
            calls.append(system)
            return super().complete(system, user, temperature)

    proposals = _propose_issues(
        _doc(), CountingLlm(payload={
            "issues": [{
                "cites": ["1.1"], "category": "statistical",
                "title": "uncorrected multiple testing",
                "rationale": "no FDR control",
            }],
        }), proposer="lenses")
    assert len(calls) == 5  # one call per lens
    assert len(proposals) == 1  # deduped across lenses
    assert proposals[0]["lens"] in {
        "stats", "validity", "provenance", "claims", "design"}


def test_unified4_proposer_samples_at_high_temp():
    """unified4 = 4 identical system prompts at temp 0.7, each with
    a distinct replicate suffix so the response cache doesn't
    collapse the samples; identical proposals dedupe."""
    from reproducibility_bouncer.scrutiny import _propose_issues

    calls = []

    class CountingLlm(FakeLlm):
        def complete(self, system, user, temperature=None):
            calls.append((system, user, temperature))
            return super().complete(system, user, temperature)

    proposals = _propose_issues(
        _doc(), CountingLlm(payload={
            "issues": [{
                "cites": ["1.1"], "category": "statistical",
                "title": "uncorrected multiple testing",
                "rationale": "no FDR control",
            }],
        }), proposer="unified4")
    assert len(calls) == 4
    assert all(t == 0.7 for _, _, t in calls)
    assert len({u for _, u, _ in calls}) == 4  # distinct suffixes
    assert len(proposals) == 1  # deduped across replicates


# --------------------------------------------- unifiedloop proposer


def _issue(title, sec=1, unit=1, cat="wrong_methods"):
    return {"cites": [f"{sec}.{unit}"], "category": cat,
            "title": title, "rationale": f"{title} rationale"}


class _RotatingLlm(FakeLlm):
    """Returns payloads[n_calls] (or the last one) per call — the
    loop's per-round samples differ, like real temp>0 draws."""

    def __init__(self, payloads):
        super().__init__()
        self.payloads = payloads
        self.calls: list[tuple] = []

    def complete(self, system, user, temperature=None):
        import json as j
        self.calls.append((system, user, temperature))
        p = self.payloads[min(len(self.calls), len(self.payloads)) - 1]
        return j.dumps(p)


class _TitleJev:
    """Per-issue answers keyed on the title embedded in each
    question's instructions — lets different issues get different
    impacts so loop rounds can turn over."""

    def __init__(self, impacts):
        self.impacts = impacts
        self.asked: list[dict] = []

    def ask(self, state, questions, stage=""):
        self.asked.append(state)
        out = {}
        for qid, q in questions.items():
            prefix = qid.split(":")[0]
            m = re.search(r"'(.*?)'", q["instructions"])
            title = m.group(1) if m else ""
            if prefix == "a5_issue_substantiated":
                out[qid] = {"type": "noul", "noul": 0.9,
                            "confidence": 0.9}
            elif prefix == "a5_issue_severity":
                out[qid] = {"type": "choice", "choice": "warning",
                            "confidence": 0.9}
            elif prefix == "a5_issue_impact":
                out[qid] = {"type": "score",
                            "score": self.impacts.get(title, 0),
                            "confidence": 0.8}
            else:
                out[qid] = {"type": "choice", "choice": "stats",
                            "confidence": 0.8}
        return out


def test_unifiedloop_stops_on_low_impact_round():
    """round 0 -> high-impact A; round 1 -> only low-impact B ->
    loop stops after two rounds, both findings kept."""
    llm = _RotatingLlm([
        {"issues": [_issue("high-A")]},
        {"issues": [_issue("low-B")]},
    ])
    jev = _TitleJev({"high-A": 3, "low-B": 1})
    stats: dict = {}
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=llm,
        proposer="unifiedloop@0.7", stats=stats)
    assert stats["rounds"] == 2
    assert {f.meta["lens"] for f in findings} == {"loop0", "loop1"}
    assert {f.meta["round"] for f in findings} == {0, 1}
    assert {f.description.split(" [")[0] for f in findings} == {
        "high-A", "low-B"}


def test_unifiedloop_dedups_across_rounds():
    """issue re-proposed in round 1 is not re-adjudicated — JEV's
    second batch only sees the genuinely new issue."""
    llm = _RotatingLlm([
        {"issues": [_issue("repeat"), _issue("first-only")]},
        {"issues": [_issue("repeat"), _issue("second-only")]},
    ])
    jev = _TitleJev({"repeat": 3, "first-only": 3, "second-only": 0})
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=llm,
        proposer="unifiedloop")
    mains = [s["issues"] for s in jev.asked if "issues" in s]
    # round-1 main adjudication batch sees only the genuinely new
    # proposal — "repeat" was exact-deduped before reaching JEV
    assert [i["title"] for i in mains[1]] == ["second-only"]
    # same-unit findings DO get the JEV dedup question (invalid
    # choice -> kept): first-only was checked against repeat
    dedups = [s["dedup"] for s in jev.asked if "dedup" in s]
    assert dedups[0][0]["known"] == ["repeat"]
    assert len(findings) == 3


def test_jev_dedup_merges_paraphrase_findings():
    """two differently-titled issues citing the same units -> JEV
    same_as folds the second into the first's also_seen_in
    instead of emitting a second finding."""
    proposals = [
        {"cites": ["1.1"], "category": "statistical",
         "title": "n too small", "rationale": "r1"},
        {"cites": ["1.1"], "category": "statistical",
         "title": "insufficient replicates", "rationale": "r2"},
    ]
    llm = _RotatingLlm([{"issues": proposals}])
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.9,
                                   "confidence": 0.9},
        "a5_issue_severity": {"type": "choice", "choice": "warning",
                              "confidence": 0.9},
        "a5_issue_duplicate": {"type": "choice",
                               "choice": "same_as_0",
                               "confidence": 0.9},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=llm, proposer="unified")
    assert len(findings) == 1
    seen = findings[0].meta["also_seen_in"]
    assert seen[0]["title"] == "insufficient replicates"


def test_unifiedloop_respects_max_loops():
    """rounds that keep finding high-impact issues run to the cap."""
    llm = _RotatingLlm([
        {"issues": [_issue("r0")]},
        {"issues": [_issue("r1")]},
        {"issues": [_issue("r2")]},
        {"issues": [_issue("r3")]},
    ])
    jev = _TitleJev({f"r{i}": 4 for i in range(4)})
    stats: dict = {}
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=llm,
        proposer="unifiedloop", max_loops=3, stats=stats)
    assert stats["rounds"] == 3
    assert len(findings) == 3


def test_unified1_at_temp_is_single_sample():
    """unifiedN@T generalizes unified4: N sampled passes at temp T
    with distinct replicate suffixes."""
    from reproducibility_bouncer.scrutiny import _propose_issues

    calls = []

    class CountingLlm(FakeLlm):
        def complete(self, system, user, temperature=None):
            calls.append((system, user, temperature))
            return super().complete(system, user, temperature)

    proposals = _propose_issues(
        _doc(), CountingLlm(payload={"issues": [_issue("one")]}),
        proposer="unified1@0.5")
    assert len(calls) == 1
    assert calls[0][2] == 0.5
    assert "replicate 1 of 1" in calls[0][1]
    assert len(proposals) == 1


def test_unknown_proposer_raises():
    """previously any unknown name silently ran lenses — strict
    dispatch must reject it instead of mislabeling the audit."""
    from reproducibility_bouncer.scrutiny import _propose_issues

    with pytest.raises(ValueError, match="unknown methodology"):
        _propose_issues(_doc(), FakeLlm(), proposer="unifiedloop")
    with pytest.raises(ValueError, match="unknown methodology"):
        _propose_issues(_doc(), FakeLlm(), proposer="bogus")


def test_methodology_checks_accepts_precomputed_proposals():
    """eval path: proposals passed in -> generator never called,
    JEV still adjudicates the given proposals."""
    from reproducibility_bouncer.auditrecord import UnitRef

    class NoLlm(FakeLlm):
        def complete(self, system, user, temperature=None):
            raise AssertionError("generator should not run")

    proposals = [{
        "cites": ["1.1"], "category": "statistical",
        "title": "t", "rationale": "r",
        "refs": [UnitRef(section=1, unit_index=1)],
    }]
    jev = _FakeJev({
        "a5_issue_substantiated": {"type": "noul", "noul": 0.9,
                                   "confidence": 0.9},
        "a5_issue_severity": {"type": "choice", "choice": "warning",
                              "confidence": 0.9},
    })
    findings = methodology_checks(
        _doc(), [], [], jev=jev, llm=NoLlm(), proposals=proposals)
    assert len(findings) == 1
    assert findings[0].axis == "statistical_rigor"


# --------------------------------------------------- pipeline wiring


def test_pipeline_routes_flags_and_marks_axes():
    """run_static --stats/--methodology: stages_run grows, new axes
    leave 'unchecked' even though the mock JEV verifies nothing."""
    from reproducibility_bouncer.intake import classify
    from reproducibility_bouncer.pipeline import run_static
    from fakes import transport

    class DispatchLlm:
        """Routes canned payloads by which system prompt arrives."""
        enabled = True

        def __init__(self):
            self.users: list[str] = []

        def complete(self, system, user, temperature=None):
            import json as j
            self.users.append(user)
            if "flag statistical claims" in system:
                return j.dumps({"claims": []})
            if "forensic peer reviewer" in system:
                return j.dumps({"issues": []})
            return j.dumps({"units": [{
                "title": "main analysis", "headline": True,
                "cites": ["0.1"], "outputs": [],
                "inputs": [{"name": "reads", "slot_type": "dataset",
                            "declared_value": "GSE999999",
                            "cites": ["0.1"]}],
                "methods": [], "claims": []}]})

        def total_usage(self):
            return {}

    audit, report = run_static(
        classify("doi:10.1234/test.1"),
        jev=JevClient(mock=True), llm=DispatchLlm(),
        transport=transport(), input_str="t",
        stats=True, methodology=True,
    )
    stages = audit.meta["stages_run"]
    assert "a5_stats" in stages and "a5_methods" in stages
    assert report["axes"]["statistical_rigor"]["level"] == "ok"
    assert report["axes"]["methodology"]["level"] == "ok"
    assert report["axes"]["robustness"]["level"] == "unchecked"


def test_pipeline_default_axes_unchecked():
    from reproducibility_bouncer.intake import classify
    from reproducibility_bouncer.pipeline import run_static
    from fakes import transport

    _audit, report = run_static(
        classify("doi:10.1234/test.1"),
        jev=JevClient(mock=True), llm=FakeLlm(),
        transport=transport(), input_str="t",
    )
    assert report["axes"]["statistical_rigor"]["level"] == "unchecked"
    assert report["axes"]["methodology"]["level"] == "unchecked"
    assert report["axes"]["robustness"]["level"] == "unchecked"
