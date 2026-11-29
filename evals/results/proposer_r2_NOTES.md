# Step-2 proposer eval — first live run (2026-11-25)

Config: `eval_proposer_variants.py --reps 1`, docs loaded from saved
audits (`out/livny_full1.json`, `out/blasi_static1.json`) because
EuropePMC `fullTextXML` was timing out (see europepmc.py timeout
bump). Generator: TACC Tejas MiniMax-M3. Judge: `jev-latest`.
Corpus: livny (PNAS 2024) + blasi (Front Microbiol 2021), no
labeled defects yet -> `defect_recall` null; reps=1 ->
`rep_jaccard` null.

## Raw numbers (proposals / JEV-confirmed, per condition)

| proposer | blind | livny | blasi | total proposed | confirmed_rate |
|---|---|---|---|---|---|
| unified | yes | 16 / 14 | 13 / 12 | 29 | 0.897 |
| unified | no  | 16 / 14 |  9 /  9 | 25 | 0.920 |
| lenses  | yes | 35 / 33 | 31 / 29 | 66 | 0.939 |
| lenses  | no  | 35 / 33 | 36 / 34 | 71 | 0.944 |

## Findings

- **Lenses propose ~2.5x more issues at equal-or-better JEV
  precision** (0.939–0.944 vs 0.897–0.920). The JEV gate filters
  speculation effectively in both variants, so extra proposals are
  nearly free recall.
- **The lens advantage is understated**: livny lens cells lost both
  the `provenance` and `claims` lenses to TACC 504s — the 35
  proposals came from `stats`+`validity` alone and still beat
  unified's 16. Blasi cells also lost calls (`unified`/`claims`
  lens 504s; one 400 "model did not output valid JSON" — output
  truncated mid-array at max_tokens).
- **Blinding changes WHAT is flagged, not just volume.** livny
  blind/unblind returned identical 16-issue sets; blasi blind
  unified proposed 13 vs unblind 9, with only partially
  overlapping content (blind flagged PA14-vs-PAO1 reference
  mismatch + DESeq replication; unblind flagged chloramphenicol
  pre-treatment + single-timepoint overclaiming). Worth K>=2
  blinded/unblinded reps to characterize the asymmetry before
  drawing conclusions.
- **Cost shape**: lenses = 4 generator calls per block vs 1 —
  livny lens cells took ~19 min vs ~2 min unified (with retry
  delay), blasi ~7-9 min vs ~2-4 min. LLM calls: 9-10 unified,
  25-32 lenses per 2-paper run.
- JEV call count stayed low (6-12 asks/run) — questions batch per
  stage, so volume is not the driver of wall time; generator
  latency + retries is.

## Recommendation

Evidence favors **lenses as default** `--methodology-proposer`
(recall ~2.5x at similar precision; failures are still flagged as
coverage_notes rather than silently dropped). Cost: ~4x generator
calls per block and more exposure to flaky-endpoint retries.

## Ablation addendum (same run, 2026-11-26): `unified4`

Added `proposer=unified4`: four independent passes of the *same*
unified prompt at temp 0.7 (replicate suffix busts the response
cache), merged + deduped — isolates "more samples" from
"different prompts".

| proposer | proposed | confirmed | rate | wall_s |
|---|---|---|---|---|
| unified | 54 | 49 | ~0.91 | ~405 |
| lenses | 137 | 129 | 0.94 | ~3207 |
| unified4 | **245** | **227** | ~0.93 | ~726 |

**Sampling, not specialization, drives most of the recall gain —
and outperforms it.** unified4 found ~1.8x as many confirmed
issues as lenses at ~equal JEV precision, faster wall time, and
despite losing 2/4 livny-blind samples to max_tokens truncation
(400 "model did not output valid JSON" — temp-0.7 rationales are
verbose). Category mix across variants is similar
(statistical ~30%, wrong_methods ~30%, inconsistency ~20%,
data_bug ~15%). Title-level overlap analysis is inconclusive on
whether lenses catch *types* unified4 misses (phrasing differs
too much between prompt framings).

