# Reproduction Report: Paper 06 (PMID 41840339)

**Paper:** Pharmacist-Led Taper with Brief Mindfulness-Informed CBT for Benzodiazepine Deprescribing in Older Adults: A Pilot Trial  
**DOI:** [10.1007/s11606-026-10356-z](https://doi.org/10.1007/s11606-026-10356-z)  
**PMC:** PMC13020675  
**Approach:** Arithmetic consistency checks on reported summary statistics (no raw data or code available)  
**Sample size:** N = 17, single-arm pilot trial  
**Analysis software:** Stata 18.0

---

## 1. Numerical Claims Extracted

| # | Claim | Source |
|---|-------|--------|
| 1 | Recruitment rate: 6.3% (17 of 268 eligible) | Results: Feasibility |
| 2 | Retention: 100% (17/17 completed all 6 visits) | Results: Feasibility |
| 3 | Mean remaining dose: 39.4% of baseline; 60.5 pp reduction (95% CI -69.9 to -51.3; p<.001) | Results: Outcomes |
| 4 | Mean DME decrease: 3.5 (95% CI -4.5 to -2.5; p<.001) from baseline 9.0 (SD 8.6) | Results: Outcomes |
| 5 | 3 stopped completely; 8 additional reduced >= 50% | Results: Outcomes |
| 6 | PROMIS Anxiety: 55.2 to 51.8, change = -3.5 (95% CI -6.5 to -0.7; p=0.02) | Results: Outcomes |
| 7 | PROMIS Anxiety >5pt subgroups: 6 decreased, 2 increased | Results: Outcomes |
| 8 | PROMIS Sleep: change = -1.7 (95% CI -4.9 to 1.5; p=0.30) | Results: Outcomes |
| 9 | PROMIS Sleep >5pt subgroups: 4 decreased, 2 increased | Results: Outcomes |
| 10 | 6-month sustainability: 14/17 (82.4%) same or lower dose; 2 returned to baseline; 1 higher | Results: Sustainability |
| 11 | 4 further tapered post-intervention; 2 stopped completely | Results: Sustainability |
| 12 | 5 started new medications (2 melatonin, 1 citalopram, 1 trazodone, 1 eszopiclone) | Results: Outcomes |
| 13 | Demographics: mean age 72.3 (SD 6.4), 29% female, mean 17.1 (SD 12.5) years benzo use | Results: Characteristics |
| 14 | Benzo indication: 6 anxiety, 5 insomnia, 6 both | Results: Characteristics |
| 15 | Baseline PROMIS Sleep categories: 2 moderate, 5 mild, 10 normal | Results: Characteristics |
| 16 | Baseline PROMIS Anxiety categories: 3 moderate, 6 mild, 8 normal | Results: Characteristics |
| 17 | Recruitment flow: 446 contacted, 105 unreachable, 73 ineligible, 268 remaining | Results: Feasibility |
| 18 | Harmful/beneficial Likert change: 5.6 to 4.6 (p=.047) | Results: Outcomes |

---

## 2. Arithmetic Consistency Checks

### Check 1: Recruitment Rate 6.3% = 17/268
- **Computed:** 17/268 = 6.34%, rounds to 6.3%
- **Verdict:** CONSISTENT

### Check 2: Retention Rate 100% = 17/17
- **Computed:** 17/17 = 100.0%
- **Verdict:** CONSISTENT

### Check 3: Dose Reduction 60.5% Consistent with 39.4% Remaining
- **Computed:** 100.0% - 39.4% = 60.6%
- **Explanation:** If unrounded mean remaining = 39.45%, then 100 - 39.45 = 60.55%, which rounds to 60.5% (reported) and 39.4% (reported). Standard rounding artifact.
- **Verdict:** CONSISTENT

### Check 4: DME Change (3.5) vs. Percentage Reduction (60.5%) of Baseline (9.0 DME)
- **Naive calculation:** 9.0 x 0.605 = 5.445, not 3.5
- **Explanation:** The 60.5% is the mean of individual percentage reductions (mean of ratios), while 3.5 DME is the mean of individual absolute reductions (mean of differences). Because baseline doses varied widely (SD = 8.6 on a mean of 9.0), these two quantities are not arithmetically linked. Participants with low baseline doses who achieved high percentage reductions would contribute heavily to the 60.5% but little to the absolute DME change.
- **Verdict:** CANNOT FULLY VERIFY (requires individual-level data; no arithmetic error evident)

### Check 5: PROMIS Anxiety 55.2 to 51.8 = -3.5 Points
- **Computed:** 51.8 - 55.2 = -3.4, not -3.5
- **Explanation:** The paper states "Mean PROMIS anxiety scores decreased from 55.2 to 51.8 (-3.5 point change)," implying the -3.5 is the difference of those two means. However, 55.2 - 51.8 = 3.4, not 3.5. This 0.1-point discrepancy is most likely a rounding artifact (e.g., unrounded values 55.24 and 51.74 would yield 3.50). Alternatively, the -3.5 is the mixed-effects model coefficient, which may differ slightly from the raw mean difference.
- **Verdict:** MINOR INCONSISTENCY (0.1-point discrepancy; likely rounding)

### Check 6: PROMIS Sleep CI Symmetry
- **CI:** -4.9 to 1.5; midpoint = (-4.9 + 1.5)/2 = -1.7
- **Point estimate:** -1.7 (matches midpoint exactly)
- **Margin:** 3.2 each side
- **Verdict:** CONSISTENT

### Check 7: PROMIS Anxiety CI Symmetry
- **CI:** -6.5 to -0.7; midpoint = (-6.5 + -0.7)/2 = -3.6
- **Point estimate:** -3.5 (does not match midpoint of -3.6)
- **Lower margin from -3.5:** 3.0; upper margin: 2.8 (asymmetric)
- **Explanation:** Slight asymmetry is common in mixed-effects CIs or results from independent rounding of each bound. If the true CI were (-6.48 to -0.72), all three values round correctly and the midpoint is -3.60, near -3.5 within rounding tolerance.
- **Verdict:** MINOR INCONSISTENCY (CI midpoint off by 0.1 from point estimate; likely rounding)

### Check 8: 3/17 Stopped Completely
- **Computed:** 3/17 = 17.6%
- **Paper reports raw count only, no percentage claim**
- **Verdict:** CONSISTENT

### Check 9: Dose Reduction Subgroups (3 + 8 = 11)
- **3 stopped completely + 8 additional reduced >= 50% = 11 total at >= 50% reduction**
- **Remaining 6 reduced by < 50% (since all 17 reduced their dose)**
- **Verdict:** CONSISTENT

### Check 10: 6-Month Sustainability 82.4% = 14/17
- **Computed:** 14/17 = 82.35%, rounds to 82.4%
- **Verdict:** CONSISTENT

### Check 11: 6-Month Breakdown Sums to N
- **14 (same or lower) + 2 (returned to pre-intervention) + 1 (higher than pre-intervention) = 17**
- **Verdict:** CONSISTENT

### Check 12: Baseline PROMIS Sleep Categories Sum to N
- **2 moderate + 5 mild + 10 normal = 17**
- **Verdict:** CONSISTENT

### Check 13: Baseline PROMIS Anxiety Categories Sum to N
- **3 moderate + 6 mild + 8 normal = 17**
- **Verdict:** CONSISTENT

### Check 14: PROMIS Anxiety > 5-Point Change Subgroups
- **6 decreased > 5 pts + 2 increased > 5 pts + 9 within 5 pts = 17**
- **Verdict:** CONSISTENT

### Check 15: PROMIS Sleep > 5-Point Change Subgroups
- **4 decreased > 5 pts + 2 increased > 5 pts + 11 within 5 pts = 17**
- **Verdict:** CONSISTENT

### Check 16: New Medications Itemization
- **2 melatonin + 1 citalopram + 1 trazodone + 1 eszopiclone = 5 participants**
- **Verdict:** CONSISTENT

### Check 17: 29% Female with N = 17
- **5/17 = 29.4%, rounds to 29%**
- **Verdict:** CONSISTENT

### Check 18: Post-Intervention Further Tapering Coherence
- **4 further tapered after intervention; 2 of those stopped completely**
- **Original 3 stopped during intervention + 2 more = 5 total off at 6 months (plausible)**
- **Verdict:** CONSISTENT

### Check 19: Recruitment Flow Arithmetic
- **446 contacted - 105 unreachable - 73 ineligible = 268 remaining**
- **Verdict:** CONSISTENT

### Check 20: Dose Reduction CI Symmetry
- **CI:** -69.9 to -51.3; midpoint = -60.6; point estimate = -60.5
- **Margins:** 9.2 (lower) vs. 9.4 (upper) -- nearly symmetric, within rounding
- **Verdict:** CONSISTENT

### Check 21: DME Change CI Symmetry
- **CI:** -4.5 to -2.5; midpoint = -3.5; margin = 1.0 each side
- **Perfectly symmetric**
- **Verdict:** CONSISTENT

---

## 3. Summary Table

| Verdict | Count | Checks |
|---------|-------|--------|
| CONSISTENT | 18 | 1, 2, 3, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21 |
| MINOR INCONSISTENCY | 2 | 5 (PROMIS Anxiety mean diff 3.4 vs 3.5), 7 (Anxiety CI midpoint -3.6 vs -3.5) |
| CANNOT FULLY VERIFY | 1 | 4 (DME vs. percentage reduction cross-check requires individual data) |
| INCONSISTENT | 0 | -- |

---

## 4. Percentage of Claims Verifiable from Summary Statistics

**20 of 21 checks (95.2%) could be verified from summary statistics alone.**

The single unverifiable check (DME absolute change vs. percentage reduction) requires individual-level data because the mean of individual ratios does not equal the ratio of means when baseline doses have high variance (SD 8.6 on mean 9.0).

---

## 5. Overall Assessment

The paper's reported statistics show strong internal arithmetic consistency. No hard inconsistencies were identified. The two minor discrepancies (both 0.1-point differences in the PROMIS Anxiety results) are most parsimoniously explained by rounding -- the point estimate and CI bounds were each rounded independently from more precise values, creating trivial mismatches when the rounded values are compared.

Key observations:
- **All count-based checks pass:** Every reported subgroup, category breakdown, and recruitment flow sums exactly to the expected total (N=17 or N=268).
- **All percentages are arithmetically correct** when derived from the reported counts.
- **Confidence intervals are appropriately symmetric** (or nearly so) around their point estimates across all outcomes.
- **The PROMIS Anxiety rounding issue (Checks 5 and 7) is connected:** If the true model estimate was -3.50 with a CI of approximately (-6.48 to -0.72), this would yield -3.5 (-6.5 to -0.7) after rounding, while 55.2 - 51.8 = 3.4 because those means were also independently rounded.
- **No data or code were shared** beyond the ClinicalTrials.gov registration (NCT06119308), so computational reproducibility cannot be assessed.

**Reproducibility classification:** Arithmetically consistent at the summary-statistic level. No evidence of calculation errors, fabrication, or transcription mistakes. Full computational reproducibility is not possible due to absence of raw data and analysis code.
