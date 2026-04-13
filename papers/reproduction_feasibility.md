# NIH Reproducibility Study: AI Agent Reproduction Feasibility Assessment

**Date:** 2026-04-09
**Assessor:** AI Agent (Claude Opus 4.6)
**Scope:** 6 papers across genomics/omics, imaging, clinical/EHR, and wet-lab modalities

---

## Paper 01 — HDM Multi-Omics Profiling (Neoplasia)

**PMID:** 41610471 | **Current Score:** 4/10 (40%)

### What Could Be Reproduced

1. **RNA-seq differential expression (Fig 4A: 1,390 DEGs in normal lung, 599 DEGs in tumor).** The GEO accession GSE308855 contains RNA-seq count matrices. An agent could download the processed counts, run DESeq2 with the design described in methods (HDM vs Vehicle, by tissue type), apply FDR < 0.05 and |log2FC| >= 1 cutoffs, and compare DEG lists to the published figures. The methods section specifies STAR v2.3.5a alignment and DESeq2, which are standard and well-documented.

2. **Methylation analysis (Fig 5-6).** GSE317298 contains Illumina methylation array data. An agent could reconstruct the RnBeads pipeline to identify differentially methylated regions using the sample_annotation.csv already in the repo (6 samples: 3 Vehicle tumor, 3 HDM tumor).

3. **Immune deconvolution.** mMCP-counter is a published R package with clear inputs (expression matrix) and outputs (immune cell scores). An agent could replicate the immune profiling from the RNA-seq data.

4. **Pathway enrichment.** ConsensusPathDB analysis from the DEG lists is straightforward to reproduce.

### Barriers

- **GitHub repo is empty of code.** The repo contains only output PDFs, an .Rproj file, and a sample annotation CSV. No R scripts were ever committed (confirmed via git history). The agent must reconstruct all analysis code from the methods section.
- **GEO data not yet downloadable.** The automated pipeline could not download files from GSE308855 or GSE317298. These may be recently deposited and not yet fully processed by GEO. Manual verification needed.
- **WGS mutation analysis requires raw FASTQ processing.** SRA accession PRJNA1402948 contains whole-genome duplex sequencing data requiring DupCaller and ensemble variant calling -- a complex, compute-intensive pipeline that would need HPC resources.
- **In vivo experimental results (Fig 1, 2, 7) are not computationally reproducible** -- they depend on mouse experiments, bioluminescence imaging, and histopathology.

### Estimated Reproducibility: 40-50% of computational findings

The RNA-seq DEG analysis (Fig 4A), pathway enrichment, immune deconvolution, and methylation analysis are all reconstructible from methods descriptions + GEO data. The WGS mutation burden analysis and all wet-lab results are not feasible.

### Time Estimate: 3-5 days

- Day 1: Download GEO data, reconstruct DESeq2 pipeline
- Day 2: Run differential expression, compare DEG lists
- Day 3: Methylation analysis with RnBeads
- Day 4-5: Immune deconvolution, pathway analysis, result comparison

---

## Paper 03 — WMH Amyloid PET Imaging (Neurobiology of Aging)

**PMID:** 41483724 | **Current Score:** 1/10 (10%)

### What Could Be Reproduced

1. **Statistical methodology verification.** The linear mixed-effects models are clearly described (WMH growth ~ beta-amyloid * time + covariates). An agent could verify the statistical framework is appropriate and correctly specified.

2. **With registered data access (~2-4 weeks for approval):**
   - OASIS3 is the most accessible (free registration at oasis-brains.org, typically approved within days)
   - ADNI requires DUA approval (adni.loni.usc.edu, typically 1-2 weeks)
   - AIBL requires application (aibl.org.au, longest approval timeline)
   - If all three datasets obtained, the full LME analysis could be reproduced

3. **Partial reproduction with OASIS3 alone.** OASIS3 includes both FLAIR MRI and amyloid PET. An agent could run TrUE-Net WMH segmentation and replicate the analysis for the OASIS3 subset (~360 of the 1,243 total subjects).

