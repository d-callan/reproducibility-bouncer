#!/usr/bin/env python3
"""Step-2 eval — methodology proposer variants x blinding.

Compares `proposer=unified` (one 7-pillar pass), `proposer=unified4`
(four independent unified passes at temp 0.7 — isolates "more
samples" from "different prompts"), and `proposer=lenses` (four
specialist passes) x blinded vs unblinded manuscript, per
specs/methodology-robustness-plan.md SS3. Each (paper, condition)
cell runs the real propose->JEV-gate path (`_propose_issues` +
`methodology_checks`), so precision = JEV-confirmed/proposed is the
same discipline production uses.

Corpus: evals/proposer_eval_papers.json — papers carry optional
`known_defects: [{name, keywords}]`; a labeled defect counts as
recalled when some confirmed finding's title+description matches
>= min(2, len(keywords)) distinct keywords (documented heuristic —
keyword recall is a floor, not semantic entailment).

Usage:
    python evals/eval_proposer_variants.py [--reps 2] [--mock]
        [--cache-dir evals/.cache] [--out evals/results/proposer.jsonl]
        [--papers evals/proposer_eval_papers.json] [--dry-run]
        [--selftest]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from itertools import combinations

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "src"))

from reproducibility_bouncer import scrutiny  # noqa: E402
from reproducibility_bouncer.document import acquire  # noqa: E402
from reproducibility_bouncer.intake import classify  # noqa: E402
from reproducibility_bouncer.jev import JevClient  # noqa: E402
from reproducibility_bouncer.llm import LlmClient  # noqa: E402

log = logging.getLogger("eval_proposer")

PROPOSERS = ["unified", "unified4", "lenses"]


# ------------------------------------------------------------ metrics


def _tok(s: str) -> set[str]:
    return set(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if (a | b) else 1.0


def defect_recalled(findings: list[dict], keywords: list[str]) -> bool:
    """Heuristic recall: a labeled defect counts when >= min(2,
    len(keywords)) distinct keywords appear in some confirmed
    finding's title+description."""
    need = min(2, len(keywords))
    text = " ".join(
        f"{f.get('title', '')} {f.get('description', '')}".lower()
        for f in findings)
    return sum(1 for k in keywords if k.lower() in text) >= need


def summarize(rows: list[dict], papers: list[dict]) -> list[dict]:
    """Aggregate cells -> one summary line per (proposer, blind)."""
    labels = {p["id"]: p for p in papers}
    out = []
    for prop in dict.fromkeys(r["proposer"] for r in rows):
        for blind in (True, False):
            cells = [r for r in rows
                     if r["proposer"] == prop and r["blind"] == blind]
            if not cells:
                continue
            proposed = sum(c["n_proposed"] for c in cells)
            confirmed = sum(c["n_confirmed"] for c in cells)
            # recall over labeled defects, deduped per paper
            hit, total = 0, 0
            for pid, p in labels.items():
                for d in p.get("known_defects") or []:
                    total += 1
                    found = any(
                        defect_recalled(c["findings"], d["keywords"])
                        for c in cells if c["paper"] == pid)
                    hit += found
            # cross-rep stability: mean pairwise Jaccard of
            # confirmed-title token sets per paper
            jaccs = []
            for pid in {c["paper"] for c in cells}:
                reps = [c["findings"] for c in cells
                        if c["paper"] == pid]
                sets = [set().union(*(_tok(f["title"])
                                      for f in fs)) for fs in reps]
                jaccs += [_jaccard(a, b)
                          for a, b in combinations(sets, 2)]
            impacts = [f["meta"]["impact_score"]
                       for c in cells for f in c["findings"]
                       if (f.get("meta") or {}).get("impact_score")
                       is not None]
            out.append({
                "proposer": prop, "blind": blind,
                "cells": len(cells),
                "proposed": proposed, "confirmed": confirmed,
                "confirmed_rate":
                    round(confirmed / proposed, 3) if proposed else None,
                "n_high_impact": sum(1 for s in impacts if s >= 3),
                "mean_impact":
                    round(sum(impacts) / len(impacts), 2)
                    if impacts else None,
                "defect_recall":
                    round(hit / total, 3) if total else None,
                "rep_jaccard":
                    round(sum(jaccs) / len(jaccs), 3) if jaccs else None,
                "llm_calls": sum(
                    c["llm_usage"].get("calls", 0) for c in cells),
                "jev_calls": sum(
                    c["jev_usage"].get("calls", 0) for c in cells),
                "cost_usd": round(sum(
                    c["llm_usage"].get("cost_usd") or 0
                    for c in cells)
                    + sum(c["jev_usage"].get("cost_usd") or 0
                          for c in cells), 4),
                "wall_s": round(sum(c["wall_s"] for c in cells), 1),
            })
    return out


# ------------------------------------------------------------- runner