Tradeoffs vs `lenses` for default:

- unified4: more recall, ~4x faster wall, but non-deterministic
  (temp>0 → different issue sets run-to-run) and hits
  max_tokens truncation occasionally
- lenses: deterministic (temp 0), marginally higher precision
  (0.94 vs 0.92), may cover specialist-only issue types
- determinism matters for audit reproducibility — keeping
  `lenses` default unless that trade is accepted explicitly

## Impact grading addendum (same run, 2026-11-26)

Added `a5_issue_impact` — a 0-4 JEV score question ("Assume this
defect is real. Rate its impact on the reliability of the study's
reported results", 0 cosmetic → 4 headline undermined). Stored on
`Finding.meta.impact_score`; eval rows persisted via
`--annotate-impact` (405 findings regraded post-hoc, same
question text as adjudication-time).

| proposer | n | mean impact | high (>=3) | high share |
|---|---|---|---|---|
| unified | 49 | ~3.2 | ~36 | ~73% |
| lenses | 129 | ~3.3 | ~96 | ~74% |
| unified4 | 227 | ~3.3 | ~171 | ~75% |

**Quality is not diluted by volume.** unified4's extra ~100
findings carry the same mean impact (~3.3) and high-impact share
as lenses' — the extra finds are as serious as the rest.
Interesting secondary signal: JEV never assigned a 4 ("headline
undermined") — confirmed issues cluster at 3 ("primary result
compromised"), which may reflect calibration (JEV resists
maximal ratings) or that proposers rarely find truly
headline-fatal defects on these papers.

## Topic bucketing addendum (same run, 2026-11-26)

Added `a5_issue_topic` — JEV choice question bucketting each
confirmed finding into {stats, validity, provenance, claims,
reporting, data, other} (lens names reused as buckets). Stored on
`Finding.meta.topic`; `--annotate-topics` regraded all 405 r2
findings post-hoc.

| proposer | stats | validity | provenance | claims | reporting | data | other |
|---|---|---|---|---|---|---|---|
| unified (49) | 35% | 41% | 4% | 6% | 14% | 0% | 0% |
| lenses (129) | 47% | 29% | 7% | 13% | 4% | 0% | 0% |
| unified4 (227) | 36% | 39% | 4% | 17% | 4% | 0% | 0% |

Variant-level distributions differ only modestly: lenses skews
toward stats (the stats+validity specialists), unified4 picks up
more claims-type issues (17%) than either deterministic variant.
No variant finds provenance/data issues — either the papers lack
them or every prompt under-weights them equally.

Per-lens x topic (do individual lenses stay in their lane?)
needs `meta.lens` provenance, which r2 rows lack — captured in
the r3 sweep run instead.

## Temperature sweep addendum (r3, 2026-11-26)

Rerun of all variants to `proposer_r3.jsonl` with full
`meta` (lens provenance, topic, impact, substantiated score).
unified4 sampled at three temperatures via `unified4@T`
(`--proposers` CLI arg).

| proposer | proposed | confirmed | rate | high(>=3) | mean impact |
|---|---|---|---|---|---|
| lenses | 137 | 129 | 0.94 | 85 | 3.11 |
| unified4@0.3 | 224 | 219 | 0.98 | 114 | 3.01 |
| unified4@0.7 | 254 | 235 | 0.93 | 165 | 3.15 |
| unified4@1.0 | 242 | 237 | 0.98 | 154 | 3.00 |

Every sampled-temperature variant out-finds lenses by 1.6-1.8x
on confirmed issues and by 1.3-1.9x on high-impact issues.
Precision stays ~0.93-0.98 at all temps — JEV substantiation
rejects the noise higher temperature adds. Temp 0.7 maximizes
confirmed and high-impact count; 1.0 gains nothing further and
dips mean impact slightly (3.00). 0.3 is the high-precision/
lower-recall corner if that's ever wanted.

### Do the lenses specialize? (lens x topic, 129 lens findings)

| lens \ topic | stats | validity | provenance | claims |
|---|---|---|---|---|
| stats | 84% | 16% | 0% | 0% |
| validity | 37% | 55% | 3% | 5% |
| provenance | 16% | 26% | 32% | 26% |
| claims | 13% | 20% | 0% | 47% |

Yes — clear diagonal dominance: each lens concentrates in its
own bucket (stats 84%, validity 55%, claims 47%; provenance is
the most diffuse at 32%). The specialist prompts genuinely
constrain what gets found — but unified4 still produces more
findings in *every* bucket, including claims (unified4 got 17%
claims-topic findings vs 13% for lenses in r2). Specialization
is real but buys diversity the sampling approach gets anyway.

## Determinism addendum (r4, 2026-11-26, --reps 2)

`unified4` replicate suffixes now carry the eval rep index
(`unified_r0` + "— run 1"), so rep 1 actually re-samples
instead of replaying the response cache. `proposer_r4.jsonl`
ran `lenses` + `unified4@0.7` x 2 reps; Jaccard over
confirmed-finding title sets between reps:

| proposer | cell | title-J | token-J |
|---|---|---|---|
| lenses | livny blind | **1.00** | 1.00 |
| lenses | livny unblind | **1.00** | 1.00 |
| lenses | blasi blind | **1.00** | 1.00 |
| lenses | blasi unblind | **1.00** | 1.00 |
| unified4@0.7 | livny blind | **0.00** | 0.26 |
| unified4@0.7 | livny unblind | **0.00** | 0.27 |
| unified4@0.7 | blasi blind | 0.01 | 0.32 |
| unified4@0.7 | blasi unblind | **0.00** | 0.30 |

**Determinism is the real cost of sampling.** `lenses`
produced byte-identical confirmed finding sets across reps
(all 33/27/35 titles shared). `unified4@0.7` produced
near-disjoint sets — ZERO shared exact titles in 3 of 4
cells; token-overlap Jaccard only ~0.26-0.32, so the
underlying defects genuinely differ, not just their
phrasing. Each unified4 run is effectively a fresh sample
from the finding distribution: higher yield per run, but
no two runs report the same audit. For an audit tool where
a reviewer wants a stable checklist, that confirms
`lenses` as the right default — determinism is not a
minor footnote.

## r5 — unifiedloop@0.7 convergence (2026-11-26)

`unifiedloop@0.7` (one sampled pass per round, cross-round dedup,
stop when a round adds only <3-impact confirmed finds, cap 8) ran
the full 8 rounds in ALL 4 cells — it never converged:

| cell | proposed | confirmed | round-7 yield |
|---|---|---|---|
| pnas blind | 137 | 130 | 15 new / 5 high |
| pnas unblind | 144 | 137 | 15 new / 5 high |
| fmicb blind | 116 | 110 | 17 new / 8 high |
| fmicb unblind | 120 | 117 | 14 new / 8 high |

Marginal yield is roughly FLAT in raw count (round 0: 12-18 new;
round 7: 14-17 new) — but a cited-unit-overlap cluster analysis
(evals/results/loop_findings_review_fmicb.md) overturns the
uniqueness reading: 110 findings collapse to ~22 semantic
clusters, and rounds keep re-finding the SAME defects in new
wording (the PA14/PAO1 genome-mismatch defect re-surfaces in all
8 rounds under 8 different titles; token-J=0.6 missed these
because paraphrases share few content words). Semantic yield
DOES decay — round 0 touches ~half the clusters, later rounds
add 1-5. True distinct count is ~40-60, not ~110.

Fix implemented: `a5_issue_duplicate` — JEV-arbitrated semantic
dedup for ALL proposers (user directive). Each confirmed finding
citing a unit shared with an accepted finding gets a
new/same_as_k choice; `same_as` folds it into the kept finding's
meta.also_seen_in. Mean impact ~2.94 held throughout — quality
does not degrade with round.

Verified on rerun (proposer_loop2.jsonl): with JEV dedup the
loop CONVERGES in 3-4 rounds instead of hitting the cap —
per-round genuinely-new confirmed decays 15->3->1 (pnas) and
10->7->3->2 (fmicb), stopping on the no-high-impact rule. JEV
folded 26-38 re-sliced proposals per cell into `also_seen_in`
(confirming the re-slicing hypothesis), and final finding count
dropped to 17-22/cell — close to the ~22-cluster estimate and
~unified4's yield, but with recurrence evidence attached.

Cost note: ~120-145 proposals/cell -> ~70-90 LLM + ~30-50 JEV
calls per blind group, ~10-25 min/cell before dedup.

## Remaining follow-ups

- [x] `--reps 2` for rep_jaccard (cross-run stability per variant)
- [ ] fill BARS cohort A/B entries in `proposer_eval_papers.json`
      with labeled defects -> real `defect_recall`
- [ ] rerun livny lenses when TACC is healthy (provenance+claims
      lenses never ran)
- [ ] consider raising `LLM_MAX_TOKENS` or asking proposers to
      cap issue count per block (one truncation observed)

## r6 — three-way rerun with JEV dedup live (proposer_r6.jsonl)

`lenses` vs `unified4@0.7` vs `unifiedloop@0.7` on both papers,
blind/unblind, reps=2 — every proposer now passes through
`a5_issue_duplicate`, so counts are distinct-defect counts.

| proposer | conf/cell | high/cell | crate | imp | merged/cell | repJ |
|---|---|---|---|---|---|---|
| lenses | 15 | 10 | 0.43 | 3.11 | 17 | 1.00 |
| unified4@0.7 | 20 | 11 | 0.32 | 2.98 | 38 | 0.30 |
| unifiedloop@0.7 | 19 | 9 | 0.34 | 2.94 | 35 | 0.27 |

Post-dedup the proposers converge to ~15-20 distinct
findings/cell — unified4's apparent 57/cell was mostly
re-slicing (JEV folded ~38 per cell). Confirm-rate meaning
changed: 0.31-0.44 now = substantiated AND not a dup.

Topics: loop stats 29% / validity 44% / reporting 9%;
lenses stats 39% / validity 39% / reporting 0%;
unified4 stats 33% / validity 41% / reporting 8%.

Loop mechanics: rounds vary by rep (2-6) — resampling works
(rep*max_loops+rnd suffix offset). rep_jaccard stays ~0.3 for
both sampled proposers — dedup does not restore finding-level
determinism; the stable artifacts are the ~15-20 core defects.

Caveat: fmicb lenses rep0 had claims-lens TACC 504s (2 blocks
failed, 1 truncated) — slight undercoverage in that cell.

## BARS head-to-head (2026-11-28, evals/results/bars2_or.jsonl)

Setup: 2 papers from BARS open_review_exp (real PMCID/DOI + verbatim human
referee reports). Ground truth = unresolved human critiques
(evals/bars_papers.json) + BARS's own methodology critiques
(evals/bars_critiques.json). Run: lenses + unified4@0.7, rep 1, blind+unblind.
Generator = MiniMax-M3 via OpenRouter (TACC gateway down ~10h that day — 504s
on every proposal block; first two runs abandoned hollow).

- bars002 (eLife.91528 spermatogonial RNA-seq; BARS scored 6.8):
  lenses 32 conf; unified4 27/24 conf. ALL proposer cells recalled BOTH
  unresolved human critiques AND all 5 BARS critiques (stage-collinear
  protocol confounding, CIBERSORTx contamination, merged-BAM peak calling,
  missing batch covariate, 2483-vs-2493 arithmetic bug — the last is the
  kind of technical-sanity find the new claims-lens scope caught:
  "Internal numeric inconsistency in DEG counts"). Novel vs BARS:
  mm10-annotation vs GRCm38-analysis version mismatch, identical p-value
  thresholds across GO bar-plots, ethics license absent, MDAR N/A items.
- bars025 (ppat.1012763 bat IFITM; BARS 8.2, higher-quality paper):
  lenses 14 conf — recalled pseudoreplication, edgeR unadjusted-p, and the
  exon-70/79.4%-identity inconsistency; MISSED the RefSeq annotation-depth
  confound (needs comparative-genomics prior) and the missing SRA accession
  (covered by our A3 artifact stage, not the methodology proposer), plus
  the human viability-dye critique (wet-lab gating detail — no lens covers
  it). unified4 collapsed to 4 conf (all impact>=3) — quantity collapse on
  a clean paper, consistent with its fewer-findings profile.
- blind == unblind verbatim on both papers — our author/journal redaction
  changes nothing downstream; BARS's aggressive de-id (title/DOI/year too)
  is doing more work but their score axis is paper-level, not per-finding.

Takeaway: lenses matches BARS critique-level recall on the flawed paper and
finds real defects BARS missed; on the sound paper it fires a few
borderline positives (transduction-pool FLAG fraction, guide-RNA count) —
the interesting failure mode is quantity on clean papers, and the accession
miss confirms methodology proposers should NOT carry data-availability
finds (that's A3/static's job — keep lens scope out of provenance-adjacent
availability checks).

## Addendum: 5th lens 'design' (bench-side control completeness)

Rationale: the viability-dye miss was a control-completeness class no lens
owned (validity covered analysis-side baselines, not wet-lab controls).
Added _LENS_FOCUS['design'] — missing/incomplete experimental controls
(viability markers in flow gating, isotype/mock, rescue, single-sgRNA
validation, asymmetric reagents, missing dose-response) + assay-design
gaps; validity narrowed to analysis-side comparators; _TOPICS gets a
matching bucket. 121 tests pass.

Validation rerun, bars025 lenses-only (bars025_design.jsonl): design fired
across all blocks, 14p/11c per cell — but ZERO confirmed findings carry
lens='design' (candidates either unproposed, JEV-rejected, or deduped into
earlier lenses), and the viability-dye critique still missed.

CORRECTION (2026-11-28): that validation run is UNRELIABLE — it ran while
OpenRouter credits were exhausted; design-lens proposal calls 402'd. Clean
5-lens reruns on OpenRouter show the design lens DOES work and DOES catch
the dye:

| model (~$/Mtok in/out)      | bars002                    | bars025                       |
|-----------------------------|----------------------------|-------------------------------|
| minimax-m3   ($0.30/$1.20)  | 26c i3+=10 h2/2 b4/5 d=3  | 41c i3+=12 h1/1 b2/5 d=9     |
| deepseek-v3.2($0.26/$0.38)  | 24c i3+=7  h2/2 b2/5 d=7  | 46c i3+=11 h0/1 b3/5 d=12    |
| glm-5.2      ($0.01/$6.80)  | 32c i3+=6  h1/2 b2/5 d=6  | 31c i3+=7  h1/1 b3/5 d=11    |
| kimi-k3      ($0.19/$16.00) | 40c i3+=10 h2/2 b4/5 d=7  | 38c i3+=11 h1/1 b4/5 d=11    |
| m3.1-flash   ($0.07/$0.30)  | 24c i3+=6  h1/2 b2/5 d=4  | 31c i3+=15 h1/1 b2/5 d=16    |

KIMI-K3 IS THE STANDOUT: catches 4/5 BARS + both human critiques on
bars002, and on bars025 catches the dye literally, the annotation-depth
confound, pseudoreplication, edgeR-FDR, AND the exon-70 identity
inconsistency (the one every other model missed). Only miss: the
RNA-seq accession (scope — A3's job anyway). ~$8-12 for its 8 cells.
GLM-5.2 also catches dye + annotation-depth together but with weaker
bars002 recall. Capability ordering only emerges at the frontier — at
the $0.07-0.30 tier recall is complementary, not ordered.

(c=confirmed, imp3+=findings with impact>=3, h=human critiques, b=BARS
critiques, d=design-lens finds; blind cells, per-finding keyword scoring —
stricter than the earlier blob matching which inflated scores)

- Viability dye: m3 and flash both literally name "live/dead or viability
  marker in flow gating" (flash impact 3.8). Deepseek proposed adjacent
  isotype/mock gating controls but never literal live/dead. So the original
  miss was the missing lens, NOT model capability.
- Annotation-depth confound (BARS critique 1, bars025): deepseek-only catch
  so far — the one find that may still be a capability/reasoning-prior gate.
- Recall is complementary, not ordered by size/price: m3 best on technical-
  sanity (bars002 4/5: arithmetic, batch covariate), deepseek best on
  reasoning confounds, flash best design-lens volume at 4x lower price.
- qwen3-30b-a3b-instruct: unusable via OpenRouter — upstream provider
  rejects with max_tokens_exceeded even at LLM_MAX_TOKENS=6000 + JEV
  question-splitting; infra limit, not a capability result.
- CONFOUND flagged: bars2_or cells 7-8 (unified4 x bars025) ran during
  credit exhaustion — 43 generator failures, 86 402s cluster there. The
  "unified4 collapses to 4 findings" reading is infrastructure, not signal.
- Remaining gates: missing RNA-seq accession (scope — A3/static's job by
  design), exon-70 identity inconsistency (deepseek+flash missed; m3
  caught in older 4-lens run — check if still caught).

Cheapest-that-works answer so far: m3.1-flash at $0.07/M produces
comparable recall to m3/deepseek PLUS the design-lens dye catch. Union
across cheap models covers nearly all critiques — a per-lens model
assignment or 2-model ensemble likely beats any single model.
Gemini-3.1-pro run deferred — deepseek's annotation-depth catch was the
last remaining "capability gate" candidate; decide if still needed.

## p3: looped-transformer comparators (2026-11-28)

GLM-5.4 confirmed looped (z.ai blog 2026-11-23: 28 GLM-5 layers x2,
gated progressive updates, hybrid KV, 750B scale) but NOT on OpenRouter
yet — API pending z.ai security assessment. Thinking Machines'
inkling-2-mini IS a looped transformer (middle 12 of 24 layers x3
passes, 26.4B/3.4B-active MoE) and IS on OpenRouter; inkling-2-small is
its unlooped 48-layer sibling — a same-family controlled pair.

| model                       | bars002                    | bars025                       |
|-----------------------------|----------------------------|-------------------------------|
| inkling-2-mini LOOPED $0.06 | 14c i3+=10 h1/2 b1/5 d=5  | 5c i3+=2  h0/1 b1/5 d=0      |
| inkling-2-small      $0.45  | 8c  i3+=5  h0/2 b1/5 d=1  | 6c i3+=1  h1/1 b0/5 d=4      |
| glm-5.3              $0.07  | 11c i3+=4  h0/2 b1/5 d=2  | 19c i3+=4 h1/1 b2/5 d=2      |

CAVEAT: inkling results are infra-confounded — ~175 bad-generator-JSON
warnings this sweep, mostly NoneType content + unterminated strings =
outputs truncating mid-JSON at the token limit. Signature matches
z.ai's own "marathon thinking loops" caveat on 5.4: looped models may
burn the output budget on internal refinement, a structural tax on
strict-JSON tasks like ours. Inklings' completed finds were
concentrated high-impact (10/14 at i3+ on bars002) but volume
collapsed. Within-family: unlooped small beat looped mini on the dye
(h1/1 vs h0/1) — looping showed no benefit on this eval. glm-5.3 is
the 4th model to catch the dye; middling recall otherwise.

Possible fix if looped models matter later: a raw-text/lenient-JSON
retry path in llm.py when content is None or unterminated, or a bigger
LLM_MAX_TOKENS for looped models specifically. Revisit when GLM-5.4
lands on OpenRouter — its 1M ctx + 2-iter loop is the architecture
worth testing properly.
