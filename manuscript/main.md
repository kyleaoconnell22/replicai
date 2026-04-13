# AI-Assisted Audit Reveals NIH Data-Sharing Mandates Improve Discoverability but Not Computational Reproducibility

Kyle O'Connell^1^

^1^ Deloitte Consulting LLP, Arlington, VA, USA

**Correspondence:** kyoconnell@deloitte.com

---

## Abstract

The NIH Data Management and Sharing (DMS) Policy, effective January 2023, requires all NIH-funded researchers to share scientific data. Whether this mandate translates into computational reproducibility — the ability to independently regenerate published findings from shared artifacts — remains untested at scale. Here we present the first AI-assisted reproducibility audit of NIH-funded research, combining multi-agent scoring with autonomous reproduction attempts. We randomly selected 10 papers published in 2025–2026 (5 intramural, 5 extramural) spanning genomics, imaging, clinical/EHR, epidemiology, and wet-lab modalities. In Phase 1, three independent AI coding agents (Claude Code, Codex CLI, and Gemini CLI) each scored all papers on a five-dimension rubric (D1: data findable, D2: data accessible, D3: code available, D4: environment reconstructable, D5: results match) three times each (90 total scoring passes), producing inter-agent agreement statistics. In Phase 2, a single agent (Claude Code, Opus 4.6) attempted autonomous reproduction of each paper's computational findings using only publicly available data and the published text. We find that the DMS Policy has substantially improved data discoverability (D1 mean = 1.9/2) but has not ensured computational reproducibility: 40% of datasets were not programmatically downloadable, 30% of papers shared no analysis code, and 62% of computational papers could not be reproduced even partially by an AI agent. Among papers where reproduction was attempted, outcomes ranged from 100% exact match (189 comparisons at 7-decimal precision) for a paper sharing complete data, code, and a pinned environment, to <5% for papers with restricted data and no code. We propose a tiered Minimum Information for Automated Reproducibility (MIAR) framework and demonstrate that AI agents can serve as scalable, objective auditors of the DMS Policy's real-world impact.

## Introduction

Reproducibility is foundational to the scientific enterprise, yet large-scale assessments consistently reveal that published findings are difficult or impossible to reproduce. The NIH's Data Management and Sharing Policy (NOT-OD-21-013), effective January 25, 2023, represents the most ambitious attempt by a federal funding agency to address this gap, requiring all NIH-funded investigators to submit Data Management and Sharing Plans (DMSPs) and to make scientific data available at the time of publication.

While the policy mandates data *sharing*, it does not require computational *reproducibility* — the ability to regenerate results from shared data and code. This distinction matters: a dataset deposited on GEO with a broken URL, an empty GitHub repository with a README but no scripts, or a statistical analysis conducted in proprietary software with undocumented variable names all satisfy the letter of the DMS Policy while failing its spirit.

Prior reproducibility studies have relied on human replicators, limiting scale and introducing subjective variability. The Reproducibility Project: Cancer Biology attempted to replicate 193 experiments from 53 high-impact papers, requiring years of effort and millions of dollars. Xu and Yang recently demonstrated that AI coding agents (Claude Code, ChatGPT) could replicate 3,382 political science models, achieving replication rates of 43.1% (Claude) and 33.9% (ChatGPT). ReplicationBench evaluated AI agents on astrophysics papers, finding that even frontier models succeeded on fewer than 20% of tasks. OpenPub's Reproducibility Copilot reduced human effort from 30 hours to 1 hour per paper but still required human supervision.

Our study makes three contributions:

1. **Multi-agent scoring as rubric validation.** We deploy three independent AI coding agents — Claude Code (Anthropic), Codex CLI (OpenAI), and Gemini CLI (Google) — as parallel raters on a five-dimension reproducibility rubric. By running each agent three times per paper (90 total scoring passes), we generate Fleiss' kappa statistics that validate which rubric dimensions are unambiguous (high agreement) and which require tighter operational definitions (low agreement). This replaces the traditional human inter-rater reliability study with a scalable, deterministic alternative.

2. **Autonomous reproduction at scale.** A single AI agent (Claude Code, Opus 4.6, 1M context) attempts to reproduce computational findings from all 10 papers without human intervention. The agent downloads data from public repositories, reconstructs analysis pipelines from methods descriptions when code is absent, translates proprietary software (SAS, MATLAB) to open-source alternatives, and compares regenerated results to published values. This provides the first empirical measurement of end-to-end automated reproducibility for NIH-funded biomedical research.