_ANNOTATORS = {
    # kind -> (question builder, meta writer)
    "impact": (
        scrutiny._impact_question,
        lambda meta, a: meta.update(
            impact_score=a.get("score"),
            impact_confidence=a.get("confidence"))),
    "topics": (
        scrutiny._topic_question,
        lambda meta, a: meta.update(
            topic=a.get("choice"),
            topic_confidence=a.get("confidence"))),
}


def annotate(path: str, jev, kind: str) -> int:
    """Grade every finding already in a results JSONL with the
    a5_issue_{impact,topic} question — same question text
    production uses (`scrutiny._impact_question` /
    `_topic_question`), so annotate-mode answers are comparable to
    adjudication-time answers. One JEV batch per row; each row is
    patched in place."""
    build, write = _ANNOTATORS[kind]
    rows = [json.loads(l) for l in open(path)]
    n = 0
    for r in rows:
        findings = r.get("findings") or []
        if not findings:
            continue
        q: dict[str, dict] = {}
        state: dict[str, list] = {"issues": []}
        for i, f in enumerate(findings):
            m = re.search(r"\[(\w+)\]", f["description"])
            q[f"{kind}:{i}"] = build({
                "title": f["title"],
                "category": m.group(1) if m else "",
                "rationale": f["description"],
            })
            state["issues"].append({"title": f["title"],
                                    "description": f["description"]})
        answers = jev.ask(state, q, stage=f"a5_methods_{kind}")
        for i, f in enumerate(findings):
            write(f.setdefault("meta", {}),
                  answers.get(f"{kind}:{i}", {}))
        n += len(q)
        log.info("annotated %d findings: %s %s blind=%s rep=%s",
                 len(q), r["paper"], r["proposer"], r["blind"],
                 r["rep"])
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    log.info("annotated %d findings total -> %s", n, path)
    return 0


def run_cell(doc, paper, proposer, blind, rep, jev, llm) -> dict:
    sdoc = scrutiny.blind_document(doc) if blind else doc
    t0 = time.monotonic()
    if proposer.startswith("unifiedloop"):
        # the loop drives proposal + adjudication internally —
        # pre-proposing here would raise on the strict dispatch
        # and skip the dedup/stop logic anyway
        stats: dict = {}
        findings = scrutiny.methodology_checks(
            sdoc, [], [], jev=jev, llm=llm,
            proposer=proposer, rep=rep, stats=stats)
        n_proposed = stats.get("proposed", 0)
        n_rounds = stats.get("rounds")
    else:
        proposals = scrutiny._propose_issues(
            sdoc, llm, proposer=proposer, rep=rep)
        findings = scrutiny.methodology_checks(
            sdoc, [], [], jev=jev, llm=llm, proposals=proposals)
        n_proposed = len(proposals)
        n_rounds = None
    return {
        "paper": paper["id"], "label": paper.get("label"),
        "proposer": proposer, "blind": blind, "rep": rep,
        "n_proposed": n_proposed,
        "n_rounds": n_rounds,
        "n_confirmed": len(findings),
        "findings": [
            {"title": f.description.split(" [")[0],
             "axis": f.axis, "severity": f.severity,
             "description": f.description, "subject": f.subject,
             "meta": f.meta}
            for f in findings],
        "coverage_notes": list(sdoc.coverage_notes),
        "llm_usage": llm.total_usage() if hasattr(
            llm, "total_usage") else {},
        "jev_usage": jev.total_usage() if hasattr(
            jev, "total_usage") else {},
        "wall_s": round(time.monotonic() - t0, 1),
    }


