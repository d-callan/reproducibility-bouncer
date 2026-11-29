# unifiedloop@0.7 fmicb blind — semantic-defect clusters

110 confirmed findings -> 22 clusters (link: cite-unit Jaccard >= .34 and >= half the smaller set shared)


## cluster 0 — 25 findings, rounds [0, 1, 2, 3, 4, 5, 6, 7]
cited units:
- `unit:3.1` [results] To determine the effect of colistin and tobramycin on gene expression, parallel RNA-seq and Ribo-seq experiments were performed with planktonically grown PA14.
- `unit:3.11` [results] The following criteria were applied for differential gene expression analysis and interpretation: (i) only annotated genes deposited in the Pseudomonas genome database (Winsor et a
- `unit:3.12` [results] When compared with the sequencing data acquired from the non-treated samples, 2056 and 3558 genes were found to be differentially abundant in RNA-seq after exposure to colistin and
- `unit:3.15` [results] Interestingly, the vast majority of genes were significantly differentially expressed solely at the transcriptional or at the translational level by colistin and tobramycin.
- `unit:3.16` [results] 1546 genes were de-regulated by colistin exclusively at the transcriptional level, whereas 614 genes were only affected at the translational level.
- `unit:3.17` [results] In case of tobramycin 2778 genes showed FC values that exceeded ± 2 only in the RNA-seq data, while 274 genes were differentially expressed only in the Ribo-seq data.
- `unit:3.18` [results] Moreover, 173 and 75 transcripts displayed opposite FC values in the two data sets after treatment with colistin and tobramycin, respectively (Figure 2 and Supplementary Table 1).
- `unit:3.20` [results] An explanation for this observation could be that the expression of these genes is post-transcriptionally regulated.
- `unit:3.4` [results] As the number of ribosomal footprint sequencing reads have been shown to correlate with those obtained from RNA-seq experiments (Ingolia et al., 2009), we first determined the repr
- `unit:3.42` [results] To find additional players and pathways involved in colistin and/or tobramycin resistance in Pae, we next took a closer look at all genes which displayed a ±10 FC in transcript abu
- `unit:3.5` [results] The number of RNA-seq and Ribo-seq sequencing reads were normalized (BaseMean), and the Spearman correlation value (ρ-value) between them was assessed for each condition (controls,
- `unit:3.55` [results] Next, we assessed whether additional genes required for alleviation of ROS were differentially expressed upon colistin treatment, but were initially not accounted for due to the se
- `unit:3.6` [results] The correlation coefficient between the average Ribo-seq and RNA-seq BaseMean expression values was 0.68 for the control, 0.81 for colistin, and 0.91 for tobramycin treated samples
- `unit:3.8` [results] Scatter plots showing the correlation between normalized RNA-seq and Ribo-seq sequencing reads (BaseMean) obtained from two biological replicates of (A) control, (B) colistin, and 
- `unit:3.9` [results] ρ – Spearman correlation value.
variants:
- r0 imp3.92 Differential expression analysis based on n=2 biological replicates
- r1 imp3.92 Differential expression analysis performed with only two biological replicates
- r1 imp3.3 Unjustified, asymmetric low-expression filters and FC thresholds
- r2 imp3.96 Severely underpowered design with only two biological replicates underpinning all differential-expression calls
- r2 imp2.56 Spearman correlations computed on per-gene BaseMeans averaged across replicates rather than on replicate-level data
- r2 imp2.26 Post-hoc switch of the fold-change cut-off from |FC|≥2 to |FC|≥10 without pre-specification
- r2 imp3.33 Opposite-direction transcripts (173/75) and exclusive transcriptional/translational categories reported without a formal test of discordance
- r3 imp2.23 Tobramycin DEG counts are internally arithmetically inconsistent
- r3 imp3.92 Differential expression inferred from only n=2 biological replicates with no power analysis or dispersion-robust method
- r3 imp3.2 Multiple-testing correction method not specified
- r3 imp1.77 Figure 1 description and reported correlations describe different quantities
- r4 imp3.84 Differential expression inferred from only n=2 biological replicates
- r4 imp1.83 Tobramycin DE gene counts are internally inconsistent
- r4 imp2.41 Post-hoc escalation to a ±10 FC threshold for 'additional players' without multiplicity adjustment
- r5 imp3.84 Differential expression analysis performed with only two biological replicates
- r5 imp1.86 Arithmetic inconsistency in the tobramycin Venn diagram counts
- r5 imp2.27 Spearman correlation computed on per-gene averages from only two replicates
- r6 imp3.88 Differential expression analysis performed with only two biological replicates
- r6 imp2.32 Post-hoc ±10 fold-change threshold applied after primary ±2 FC analysis
- r6 imp2.3 Correlation values reported without uncertainty estimates despite n=2
- r7 imp3.9 Only two biological replicates for genome-wide differential expression analysis
- r7 imp2.68 Post-hoc inflation of fold-change threshold from ±2 to ±10 to recover additional hits
- r7 imp2.42 Spearman correlation computed on averaged BaseMean values inflates concordance
- r7 imp2.89 No uncertainty quantification for reported correlations or 'opposite FC' gene counts
- r7 imp2.45 Inconsistent fold-change thresholds between primary and secondary analyses

## cluster 1 — 22 findings, rounds [0, 1, 2, 3, 5, 6, 7]
cited units:
- `unit:4.1` [captions] Scatter plots showing the correlation between normalized RNA-seq and Ribo-seq sequencing reads (BaseMean) obtained from two biological replicates of (A) control, (B) colistin, and 
- `unit:4.10` [captions] Blue and pink bars indicate the number of de-regulated genes based on the RNA-seq and Ribo-seq data, respectively.
- `unit:4.11` [captions] (C) Up-regulated and (D) down-regulated genes in tobramycin treated samples.
- `unit:4.12` [captions] Brown and orange bars indicate the number of de-regulated genes based on the RNA-seq and Ribo-seq data, respectively.
- `unit:4.2` [captions] ρ – Spearman correlation value.
- `unit:4.3` [captions] Venn diagram showing the number of transcripts with increased (I), decreased (D) or opposite (O) abundance in RNA-seq and Ribo-seq data obtained after (A) colistin treatment and (B
- `unit:4.4` [captions] For significance, only transcripts with a fold-change ≥ 2 or ≤ –2 and a multiple testing adjusted p-value ≤ 0.05 were considered.
- `unit:4.5` [captions] The corresponding transcripts and ribosomal footprints with increased, decreased and opposite abundance are listed in Supplementary Table 1.
- `unit:4.6` [captions] Scatter plots showing the correlation between gene expression fold-changes in RNA-seq and Ribo-seq data obtained after (A) colistin treatment and (B) tobramycin treatment.
- `unit:4.8` [captions] PseudoCAP functional class distribution of annotated genes with altered expression in response to colistin or tobramycin.
- `unit:4.9` [captions] (A) Up-regulated and (B) down-regulated genes in colistin treated samples.
- `unit:5.1` [discussion] In this study, SCFM was used for culturing Pae, a medium that approximates the environment in the lungs of CF patients (Palmer et al., 2007).
- `unit:5.11` [discussion] These findings might aid toward the optimization of strategies to increase the efficacy of these last resort drugs against Pae (Figure 5).
- `unit:5.2` [discussion] To the best of our knowledge, no other gene profiling study has offered a more comprehensive view of Pae’s cellular responses to colistin and tobramycin, and especially under these
- `unit:5.3` [discussion] Although the potential of colistin to instigate ROS production in Pae is known, this study revealed for the first time its impact on the expression of distinct oxidative stress res
- `unit:5.4` [discussion] Moreover, the study disclosed a colistin-dependent de-regulation of the AlgU regulon and an up-regulation of the MexT regulon taking on a previously undescribed roles in defense ag
variants:
- r0 imp3.8 Severely underpowered design with only n=2 biological replicates
- r0 imp2.19 Cross-assay (RNA-seq vs Ribo-seq) correlation reported as if it were a biological-replicate QC metric
- r1 imp3.9 Differential expression called under a stringent adjusted-p threshold from only two biological replicates
- r1 imp1.64 Spearman ρ reported without significance test or confidence interval
- r1 imp2.54 PseudoCAP functional class bars presented without any enrichment test
- r1 imp2.69 Discussion claims of 'first-time' and 'most comprehensive' findings are inconsistent with the statistical strength of the underlying data
- r2 imp3.95 Only two biological replicates undermines all differential-expression and concordance inference
- r2 imp2.79 Spearman correlation computed from n=2 is uninformative and reported without uncertainty
- r2 imp2.02 Claim of 'most comprehensive view' is inconsistent with an n=2 replicate design
- r2 imp3.5 I/D/O Venn-diagram categorisation conflates statistical and biological significance without independent support
- r3 imp3.91 Differential expression called from only two biological replicates
- r3 imp1.95 Spearman ρ reported for scatter built on n=2 replicates
- r3 imp2.61 'Opposite' Venn category is artefact-prone under low replication
- r3 imp2.89 Discussion novelty/strength claims inconsistent with n=2 evidence base
- r5 imp3.85 Differential-expression and correlation analyses rest on n = 2 biological replicates
- r5 imp3.25 Headline novelty/comprehensiveness claims are not supported by the reported study design
- r6 imp3.89 Adjusted p-value thresholds applied to n=2 biological replicates
- r6 imp0.9 Unsupported superlative 'most comprehensive' claim
- r6 imp2.38 Novelty/'first time' and 'previously undescribed' claims not substantiated
- r7 imp3.92 Differential expression statistics computed from only n=2 biological replicates
- r7 imp2.5 Ambiguous definition of 'opposite' abundance in the Venn diagram
- r7 imp0.95 Unsubstantiated superlative and 'first-time' claims

## cluster 2 — 17 findings, rounds [0, 1, 2, 3, 4, 5, 6, 7]
cited units:
- `unit:2.20` [methods] Differential gene expression analysis was performed with DESeq (Anders and Huber, 2010).
- `unit:2.21` [methods] All genes with a fold-change (FC) greater than ±2 and a multiple testing adjusted p-value below 0.05 were considered to be significantly modulated.
- `unit:2.23` [methods] Ribosome profiling of elongating ribosomes (Ribo-seq; Ingolia et al., 2009) was performed with the same cultures as used for the RNA-seq analyses.
- `unit:2.24` [methods] Upon culture growth, the cells were treated for 10 min with chloramphenicol (300 μg/ml) to stop translation, and then harvested by centrifugation at 8,000 g for 15 min at 0°C.
- `unit:2.37` [methods] RNA sequencing and data processing was performed as described above.
- `unit:2.9` [methods] Total RNA was isolated from two biological replicates using the Trizol method (Ambion) according to the manufacturer’s instructions.
variants:
- r0 imp3.94 DESeq differential expression inferred from only two biological replicates
- r0 imp3.32 Replicate count for Ribo-seq experiments is never reported
- r1 imp3.92 Only n=2 biological replicates for DESeq-based differential expression
- r1 imp3.24 Chloramphenicol pre-harzest confounding Ribo-seq, especially in tobramycin-treated samples
- r1 imp3.52 Ribo-seq differential analysis method is not described despite Ribo-seq-driven claims
- r2 imp3.92 n=2 biological replicates with original DESeq undermines all significance calls
- r2 imp3.83 Ribo-seq data processed with the RNA-seq pipeline
- r2 imp3.51 Chloramphenicol pre-treatment confounds Ribo-seq footprint distributions, especially under tobramycin
- r3 imp3.95 Only n=2 biological replicates used for DESeq-based differential expression
- r3 imp3.31 Number of Ribo-seq biological replicates is never specified
- r3 imp3.55 Ribo-seq analysis borrows RNA-seq pipeline wholesale, with no Ribo-seq-specific QC or normalization
- r4 imp3.7 DESeq differential expression called from only n=2 biological replicates
- r4 imp2.91 Number of biological replicates for Ribo-seq is never stated
- r5 imp3.75 Only n=2 biological replicates used to call differential expression with DESeq
- r6 imp3.87 Differential expression tested with only n=2 biological replicates and the original DESeq
- r6 imp3.53 No Ribo-seq-specific computational methods are described
- r7 imp3.95 Only two biological replicates used for both RNA-seq and Ribo-seq

## cluster 3 — 8 findings, rounds [0, 1, 2, 3, 4, 5, 6, 7]
cited units:
- `unit:2.16` [methods] Mapping of the samples against the PA14 reference genome (NCBI accession number NC_008463.1) was performed with Segemehl (Hoffmann et al., 2009) with default parameters.
- `unit:2.19` [methods] Reads per gene were counted using BEDTools (Quinlan and Hall, 2010) and the Refseq annotation of Pae (NC_002516.2).
variants:
- r0 imp3.91 Reference genome and gene-annotation mismatch (PA14 mapped, PAO1 counted)
- r1 imp3.85 PA14 reads mapped to PA14 genome but counted against PAO1 RefSeq annotation
- r2 imp3.93 Reference genome and gene annotation derived from different strain backgrounds
- r3 imp3.88 Reference genome/annotation mismatch between mapping and counting
- r4 imp3.77 PAO1 RefSeq annotation (NC_002516.2) used to count reads mapped to PA14 genome (NC_008463.1)
- r5 imp3.7 PA14 RNA-seq reads quantified using PAO1 RefSeq annotation
- r6 imp3.83 PAO1 RefSeq annotation used to count reads from a PA14 strain
- r7 imp3.88 Reference genome and gene annotation come from different Pae strains

## cluster 4 — 8 findings, rounds [1, 2, 3, 4, 5, 6, 7]
cited units:
- `unit:0.6` [abstract] Colistin treatment resulted primarily in an anti-oxidative stress response and in the de-regulation of the MexT and AlgU regulons, whereas exposure to tobramycin led predominantly 
- `unit:0.7` [abstract] Moreover, we report that the adverse effects of tobramycin on translation are countered with enhanced expression of genes involved in stalled ribosome rescue, tRNA methylation and 
- `unit:2.5` [methods] At an OD600 of 1.7, the cultures were treated with inhibitory concentrations of colistin (8 μg/ml; Sigma) and tobramycin (64 μg/ml; Sigma), respectively, or water was added as a co
- `unit:2.6` [methods] The cultures reached OD600 of 2 approximately 2 h after exposure to the antibiotics, as can be inferred from Supplementary Figure 1.
- `unit:2.9` [methods] Total RNA was isolated from two biological replicates using the Trizol method (Ambion) according to the manufacturer’s instructions.
variants:
- r1 imp3.33 Single concentration and single time point used to infer 'responses'
- r2 imp3.19 Cultures described as treated with 'inhibitory concentrations' yet continued to grow
- r3 imp3.62 Single time-point sampling cannot support claims about 'primary' responses
- r3 imp3.92 Abstract's specific 'primary pathway' claims are not statistically defensible given n=2 and one time point
- r4 imp2.05 Time of RNA/Ribo-seq sampling is only inferable from a supplementary figure
- r5 imp3.13 Cell density rises after addition of 'inhibitory' antibiotics, contradicting the framing
- r6 imp3.76 Conclusions about regulons and drug-uptake mechanisms rest on a single concentration and a single time point
- r7 imp3.72 Single end-point sampling at a single drug concentration described only as 'inhibitory'

## cluster 5 — 5 findings, rounds [2, 3, 4, 5, 7]
cited units:
- `unit:3.32` [results] To validate our data, we first scrutinized an assortment of genes known to be involved in maintenance of intrinsic and/or adaptive resistance of Pae toward colistin and tobramycin.
- `unit:3.33` [results] In the case of colistin, we assessed the expression levels of the oprD, pmrA, and pmrB transcripts and of genes involved in the synthesis (i) and modification of LPS (such as the a
- `unit:3.34` [results] As anticipated, the above mentioned genes were up-regulated upon colistin treatment, with the exception of oprD whose expression was down-regulated (Supplementary Table 2).
- `unit:3.35` [results] In the case of tobramycin, the abundance of genes known to be involved in (i) drug modification (aph), (ii) target binding inhibition (rsmE), (iii) extrusion (mexXY operon anti-rep
- `unit:3.36` [results] The transcription and/or translation of all the above mentioned genes was enhanced upon tobramycin treatment (Supplementary Table 2).
variants:
- r2 imp2.3 'Validation' consists of re-examining genes already known to respond, not independent experimental validation
- r3 imp2.04 Circular 'validation' by re-confirming genes already known a priori to respond
- r4 imp2.79 Validation is circular — confirms known genes behave as expected rather than testing novel findings
- r5 imp2.22 'Validation' claim is not backed by an independent technical validation experiment
- r7 imp2.41 Circular 'validation' by inspecting genes expected to change

## cluster 6 — 4 findings, rounds [0, 1, 2, 4]
cited units:
- `unit:3.11` [results] The following criteria were applied for differential gene expression analysis and interpretation: (i) only annotated genes deposited in the Pseudomonas genome database (Winsor et a
- `unit:3.66` [results] As judged from the RNA-seq data, the genes required for PVD biosynthesis and transport (Lamont and Martin, 2003), for heme uptake (has locus; Ochsner et al., 2000a), the Feo system
- `unit:3.67` [results] In addition, the majority of these genes was apparently not efficiently translated in neither the control nor in the colistin treated samples (≤50 Ribo-seq reads).
- `unit:3.68` [results] Visual inspection of their sequencing profiles in the UCSC Genome Browser (Wolfinger et al., 2015) revealed a very low ribosomal coverage (Supplementary Figure 2), which might be c
- `unit:3.69` [results] For example, siderophore synthesis in Pseudomonas sp. is fully inhibited at >4–10 μM iron (Meyer, 1978; Dumas et al., 2013), a concentration far below of what was used in our exper
- `unit:3.70` [results] Counterintuitively, the genes for pyochelin synthesis and uptake are apparently translated in the presence of colistin (Table 1 and Supplementary Table 1).
- `unit:3.74` [results] Therefore, an explanation for the apparent translation of the PCH genes remains elusive.
variants:
- r0 imp2.16 Iron homeostasis analysis performed under conditions that suppress the system under study
- r1 imp2.11 Circular use of the Ribo-seq read filter to claim lack of translation
- r2 imp2.82 Asymmetric, arbitrary low-expression cut-offs (100 RNA-seq vs 50 Ribo-seq reads) bias cross-platform comparisons
- r4 imp2.13 Iron-replete culture conditions confound interpretation of iron-homeostasis gene expression

## cluster 7 — 3 findings, rounds [0, 1, 6]
cited units:
- `unit:3.11` [results] The following criteria were applied for differential gene expression analysis and interpretation: (i) only annotated genes deposited in the Pseudomonas genome database (Winsor et a
- `unit:3.18` [results] Moreover, 173 and 75 transcripts displayed opposite FC values in the two data sets after treatment with colistin and tobramycin, respectively (Figure 2 and Supplementary Table 1).
- `unit:3.19` [results] These results showed that the differentially abundant transcripts observed with RNA-seq did not highly correlate with the outcome of the Ribo-seq analyses and vice versa.
- `unit:3.20` [results] An explanation for this observation could be that the expression of these genes is post-transcriptionally regulated.
- `unit:3.6` [results] The correlation coefficient between the average Ribo-seq and RNA-seq BaseMean expression values was 0.68 for the control, 0.81 for colistin, and 0.91 for tobramycin treated samples
variants:
- r0 imp2.67 'Opposite FC' genes reported without formal test of the RNA-seq vs Ribo-seq difference
- r1 imp3.03 High global RNA-seq/Ribo-seq correlation is not reconciled with the conclusion of poor concordance
- r6 imp2.42 'Opposite FC' genes reported without statistical framework for direction reversal

## cluster 8 — 2 findings, rounds [0, 1]
cited units:
- `unit:3.21` [results] In any case, the patterns of PseudoCAP functional class distribution of annotated transcripts with altered expression in response to colistin or tobramycin were similar for the tra
- `unit:3.27` [results] PseudoCAP functional class distribution of annotated genes with altered expression in response to colistin or tobramycin.
- `unit:3.37` [results] At a glance, energy metabolism-, translation-, and transcription- functional classes of genes were up-regulated after colistin exposure.
- `unit:3.38` [results] On the other hand, colistin appears to negatively affect the abundance of mRNAs encoding functions involved in transport of small molecules, motility and attachment.
- `unit:3.39` [results] Moreover, it translationally impaired expression of membrane protein genes (Figure 4).
- `unit:3.40` [results] The functional classes representing the majority of predominantly positively affected genes by tobramycin are related to transcriptional regulators, RNA processing and translation,
- `unit:3.41` [results] Interestingly, motility and attachment genes were prominently down-regulated by tobramycin at the transcriptional level, whereas amino acid biosynthesis and metabolism genes were a
variants:
- r0 imp2.26 PseudoCAP functional class distribution 'similarity' claimed without statistical testing
- r1 imp2.91 Functional-class enrichment claims are not supported by any statistical test

## cluster 9 — 2 findings, rounds [1, 6]
cited units:
- `unit:4.1` [captions] Scatter plots showing the correlation between normalized RNA-seq and Ribo-seq sequencing reads (BaseMean) obtained from two biological replicates of (A) control, (B) colistin, and 
- `unit:4.6` [captions] Scatter plots showing the correlation between gene expression fold-changes in RNA-seq and Ribo-seq data obtained after (A) colistin treatment and (B) tobramycin treatment.
- `unit:4.7` [captions] The X-axis corresponds to the RNA-seq data, or transcriptome, and the Y-axis to the Ribo-seq data, or translatome.
variants:
- r1 imp2.25 Fold-change scatter plot axes transformation not specified, biasing the reported concordance
- r6 imp2.58 Fold-change correlation analyses computed from n=2 replicates without uncertainty

## cluster 10 — 2 findings, rounds [2, 7]
cited units:
- `unit:3.2` [results] The cultures reached OD600 of 2 approximately 2 h after exposure to the antibiotics, as can be inferred from Supplementary Figure 1.
- `unit:3.3` [results] As a control, total RNA and ribosome protected mRNA fragments (ribosomal footprints) were isolated from cultures grown without antibiotics.
variants:
- r2 imp3.36 Single late-exponential/early-stationary time point (OD600 ≈ 2) confounds treatment effects with growth-phase effects
- r7 imp3.56 Single time point cannot separate direct antibiotic effects from secondary stress responses

## cluster 11 — 2 findings, rounds [3, 7]
cited units:
- `unit:5.4` [discussion] Moreover, the study disclosed a colistin-dependent de-regulation of the AlgU regulon and an up-regulation of the MexT regulon taking on a previously undescribed roles in defense ag
- `unit:5.5` [discussion] Depiction of novel functions/pathways revealed in this study that are de-regulated upon (A) colistin and (B) tobramycin treatment.
- `unit:5.6` [discussion] Major genes/pathways that are down-regulated and up-regulated based on the RNA-seq and/or Ribo-seq data are highlighted in rose and green, respectively.
- `unit:5.7` [discussion] Positive- and negative regulation of gene expression is denoted by arrows and blocked lines, respectively.
- `unit:5.8` [discussion] RIP - regulated intramembrane proteolysis.
- `unit:6.1` [captions] Depiction of novel functions/pathways revealed in this study that are de-regulated upon (A) colistin and (B) tobramycin treatment.
- `unit:6.2` [captions] Major genes/pathways that are down-regulated and up-regulated based on the RNA-seq and/or Ribo-seq data are highlighted in rose and green, respectively.
- `unit:6.3` [captions] Positive- and negative regulation of gene expression is denoted by arrows and blocked lines, respectively.
- `unit:6.4` [captions] RIP - regulated intramembrane proteolysis.
variants:
- r3 imp1.61 Figure 5 and Figure 6 carry identical captions
- r7 imp0.37 Discussion references 'Figure 5' for content whose captions are filed under Figure 6

## cluster 12 — 1 findings, rounds [0]
cited units:
- `unit:2.33` [methods] Ribosome protected mRNA fragments (ribosomal footprints) ranging in size of 20–40 nucleotides were removed and eluted from the polyacrylamide gel by overnight incubation in elution
- `unit:2.36` [methods] Pipin PrepTM was used to purify the 140–160 bp cDNA products which corresponded to adapter-ligated 20–40 nucleotide long ribosomal footprints.
variants:
- r0 imp3.45 Ribo-seq footprint size window (20–40 nt) is far wider than accepted practice

## cluster 13 — 1 findings, rounds [0]
cited units:
- `unit:3.94` [results] (2015) predicted that the primary regulon of the alternative sigma factor σ22 (AlgU or AlgT) in PA14 comprises 341 genes, while their mRNA profiling approach uncovered 222 genes th
- `unit:3.95` [results] Our RNA-seq and Ribo-seq data sets show that colistin caused a change in expression at the transcriptional and/or the translational level of 141 out of those 222 AlgU-dependent gen
variants:
- r0 imp2.21 AlgU regulon overlap reported without enrichment statistics or multiple-testing correction

## cluster 14 — 1 findings, rounds [0]
cited units:
- `unit:3.100` [results] When compared with the PA14 WT strain, the minimal inhibitory concentration of colistin for PA14ΔalgU was approximately fourfold reduced (Supplementary Figure 3), showing that the 
- `unit:3.99` [results] In view of our studies, we compared the susceptibility toward colistin of PA14 with an isogenic in frame algU deletion mutant.
variants:
- r0 imp2.44 MIC comparison reported without replicates, variance, or statistical test

## cluster 15 — 1 findings, rounds [2]
cited units:
- `unit:3.6` [results] The correlation coefficient between the average Ribo-seq and RNA-seq BaseMean expression values was 0.68 for the control, 0.81 for colistin, and 0.91 for tobramycin treated samples
- `unit:3.7` [results] Similar ρ-values have been also reported by other studies (Blevins et al., 2018).
variants:
- r2 imp2.37 Spearman ρ values compared to a single literature reference without confidence intervals or replicate-level uncertainty

## cluster 16 — 1 findings, rounds [5]
cited units:
- `unit:2.23` [methods] Ribosome profiling of elongating ribosomes (Ribo-seq; Ingolia et al., 2009) was performed with the same cultures as used for the RNA-seq analyses.
- `unit:2.7` [methods] 10 ml samples were withdrawn for RNA-seq analyses, while the remaining culture volume was used for the Ribo-seq experiments.
variants:
- r5 imp3.4 Ribo-seq has no independent biological replication (same cultures split with RNA-seq)

## cluster 17 — 1 findings, rounds [5]
cited units:
- `unit:4.13` [captions] Gene expression response of PA14 grown in the presence of colistin versus untreated control.
- `unit:4.14` [captions] Gene expression response of PA14 grown in the presence of tobramycin versus untreated control.
- `unit:4.8` [captions] PseudoCAP functional class distribution of annotated genes with altered expression in response to colistin or tobramycin.
variants:
- r5 imp2.27 PAO1-specific PseudoCAP functional classification applied to PA14 data

## cluster 18 — 1 findings, rounds [6]
cited units:
- `unit:0.7` [abstract] Moreover, we report that the adverse effects of tobramycin on translation are countered with enhanced expression of genes involved in stalled ribosome rescue, tRNA methylation and 
- `unit:1.38` [intro] Concerning tobramycin, Pae seemingly goes through metabolic changes and envelope remodeling to prevent drug uptake, whereas its ramifications on translational processes are met wit
- `unit:2.24` [methods] Upon culture growth, the cells were treated for 10 min with chloramphenicol (300 μg/ml) to stop translation, and then harvested by centrifugation at 8,000 g for 15 min at 0°C.
variants:
- r6 imp3.22 Chloramphenicol pre-treatment confounds the Ribo-seq signal that the manuscript interprets as tobramycin-specific stalled-ribosome rescue

## cluster 19 — 1 findings, rounds [7]
cited units:
- `unit:2.23` [methods] Ribosome profiling of elongating ribosomes (Ribo-seq; Ingolia et al., 2009) was performed with the same cultures as used for the RNA-seq analyses.
- `unit:2.32` [methods] The samples were then treated with DNase I (TURBOTM DNase, Thermo Scientific) and separated on a 15% polyacrylamide gel containing 8M urea.
- `unit:2.33` [methods] Ribosome protected mRNA fragments (ribosomal footprints) ranging in size of 20–40 nucleotides were removed and eluted from the polyacrylamide gel by overnight incubation in elution
variants:
- r7 imp3.4 Ribo-seq performed without exogenous spike-in controls for footprint normalization

## cluster 20 — 1 findings, rounds [7]
cited units:
- `unit:2.20` [methods] Differential gene expression analysis was performed with DESeq (Anders and Huber, 2010).
variants:
- r7 imp3.28 Use of the original DESeq rather than DESeq2 for differential expression

## cluster 21 — 1 findings, rounds [7]
cited units:
- `unit:2.13` [methods] Hundred bp single end sequence reads were generated using the Illumina HiSeq200 platform at the in house Next Generation Sequencing Facility (VBCF, Vienna, Austria1).
- `unit:2.14` [methods] Quality control assessment of the raw reads using FastqQC2 obviated further pre-processing.
variants:
- r7 imp2.59 Claim that FastQC 'obviated further pre-processing' is implausible for 100-bp SE Ribo-seq/RNA-seq libraries