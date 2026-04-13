# Paper 03 Reproduction Report — WMH and Amyloid PET Imaging

## Paper
PMID 41483724, "Regional growth rates of white matter hyperintensities are associated with beta-amyloid burden," Neurobiology of Aging (2026).

## Reproduction Method
- **Approach:** Methodology-only assessment (no data access)
- **Barrier:** All three datasets (OASIS3, ADNI, AIBL) require DUA registration; no code repository provided
- **Scope:** Statistical design review, covariate adequacy, tool validation, arithmetic consistency check

## Methodology Assessment

### 1. Linear Mixed-Effects Models — Appropriate
LME is the correct choice for this design. The study has repeated longitudinal MRI measures nested within subjects, who are nested within three cohorts. LME naturally handles unbalanced follow-up intervals, within-subject correlation, and between-cohort heterogeneity via random intercepts and slopes. Including cohort as a random or fixed effect (or stratifying) is standard for multi-site neuroimaging. No red flag here.

### 2. Amyloid x Time Interaction — Correctly Specified
The primary research question is whether baseline amyloid burden predicts the *rate* of WMH growth. The interaction term (amyloid x time) directly tests this: a significant positive coefficient means higher amyloid is associated with faster WMH accumulation over time. The reported slope of 0.021 (p<0.001) is interpretable as additional annual WMH growth per unit of baseline amyloid. This is the standard parameterization for this type of longitudinal question.

### 3. Covariates — Adequate with Minor Gaps
Age, sex, education, and APOE4 status are appropriate and expected. The inclusion of anti-hypertensive medication as a time-varying covariate is a strength, given that vascular risk is the primary confounder for WMH. The revised Framingham Stroke Risk Profile captures composite vascular burden. One gap: baseline WMH volume is not listed as a covariate, which matters because WMH growth rates are often proportional to baseline burden (regression to the mean concern). The use of log-transformation partially mitigates this but does not eliminate it.

### 4. TrUE-Net — Validated Tool
TrUE-Net (Li et al., 2022, NeuroImage) is a validated deep-learning method for WMH segmentation on FLAIR MRI, trained on multi-site data with demonstrated performance comparable to manual segmentation. It is a reasonable choice for harmonized multi-cohort analysis, and its use with FSL FLIRT/FNIRT for registration is standard practice.

### 5. Centiloid Harmonization — Standard
Harmonizing amyloid PET tracers (e.g., PiB, florbetapir, flutemetamol) to the Centiloid scale is the accepted field standard (Klunk et al., 2015). The 20 CL positivity threshold is within the commonly used range (15-25 CL depending on tracer and cohort). The CapAIBL pipeline for AIBL data is an established processing stream. No concerns.

### 6. Methodological Red Flags
- **No code or data availability statement** — limits reproducibility ceiling
- **Multiple imputation via chained equations** is mentioned but the number of imputations and convergence diagnostics are not reported in the extraction (may be in supplementary material)
- **Multiple comparisons across 5 regional WMH patterns** — correction method (if any) not specified in extraction; parietal finding (p=0.003) could be marginal after Bonferroni

## Arithmetic Consistency Check

| Claim | Value | Verification |
|-------|-------|-------------|
| Total N | 1,243 | Cohort sum: ~360 + ~600 + ~283 = ~1,243. **Consistent.** |
| Cross-sectional beta | 0.27, p<0.001 | Cannot verify without data; sign direction (positive WMH-amyloid association) aligns with literature |
| Longitudinal slope | 0.021, p<0.001 | Cannot verify; order of magnitude plausible for log-WMH annual growth per CL unit |
| Anti-HT medication | -0.019, p=0.002 | Sign direction correct (protective); magnitude comparable to amyloid effect — plausible |

The cohort-size arithmetic is the only verifiable check and it is consistent. Effect sizes and p-values cannot be independently verified without data but are directionally consistent with the existing literature on WMH-amyloid relationships.

## Reproduction Score

| Dimension | Score | Note |
|-----------|-------|------|
| D1 Data Findable | 1/2 | Three known datasets cited; all behind DUA |
| D2 Data Accessible | 0/2 | Registration required for all three |
| D3 Code Available | 0/2 | No code repository or availability statement |
| D4 Environment | 0/2 | No code to build from |
| D5 Results Match | 0/2 | Cannot execute without data or code |

**Total: 1/10 (10%)**

## Methodology Verdict
The statistical approach is sound. LME with amyloid-time interaction is the right model for this question, covariates are largely appropriate, and both TrUE-Net and Centiloid harmonization are validated field-standard tools. The methodology would score well on a design-quality rubric. The reproducibility deficit is entirely due to access barriers (DUA-gated data, no shared code), not analytical shortcomings.

## Estimated Ceiling Without Data Access: ~15%
Even a perfect methodology review cannot move the score above D1 partial credit. Full reproduction requires DUA approval for all three cohorts plus reconstruction of the analysis pipeline from the methods section alone.