def _selftest() -> int:
    rows = [
        {"paper": "p1", "proposer": "unified", "blind": True,
         "n_proposed": 4, "n_confirmed": 2,
         "findings": [{"title": "uncorrected multiple testing",
                       "description": "many tests, no FDR"}],
         "llm_usage": {}, "jev_usage": {}, "wall_s": 1.0},
        {"paper": "p1", "proposer": "unified", "blind": True,
         "n_proposed": 4, "n_confirmed": 2,
         "findings": [{"title": "multiple testing uncorrected",
                       "description": "many tests, no FDR"}],
         "llm_usage": {}, "jev_usage": {}, "wall_s": 1.0},
        {"paper": "p1", "proposer": "lenses", "blind": True,
         "n_proposed": 6, "n_confirmed": 3,
         "findings": [{"title": "uncorrected multiple testing",
                       "description": "many tests, no FDR"}],
         "llm_usage": {}, "jev_usage": {}, "wall_s": 1.0},
    ]
    papers = [{"id": "p1", "known_defects": [
        {"name": "multiplicity",
         "keywords": ["multiple testing", "fdr"]}]}]
    s = summarize(rows, papers)
    uni = next(r for r in s
               if r["proposer"] == "unified")
    assert uni["proposed"] == 8 and uni["confirmed"] == 4
    assert uni["confirmed_rate"] == 0.5
    assert uni["defect_recall"] == 1.0
    assert uni["rep_jaccard"] is not None
    print("selftest ok:", json.dumps(s, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--papers", default=os.path.join(
        os.path.dirname(__file__), "proposer_eval_papers.json"))
    ap.add_argument("--reps", type=int, default=1,
                    help="replicates per cell (stability needs >= 2)")
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(__file__), "results", "proposer.jsonl"))
    ap.add_argument("--cache-dir", default=os.path.join(
        os.path.dirname(__file__), ".cache"))
    ap.add_argument("--mock", action="store_true",
                    help="offline smoke: canned JEV + empty LLM")
    ap.add_argument("--audit-doc", action="append", default=[],
                    metavar="ID=PATH",
                    help="load the Document for ID from a saved "
                         "{audit,report} JSON instead of acquiring "
                         "(repeatable)")
    ap.add_argument("--annotate-impact", metavar="PATH",
                    help="grade existing rows' findings with the "
                         "impact question (no regeneration) and exit")
    ap.add_argument("--annotate-topics", metavar="PATH",
                    help="bucket existing rows' findings with the "
                         "topic question (no regeneration) and exit")
    ap.add_argument("--proposers", nargs="+", default=PROPOSERS,
                    help="proposer variants to run "
                         "(unified4@T sets the sample temperature)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(levelname)s %(message)s")

    if args.selftest:
        return _selftest()

    from dotenv import load_dotenv
    load_dotenv()

    papers = json.load(open(args.papers))["papers"]
    papers = [p for p in papers if not p.get("disabled")]
    cells = [(p, prop, blind, r)
             for p in papers for prop in args.proposers
             for blind in (True, False) for r in range(args.reps)]
    if args.dry_run:
        for p, prop, blind, r in cells:
            print(f"{p['id']}  {prop}  blind={blind}  rep={r}")
        print(f"{len(cells)} cells over {len(papers)} papers")
        return 0

    jev = JevClient(mock=args.mock,
                    cache_dir=None if args.mock else args.cache_dir)
    if args.annotate_impact:
        return annotate(args.annotate_impact, jev, "impact")
    if args.annotate_topics:
        return annotate(args.annotate_topics, jev, "topics")
    if args.mock:
        class _EmptyLlm:
            enabled = True

            def complete(self, s, u, temperature=None):
                return '{"issues": []}'

            def total_usage(self):
                return {}
        llm = _EmptyLlm()
    else:
        llm = LlmClient(cache_dir=args.cache_dir)

    # --audit-doc ID=PATH: pre-parsed documents from saved audits
    from reproducibility_bouncer.auditrecord import Document
    audit_docs = dict(
        pair.split("=", 1) for pair in args.audit_doc)

    rows: list[dict] = []
    done: set[tuple] = set()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    # resume: rows already on disk are kept; matching cells skip.
    # completed LLM/JEV calls land in --cache-dir either way, so a
    # re-run after a kill only re-pays the interrupted cell.
    if os.path.exists(args.out):
        for line in open(args.out):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append(r)
            done.add((r["paper"], r["proposer"], r["blind"], r["rep"]))
        if done:
            log.info("resuming: %d rows already in %s",
                     len(done), args.out)

    out_f = open(args.out, "a")
    doc_cache: dict[str, object] = {}
    for i, (paper, prop, blind, rep) in enumerate(cells):
        pid = paper["id"]
        if (pid, prop, blind, rep) in done:
            continue
        if pid not in doc_cache:
            if pid in audit_docs:
                log.info("loading %s from %s", pid, audit_docs[pid])
                doc_cache[pid] = Document.model_validate(
                    json.load(open(audit_docs[pid]))["audit"]["document"])
            else:
                log.info("acquiring %s ...", pid)
                doc_cache[pid], _ev = acquire(
                    classify(pid), draft=False)
        log.info("cell %d/%d: %s %s blind=%s rep=%d",
                 i + 1, len(cells), pid, prop, blind, rep)
        try:
            row = run_cell(doc_cache[pid], paper, prop, blind,
                           rep, jev, llm)
        except Exception as e:  # one dead cell shouldn't kill the run
            log.warning("cell failed (%s %s blind=%s rep=%d): %s",
                        pid, prop, blind, rep, e)
            row = {"paper": pid, "proposer": prop,
                   "blind": blind, "rep": rep, "error": str(e),
                   "n_proposed": 0, "n_confirmed": 0,
                   "findings": [], "llm_usage": {},
                   "jev_usage": {}, "wall_s": 0}
        rows.append(row)
        out_f.write(json.dumps(row) + "\n")
        out_f.flush()
        os.fsync(out_f.fileno())
    out_f.close()
    log.info("wrote %d rows -> %s", len(rows), args.out)

    ok_rows = [r for r in rows if "error" not in r]
    summary = summarize(ok_rows, papers)
    out_summary = args.out.replace(".jsonl", ".summary.json")
    with open(out_summary, "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print(f"summary -> {out_summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