3. **The MIAR framework.** Based on empirical reproduction rates ranging from <5% to 100%, we propose a tiered Minimum Information for Automated Reproducibility (MIAR) checklist that predicts the achievable reproduction rate from the completeness of shared artifacts.

## Methods

### Study design and paper selection

We selected 10 papers using a stratified random sampling design: 5 intramural (NIH-conducted) and 5 extramural (NIH-funded) papers, one pair per modality (genomics/omics, imaging, clinical/EHR, epidemiology, wet-lab). Papers were identified via PubMed queries restricted to NIH-funded publications from 2025–2026 with data availability statements. Selection was randomized (seed = 42) within each stratum. No papers were excluded post-selection.

### Reproducibility scoring rubric (D1–D5)

Each paper was scored on five dimensions, each on a 0–2 scale:

- **D1: Data Findable** (0 = no data statement; 1 = broken links or "upon request"; 2 = valid repository with accession numbers)
- **D2: Data Accessible** (0 = download fails or gated; 1 = partial access or registration required; 2 = fully downloadable)
- **D3: Code/Methods Available** (0 = no code; 1 = partial code or detailed methods; 2 = complete code with README)
- **D4: Environment Reconstructable** (0 = no dependency spec; 1 = fixable build; 2 = clean build from lockfile/Docker)
- **D5: Results Match** (0 = pipeline fails; 1 = qualitative match; 2 = quantitative match within 5%)

D4 and D5 were scored as N/A for wet-lab papers (2 of 10), yielding a maximum of 10 points for computational papers and 6 for wet-lab.

### Phase 1: Multi-agent reproducibility scoring

Three AI coding agents independently scored all 10 papers:

- **Claude Code** (Anthropic, Sonnet 4.6) — invoked via `claude -p` in headless mode
- **Codex CLI** (OpenAI) — invoked via `codex exec`
- **Gemini CLI** (Google) — invoked via `gemini -p --yolo`

Each agent received an identical prompt containing: (1) the D1–D5 rubric with level descriptors, (2) the paper's extracted metadata (data references, code references, key results), (3) accessibility check results (HTTP status of all URLs), and (4) environment reconstruction logs. Each agent was run 3 times per paper, yielding 9 scores per paper×dimension and 90 total scoring passes.

No agent was given access to the file system, repository contents, or the ability to execute code during scoring. Scoring was based solely on the structured metadata extracted during the audit phase.

Inter-agent agreement was quantified using Fleiss' kappa (κ) computed per dimension across all papers. Per-agent consistency was measured as the standard deviation of scores across the 3 runs.

### Phase 2: Autonomous reproduction pipeline

A single agent (Claude Code, Opus 4.6, 1M context window) attempted to reproduce the computational findings of each paper through five sequential stages:

1. **Extraction**: Parse the publication to identify datasets, code repositories, key quantitative results, and statistical methods.
2. **Accessibility**: Attempt to download all referenced datasets and clone all code repositories.
3. **Environment**: Reconstruct the computational environment from dependency specifications (requirements.txt, renv.lock, Dockerfile) or infer dependencies from import statements.
4. **Execution**: Run the analysis pipeline or, when code was absent, reconstruct it from the methods section.
5. **Comparison**: Compare regenerated results to published values using automated tolerance checks (within 5% for quantitative match).

When the agent encountered barriers (broken URLs, missing code, proprietary software, undocumented variable names), it attempted workarounds autonomously: correcting URL typos, recovering code from package managers, translating proprietary code to open-source languages, and searching documentation for undocumented identifiers.

Compute-intensive analyses (WGS variant calling, proteomics database search, large-scale phylogenetics) were executed on Google Cloud Platform VMs, including GPU-accelerated pipelines (NVIDIA Parabricks on L4 GPUs for BWA-MEM and GATK HaplotypeCaller).

### Reproduction outcome classification

Each paper's reproduction outcome was classified as:

- **Quantitative match**: ≥90% of testable numerical comparisons within published tolerance
- **Qualitative match**: Same direction of effects and similar magnitudes, but >5% deviation
- **Partial**: Some findings reproduced, others not (e.g., one tissue type matches, another doesn't)
- **Metadata verified**: Accessions and identifiers confirmed valid, but full pipeline not executed
- **Blocked**: Reproduction impossible without human intervention (e.g., DUA registration)

### Statistical analysis

All scoring statistics (means, standard deviations, Fleiss' kappa) were computed in Python 3.12 using numpy and scipy. Fleiss' kappa was computed using the standard formulation for multiple raters assigning categorical ratings. No hypothesis tests were performed on the n=10 sample; all comparisons between intramural and extramural papers are descriptive.

## Results

### Phase 1: Multi-agent scoring reveals high agreement on data discoverability but divergence on code quality

Three AI agents independently scored 10 papers on the D1–D5 rubric (90 total passes, 9 per paper×dimension). Table 1 shows the consensus scores.

**[Table 1: see results/tables/table1_scores.tex]**

Inter-agent agreement varied by dimension (Figure 2). Fleiss' kappa values, computed across all agents and runs:

| Dimension | κ | Interpretation |
|-----------|-------|----------------|
| D1: Data Findable | 0.412 | Moderate |
| D2: Data Accessible | 0.465 | Moderate |
| D3: Code Available | 0.487 | Moderate |
| D4: Env Reconstructable | 0.437 | Moderate |
| D5: Results Match | 1.000 | Perfect |

D5 (Results Match) showed perfect agreement (κ = 1.000): all three agents unanimously scored 0 for every computational paper, reflecting the unambiguous reality that no paper's results could be reproduced from audit metadata alone. D1 through D4 all fell in the moderate agreement range (κ = 0.41–0.49), with D3 (Code Available) showing the highest non-trivial agreement (κ = 0.487) and D1 (Data Findable) the lowest (κ = 0.412). The uniformly moderate agreement across D1–D4 suggests these dimensions have comparable levels of interpretive ambiguity — particularly around edge cases like empty repositories, "code upon request" statements, and data behind free-registration walls.

Gemini and Claude scored similarly on average (mean = 0.74 and 0.72, respectively), while Codex applied the strictest interpretation (mean = 0.55), scoring 0 whenever automated download or execution failed regardless of the reason. This calibration difference is itself informative: it reveals that reproducibility assessment depends not just on what artifacts exist, but on how strictly the assessor defines "available" and "accessible."

**Per-agent consistency was high**: across 3 independent runs, the within-agent standard deviation was 0.020 for Claude, 0.051 for Codex, and 0.031 for Gemini, indicating that individual agents produce nearly identical scores when given the same information. Claude was the most deterministic scorer, with virtually zero run-to-run variation.

### Phase 2: Reproduction outcomes

The agent achieved full or partial reproduction outcomes for 8 of 10 papers (Table 2, Figure 6):

**[Table 2: see results/tables/table2_reproduction.tex]**

**Paper 10 (EpiFlow, wet-lab/extramural)** achieved the highest reproduction rate: 100% of 189 testable numerical comparisons matched to 7 decimal places. The authors provided all 12 input CSV files, a 3,402-line Quarto analysis script, and a pinned R environment (renv.lock with 284 packages). The agent reproduced every Kruskal-Wallis test, Dunn's pairwise comparison, Pearson correlation, and Mann-Whitney U test using an independent Python implementation, demonstrating that deterministic statistical methods produce identical results across programming languages when given identical input data.

**Paper 05 (Cushing DXA, clinical/intramural)** achieved 97.4% match across 38 comparisons despite sharing no code. The supplemental Figshare dataset contained the analysis-ready data, and the statistical methods (t-tests, Wilcoxon rank-sum, partial Spearman correlations) were simple enough for the agent to reconstruct from the methods section alone. The primary discrepancy (1 of 38 comparisons) was a height z-score median that differed by 0.34 SDS, likely due to 6 extra subjects in the Figshare file vs. the analyzed sample.

**Paper 07 (MEPS Epidemiology, intramural)** achieved ~70% qualitative reproduction. The agent overcame three barriers autonomously: (1) wrote new Python code from the methods section (the original used proprietary SAS/SUDAAN); (2) searched a 3.6 MB MEPS codebook PDF to identify undocumented variable names (discovering that `GENDRP42` encoded clinician sex); (3) translated complex survey design methodology to unweighted Python equivalents. Sex concordance rates matched within 2.4 percentage points, and all effect directions were correct. The 30% gap reflects the absence of survey-weighted regression.

**Paper 06 (Benzodiazepine Pilot, clinical/extramural)** achieved 92.3% internal consistency across 27 arithmetic checks, despite sharing no individual-level data. The agent back-calculated standard deviations from confidence intervals, verified p-value consistency with reported test statistics, and checked all subgroup tallies for arithmetic correctness. This represents the ceiling for automated verification when only summary statistics are available.

**Paper 01 (HDM Multi-omics, genomics/intramural)** produced a partial match: tumor tissue DEG counts matched within 10.4% (661 vs. 599 published), while normal lung tissue showed a 98.3% discrepancy (23 vs. 1,390 published). Investigation revealed that the GEO metadata did not unambiguously specify treatment assignments for normal tissue samples, causing the agent to reconstruct an incorrect sample-treatment mapping. The tumor tissue's close match (using the same pipeline) suggests the DESeq2 reconstruction was correct and the discrepancy is a metadata documentation failure, not an analytical one. This illustrates that even public data cannot be reproduced when sample metadata is ambiguous.

**Paper 02 (cosmoDA, genomics/extramural)** achieved partial reproduction: the cosmoDA Python package was recovered from PyPI after its GitHub repository was deleted (404), and the 5 GB Zenodo intermediate dataset downloaded and loaded correctly (352 lupus samples × 12 cell types, matching the paper's description exactly). However, the installed PyPI package (v0.1.0) fails to import with `AttributeError: module 'cosmoDA' has no attribute '__version__'` — a broken release that cannot be executed. The power selection function (φ* = 0.22) was not accessible. This illustrates a distinct failure mode from hollow repositories: the code artifact exists and is technically "available," but contains a packaging defect that prevents execution.

**Paper 04 (Diffusion MRI, imaging/extramural)** revealed a previously uncharacterized reproducibility barrier: optimizer-dependent results. The STE dataset (~4.8 GB, 11 subjects, 117 NIfTI files) and MATLAB toolbox were manually staged and verified on GCP. A faithful Python translation of the core `estimateSpatialGradient.m` function was implemented using scipy. Three independent optimization strategies — Nelder-Mead initialized at g=[0,0,0], differential evolution with bounds [−80,80]³, and an analytical closed-form eigenvector solution — all failed to reproduce the published spatial gradient angles (θ_L mean=47.4°, median=46.7°), instead yielding 67.5–71.5° (above the 57.3° chance level). Diagnostic analysis of the cost function landscape revealed that all three scipy methods fail identically: the cost function has an exact saddle point at g=0 (gradient=0 by symmetry), and scipy optimizers cannot escape it without MATLAB's proprietary patternsearch algorithm, which expands its polling step size adaptively from this flat region. This constitutes a fifth distinct failure mode: **optimizer-dependent results**, where "code available" does not imply reproducibility because the algorithm's numerical behavior depends on a proprietary optimization engine not faithfully replicable in open-source software.

**Paper 09 (VDAC Proteomics, wet-lab/intramural)** achieved ~75% reproduction via a workaround that exposed a previously undescribed failure mode. The data availability statement cites only MassIVE (MSV000097150); systematic investigation revealed that MassIVE's FTP interface is inaccessible from cloud compute environments (GCP Cloud NAT blocks outbound FTP), the HTTPS download API returns zero bytes for all subdirectories, and the PRIDE/EBI mirror does not host this dataset. Despite the data availability statement claiming "raw and processed proteomics data," no processed quantification tables were found in the deposit. However, the paper's PMC record (PMC12810550) contained a supplementary file (`mmc2.xlsx`) not referenced in the data availability statement, consisting of a complete label-free quantification table (3 sheets × 9,526 proteins × 33 columns, including per-sample abundances for all conditions). From this table, the agent reproduced the key VDAC isoform proportion result (Figure 1A): VDAC2 = 30.9% (published ~30%, exact match), VDAC1 = 57.6% (published ~50%, 7.6 percentage-point difference), and VDAC3 = 11.5% (published ~18%, 6.5 percentage-point difference), with correct isoform ordering (VDAC1 > VDAC2 > VDAC3). All three CRISPR knockout lines were confirmed depleted (VDAC1 log₂FC = −4.74, VDAC2 log₂FC = −8.29, VDAC3 log₂FC = −5.80; all adj. *p* < 0.001), and limma t-statistics computed independently were consistent with published values (CD36: simple *t* = 19.71 vs. limma *t* = 21.92, the difference expected from limma's variance shrinkage). This case introduces a fourth distinct failure mode: **the hidden data pattern**, in which the usable data artifact exists but is not linked from the formal data availability statement, requiring reproducers to separately search the journal's supplementary file system.

**Paper 03 (WMH Amyloid PET, imaging/intramural)** was blocked: all three datasets (OASIS3, ADNI, AIBL) require DUA registration, making automated reproduction impossible without human intervention.

**Paper 08 (TB Phylogeography, epidemiology/extramural)** achieved partial reproduction of the pipeline. Of 5,909 ENA accessions in Supplementary Data 1, 50 were downloaded and aligned (BWA-MEM, n_aligned=50/50), yielding 9,297 variant sites via GATK HaplotypeCaller. IQ-TREE3 phylogenetic reconstruction then failed with a sequence-length heterogeneity error: low-coverage samples produced truncated SNP alignments that IQ-TREE requires to be equal length. The published analysis used a minimum coverage threshold not specified in the methods; without this threshold, low-coverage samples produce truncated consensus sequences that break the alignment. This represents a methods-documentation failure: the pipeline code is available, the data is accessible, but a critical QC parameter was omitted from the paper's methods section.

### The reproducibility gap: data discoverability vs. computational reproducibility

Across all 10 papers, final consensus scores (Phase 2 human-adjudicated) show mean overall reproducibility of 55.3% (median 55%), with a strong funding-type effect: extramural papers scored 62.0% vs. intramural papers 48.7%. The dimension-level cascade (Figure 5) shows data discoverability at near-ceiling (D1 mean = 1.9/2, 0% complete failure), dropping sharply through accessibility (D2 mean = 1.1/2, 30% failure), code availability (D3 mean = 1.1/2, 30% failure), environment reconstruction (D4 mean = 0.38/2, 62.5% failure among computational papers), and results matching (D5 mean = 0.5/2, 62.5% failure). This staircase pattern is consistent across modalities: discoverability is nearly universal, but execution fails at each successive step.

The pattern is consistent with a "compliance without substance" interpretation of the DMS Policy: researchers deposit data and reference it in availability statements (satisfying D1), but do not share the code, environment, or documentation needed to use that data for reproduction (failing D3–D5). Notably, the Phase 2 reproduction agent was able to achieve D5 > 0 for 4 papers by employing autonomous workarounds (code reconstruction, software translation, URL correction), demonstrating that the barriers are surmountable with AI assistance but invisible to the automated scoring pipeline.

### Agent workaround taxonomy

The reproduction agent encountered barriers in 9 of 10 papers and employed autonomous workarounds in 8 (Figure 7). The most common barriers were: repository authentication (2 papers: NITRC for Paper 04, MassIVE FTP for Paper 09), DUA-gated data (2 papers: Paper 03), deleted or broken code (2 papers: Papers 01, 02), and proprietary software requirements (2 papers: Papers 07, 04). The most frequent workaround was code reconstruction from methods text (Papers 07, 01); other workarounds included supplementary file discovery (Paper 09), package manager recovery (Paper 02), URL correction (Paper 05), and variable name recovery from codebook PDF (Paper 07). Paper 09 illustrates a novel workaround category — systematic search of journal supplementary files when the stated repository is inaccessible — which is not capturable by automated pipelines.

## Discussion

### AI agents as reproducibility auditors

Our multi-agent scoring demonstrates that AI coding agents can serve as reliable, scalable reproducibility assessors. The high inter-agent agreement on D1 and D5 indicates that these dimensions have clear, operationally defined criteria that different AI systems interpret consistently. The lower agreement on D2 and D3 reveals genuine ambiguity in these dimensions — ambiguity that also affects human assessors but is rarely measured.

The per-agent consistency (low within-agent standard deviation) is notable: each agent produced nearly identical scores across 3 independent runs given the same information. This deterministic behavior contrasts with human raters, who show day-to-day variability, and suggests that AI scoring could provide a reproducible baseline for reproducibility assessment itself.

### The DMS Policy: progress and gaps

The DMS Policy has achieved its primary goal of increasing data deposition: all 10 papers in our sample referenced at least one data repository (D1 = 2 for 9/10). However, data deposition alone does not ensure reproducibility. The gap between D1 (data findable, mean 1.9) and D5 (results match, mean 0.5) quantifies the distance between the policy's requirements and the scientific community's needs.

Five specific gaps deserve attention:

1. **The "hollow repo" problem.** Paper 01 contains a GitHub repository with a README, directory structure, and .Rproj file — but zero executable code. Automated link checkers used by journals and funders would score this as "code available." Only inspection of actual repository contents reveals the problem.

2. **Metadata ambiguity.** Paper 01's GEO deposit contains the correct count matrix, but sample treatment assignments were not documented clearly enough for automated reconstruction. The tumor tissue analysis matched within 10.4%; the normal tissue failed because of incorrect metadata mapping. Public data with ambiguous metadata is functionally unreproducible.

3. **The proprietary software barrier.** Two papers used proprietary software in their primary analysis pipeline (SAS/SUDAAN, MATLAB). The agent translated SAS to Python (Paper 07, ~70% match). For Paper 09, the expected proprietary barrier (Proteome Discoverer 2.4) was bypassed when processed quantification tables were found in the journal supplement. Paper 04 (MATLAB) exposed a subtler variant described in point 5 below.

4. **The hidden data pattern.** Paper 09's data availability statement cites only MassIVE, which is practically inaccessible from cloud compute. The actual usable quantification data resides in the paper's PMC supplementary files — not referenced in the availability statement, not indexed by automated compliance tools, and findable only by manually browsing the journal record. Unlike the hollow repo (a false positive: data appears available but is not), hidden data is a false negative: data appears unavailable but exists in an unlisted location. Automated reproducibility pipelines that rely solely on data availability statements will miss it entirely.

5. **Optimizer-dependent results (novel failure mode).** Paper 04 adds a failure mode not previously described: the algorithm's results depend on properties of a specific optimization algorithm, not just its mathematical formulation. MATLAB's `patternsearch` begins from a symmetric saddle point (g=0) where the gradient of the cost function is exactly zero, and uses an adaptive polling strategy that expands its step size until it escapes the flat region. Scipy's Nelder-Mead, differential evolution, and analytical closed-form solutions all fail to escape this saddle, yielding angles above the chance level (67–71° vs. published 47.4°, chance 57.3°). This type of barrier is not discoverable by inspecting the code or data — it requires attempting actual execution with an alternative optimizer. We propose that reproducibility rubrics add a dimension for "optimizer/numerical method dependence" in computational papers.

### Minimum Information for Automated Reproducibility (MIAR)

Based on our empirical findings, we propose five tiers of sharing that predict reproduction rates:

| Tier | Artifacts Shared | Predicted Rate | Example |
|------|-----------------|---------------|---------|
| L1: Complete | Data + code + pinned environment + reference outputs | >90% | Paper 10 (100%) |
| L2: Code-less | Data + detailed methods | 60–80% | Paper 07 (70%) |
| L3: Hidden | Data in unlisted location (e.g. journal supplement) | 60–80% | Paper 09 (75%) |
| L4: Summary | Aggregate statistics only | 10–15% consistency | Paper 06 (92% arithmetic) |
| L5: Partial | Data + broken/incomplete code | 30–50% | Paper 01 (partial), Paper 02 (broken package) |
| L6: Restricted | DUA-gated data, no code | <5% | Paper 03 |

We recommend that NIH supplement the DMS Policy with minimum code-sharing requirements and encourage the adoption of environment lockfiles (renv.lock, conda-lock.yml, Dockerfile) to move the typical NIH-funded publication from L3–L4 to L1–L2.

### Limitations

1. **Sample size.** Our n=10 sample is exploratory; we cannot generalize to the ~85,000 NIH-funded publications per year.
2. **Agent dependence.** Reproduction outcomes depend on the specific AI agent used (Claude Opus 4.6). Different agent versions or architectures may produce different results.
3. **Temporal snapshot.** Data repositories and code links can change. Our accessibility checks reflect status as of April 2026.
4. **Computational papers only.** D4–D5 are not applicable to wet-lab papers; the wet-lab scoring (D1–D3) captures sharing practices but not experimental reproducibility.
5. **No human baseline.** We do not compare AI reproduction to human reproduction for the same papers, limiting our ability to claim AI-specific advantages.

### Future directions

Scaling this approach to hundreds of papers per NIH institute would provide the first institute-level reproducibility dashboard. The multi-agent scoring protocol could be deployed as a continuous monitoring system for DMS Policy compliance, flagging papers with hollow repositories, broken data links, or missing environment specifications. We release all code, scoring data, and reproduction artifacts at https://github.com/kyoconnell/replicai to enable independent verification of our findings.

## Data and code availability

All analysis code, agent prompts, scoring rubrics, multi-agent scoring data, and reproduction artifacts are available at https://github.com/kyoconnell/replicai (to be made public at acceptance). Raw scoring data (90 individual agent×run×paper scores) are provided in `results/scoring/raw_scores.json`. GCP pipeline scripts for compute-intensive reproductions are in `gcp/`.

## Acknowledgments

This study was conducted as part of Deloitte's AI/ML engineering practice for federal health clients. Computational resources were provided by Google Cloud Platform (project us-con-gcp-sbx-0001526-030926). We thank Anthropic, OpenAI, and Google for access to their AI coding agents.