### Barriers

- **All three datasets require registration/DUA.** There is NO way to reproduce this study without registering for at least one dataset. This is a hard barrier for fully automated reproduction.
- **No code shared.** The paper provides no analysis code, no code availability statement. The agent must implement: TrUE-Net WMH segmentation, FSL FLIRT/FNIRT registration, CapAIBL amyloid PET processing, centiloid harmonization, and the full LME modeling pipeline.
- **Image processing pipeline is complex.** TrUE-Net, FSL, and CapAIBL require specific neuroimaging environments and substantial compute.
- **Centiloid harmonization across 3 cohorts** requires cohort-specific PET processing parameters that may not be fully described in the methods.

### Estimated Reproducibility: 5-15% without registration; 50-60% with approved data access

Without data access, only the statistical methodology can be verified for plausibility. With OASIS3 access alone, a partial single-cohort replication is possible.

### Time Estimate: 2-4 weeks (including data access approvals)

- Week 1-2: Data access applications, environment setup
- Week 3: Image processing pipeline (TrUE-Net, FSL, PET processing)
- Week 4: LME modeling and result comparison

---

## Paper 04 — Diffusion MRI Spatial Gradient (Magnetic Resonance in Medicine)

**PMID:** 41578418 | **Current Score:** 7/10 (70%)

### What Could Be Reproduced

1. **Core algorithm on STE data.** The authors' own STE dataset (10 in vivo + 1 ex vivo brain, ~4.8 GB) is publicly available on NITRC without login. The MATLAB code (estimateSpatialGradient function) is also on NITRC with source code and tutorial (EXAMPLE.m). An agent could run the complete pipeline on STE data to reproduce the angle comparison results (theta_L: 47.4/46.7 degrees, theta_F: 43.3/40.8 degrees).

2. **MATLAB-to-Python translation.** The mathematical framework is clearly described (extended DTI model, pattern search optimization, Equation 5). An agent could translate the MATLAB toolbox to Python using numpy/scipy, then validate against the MATLAB outputs on the same STE data.

3. **HCP analysis (with free registration).** HCP Young Adult data requires a free ConnectomeDB account. With access, the 617-subject analysis could be reproduced.

4. **Multi-TE dataset.** Available via ScienceDB DOI. The 3-subject, 8-TE analysis is reproducible.

### Barriers

- **MATLAB license required.** The original code requires a proprietary MATLAB license. No free alternative is provided. Compiled binaries are Linux/Windows only (no macOS).
- **Python translation is non-trivial.** The pattern search optimization, CSA-ODF computation, and Hough tractography involve specialized numerical methods. Translation would require careful validation.
- **HCP data requires free account registration** -- not a hard barrier but prevents fully automated download.
- **Compute requirements.** Processing 617 HCP subjects is computationally intensive.

### Estimated Reproducibility: 60-75% of findings

The STE dataset results are fully reproducible with MATLAB. Python translation would allow the core algorithm validation without a MATLAB license. HCP results require registration but are then straightforward.

### Time Estimate: 5-8 days

- Day 1-2: Download STE data, set up MATLAB or translate core algorithm to Python
- Day 3-4: Run spatial gradient estimation on STE data, compare angle distributions
- Day 5-6: Register for HCP, download subset, run on HCP data
- Day 7-8: Multi-TE analysis, statistical comparisons, result matching

---

## Paper 05 — Cushing DXA Body Composition (Journal of Pediatrics)

**PMID:** 41349930 | **Current Score:** 3/10 (30%)

### What Could Be Reproduced

1. **All primary statistical comparisons.** The Figshare dataset (69 subjects, 42 columns) contains the exact data needed: BMI, body composition (fat %, lean mass %), fat distribution (trunk-to-limb ratio), and cardiometabolic labs (HgbA1c, lipids, etc.). An agent could directly replicate:
   - t-tests for CD vs controls (Fig 2: total fat %, lean mass %)
   - Wilcoxon rank-sum tests for non-normal variables (height z-score)
   - Fisher's exact / chi-square tests for categorical variables
   - Partial Spearman correlations adjusted for age and sex (HgbA1c vs BMI z-score: rs=0.66)

