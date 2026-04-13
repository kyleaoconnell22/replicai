# Paper 05 Reproduction Report — Cushing Disease Body Composition

## Paper
Omotosho et al. (2026) "Body Composition and Fat Deposition in Children with Cushing Disease" PMID 41349930

## Reproduction Attempt

### Barrier 1: URL Typo in Published Paper
The published data availability statement contains a **typo**: `figsharecom` instead of `figshare.com`.
- Agent identified and corrected the URL
- Corrected URL is live: https://figshare.com/s/799b08517465b6a7df98

### Barrier 2: Figshare Private Link Not Programmatically Downloadable
Despite the corrected URL being live (verified by background agent — contains `Supplemental Data DXA.xlsx`, 44.82 KB, 69 subjects, 42 variables), the Figshare private link returns HTTP 202 (Accepted) without delivering the file content.

- `curl` fails (gets empty response)
- `httpx` Python fails (gets 202 with empty body)
- Figshare private links require a browser session to trigger the actual download

**This is itself a reproducibility finding:** data described as "available in public repository" uses a sharing mechanism that doesn't support automated/programmatic access.

### What COULD Be Reproduced (with browser download)
The background agent verified the dataset contains:
- 69 subjects (23 CD + 46 matched controls)
- 42 columns: Protocol, Code, Sex, Race, Ethnicity, Diagnosis, Age, Height_SDS, Weight_SDS, BMI_SDS, TotalBody%Fat, TotalBody%Lean, regional body composition, fat distribution ratios, FMI, VAT, cardiometabolic labs

From this data + methods description, an agent could reproduce:
- **Table 1**: Demographic comparisons (t-tests or Wilcoxon rank-sum)
- **Table 2**: Body composition CD vs controls by sex (the primary finding: 47.8% vs 40.0% fat in females)
- **Table 3**: Cardiometabolic risk factor correlations
- **All figures**: Scatter plots and box plots of body composition measures

### Estimated Reproducibility: 75-85% (contingent on browser download)

### Barriers Classification
| Barrier | Impact | Workaround |
|---------|--------|------------|
| URL typo in paper | MEDIUM | Agent corrected automatically |
| Figshare not programmatically downloadable | MEDIUM | Requires human browser download |
| No analysis code | LOW | Simple statistics, reconstructible from methods |
| Software not specified | LOW | Standard t-tests/correlations in any language |