2. **All Table 1 descriptive statistics.** Sample characteristics are directly computable from the Figshare data.

3. **Normality testing.** Shapiro-Wilk tests to determine parametric vs non-parametric test selection.

4. **Fat distribution analysis.** TLFMR calculations and group comparisons.

### Barriers

- **Figshare URL has a typo in the published paper** ("figsharecom" instead of "figshare.com"). The corrected URL works. The automated downloader may have failed due to this.
- **No code provided.** Analysis was done in R but no scripts shared. However, the statistical methods are simple and well-described -- an agent can implement them from scratch in minutes.
- **Raw DXA scans not available.** Only summary/processed data is on Figshare. The DXA scan-to-measurement extraction cannot be reproduced.
- **R package versions unspecified.** Minor concern for simple statistical tests.

### Estimated Reproducibility: 75-85% of reported findings

This is the most immediately reproducible paper in the set. The summary dataset + simple statistical methods mean an agent could replicate nearly every reported p-value and effect size within hours. The only gap is the DXA scan processing itself.

### Time Estimate: 4-8 hours

- Hour 1-2: Download Figshare Excel, load and clean data
- Hour 3-4: Implement all group comparisons (t-tests, Wilcoxon, Fisher's)
- Hour 5-6: Partial Spearman correlations, normality tests
- Hour 7-8: Compare all p-values and effect sizes to published values

---

## Paper 06 — Benzodiazepine Deprescribing Pilot Trial (JGIM)

**PMID:** 41840339 | **Current Score:** 2/10 (20%)

### What Could Be Reproduced

1. **Descriptive statistics verification.** The paper reports percentages and means for N=17 -- these can be checked for internal consistency (e.g., 82.4% = 14/17, 100% retention = 17/17, 6.3% recruitment = 17/268).

2. **Statistical method appropriateness.** An agent can verify that mixed-effects linear regression, Wilcoxon signed-rank tests, and McNemar's tests are appropriate for the study design and sample size.

3. **Power analysis / confidence interval verification.** Given the reported means, SDs, and N=17, an agent can back-calculate whether the reported 95% CIs are consistent (e.g., 60.5% dose reduction, 95% CI -69.9% to -51.3%).

4. **Effect size calculations.** From the reported summary statistics, Cohen's d and other effect sizes could be computed and compared.

### Barriers

- **No individual-level data shared.** Only aggregate summary statistics appear in the paper. No Figshare, no supplementary data file.
- **No code shared.** Stata 18.0 was used but no scripts provided.
- **N=17 is too small for meaningful statistical replication** -- results are inherently fragile.
- **Qualitative data (thematic analysis) is entirely non-reproducible** without interview transcripts.
- **PROMIS score trajectories** require individual longitudinal data to verify the mixed-effects models.

### Estimated Reproducibility: 10-15% of findings

Only arithmetic consistency checks and statistical method verification are possible. No primary analysis can be re-run.

### Time Estimate: 2-4 hours

- Hour 1: Extract all reported statistics from the paper
- Hour 2: Check arithmetic consistency (percentages, CIs from reported means/SDs)
- Hour 3-4: Verify CI calculations, assess statistical method appropriateness

---

## Paper 09 — VDAC Proteomics (Journal of Biological Chemistry)

**PMID:** 41354339 | **Current Score:** 4/6 (66.7%, wet-lab scoring)

### What Could Be Reproduced

1. **Proteomics reanalysis (Figures 1A/B, 4, 6, 7A, 8A).** Raw mass spectrometry data is on MassIVE (MSV000097150). An agent could:
   - Download the .raw files from MassIVE (public, no registration)
   - Re-run peptide identification and quantification using MaxQuant or Proteome Discoverer (the paper used PD 2.4)
   - Reproduce the differential protein expression analysis between WT and VDAC KO lines
   - Regenerate PCA plots and volcano plots
   - Replicate the VDAC isoform expression ratios (VDAC1 ~50%, VDAC2 ~30%, VDAC3 ~18%)

2. **Statistical analysis on processed data.** If processed abundance tables are included in the MassIVE deposit (common practice), an agent could skip the database search step and directly reproduce:
   - One-way ANOVA with Dunnett's post hoc tests
   - PCA analysis
   - Differential expression with volcano plots
   - g:Profiler pathway enrichment

3. **Isoform ratio calculations.** Label-free quantification of the three VDAC isoforms from the proteomics data.

### Barriers

- **MassIVE data not yet downloaded.** The automated pipeline lacked a MassIVE downloader, but the data is publicly accessible via FTP (ftp://massive.ucsd.edu/MSV000097150/).
- **Proteome Discoverer 2.4 is proprietary** (Thermo Fisher). An open-source alternative like MaxQuant or FragPipe could be used but may produce slightly different peptide identifications.
- **Raw file processing is compute-intensive.** LC-MS/MS raw files can be large (10-100+ GB total) and database searching is CPU-intensive.
- **No analysis code provided.** The Python/R code used for downstream analysis (Tidy Proteomics, Enhanced Volcano) is not shared.
- **Wet-lab results (Seahorse, microscopy, CRISPR) are not computationally reproducible.** Figures 2, 3, 5 require physical experiments.
- **Hexokinase localization and fuel dependency assays** (Fig 8) are entirely wet-lab and cannot be reproduced computationally.

### Estimated Reproducibility: 30-40% of all findings (proteomics figures only)

The proteomics reanalysis covering Figures 1A/B, 4, 6, 7A, 8A is feasible. This represents approximately 6 of 8 main figures, but only the computational analysis components. The metabolic (Seahorse) and imaging results cannot be reproduced.

### Time Estimate: 5-7 days

- Day 1: Download raw MS data from MassIVE
- Day 2-3: Database search with MaxQuant or FragPipe (compute-intensive)
- Day 4-5: Differential expression, PCA, volcano plots, pathway enrichment
- Day 6-7: Compare all quantitative results to published figures

---

## Summary Table

| Paper | Modality | Data Available | Code Available | Est. Reproducible | Time | Priority |
|-------|----------|---------------|----------------|-------------------|------|----------|
| 05 (Cushing DXA) | Clinical | Figshare Excel (complete) | None (simple stats) | **75-85%** | 4-8 hrs | **Highest** |
| 04 (Diffusion MRI) | Imaging | NITRC (public) | MATLAB (NITRC) | **60-75%** | 5-8 days | High |
| 01 (HDM Multi-omics) | Genomics | GEO (pending) | Empty GitHub repo | **40-50%** | 3-5 days | Medium |
| 09 (VDAC Proteomics) | Wet-lab | MassIVE (public) | None | **30-40%** | 5-7 days | Medium |
| 06 (Benzo Pilot) | Clinical | None | None | **10-15%** | 2-4 hrs | Low |
| 03 (WMH Amyloid) | Imaging | Gated (DUA) | None | **5-15%** | 2-4 wks | Lowest |

## Recommendations

1. **Start with Paper 05 (Cushing DXA).** Highest bang for buck -- complete data, simple statistics, reproducible in under a day. Fix the Figshare URL typo, download the Excel, and replicate every reported p-value.

2. **Paper 04 (Diffusion MRI) is the best-provisioned.** Authors shared both code and data. The MATLAB-to-Python translation is the main technical challenge but the mathematical framework is well-specified.

3. **Paper 01 (HDM Multi-omics) is a good test of "code-from-methods" reconstruction.** The empty GitHub repo is a common real-world scenario. DESeq2 is well-documented enough that an agent can reconstruct the pipeline, but GEO data availability must be confirmed first.

4. **Paper 09 (VDAC Proteomics) tests proteomics reanalysis capability.** The MassIVE data is public; the question is whether the agent can run a full database search pipeline or whether only pre-processed tables are available.

5. **Papers 03 and 06 have fundamental access barriers** that limit automated reproduction regardless of agent capability.
