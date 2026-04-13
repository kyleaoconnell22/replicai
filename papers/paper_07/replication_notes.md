# Paper 07 Replication Notes — MEPS Preventive Services

## Data Downloaded
- HC-209 (2018): h209.dta — 30,461 records, 1,501 variables
- HC-224 (2020): h224.dta — 27,805 records, 1,451 variables
- Source: https://meps.ahrq.gov/mepsweb/data_files/pufs/

## Replication Status

### Variables Found in Full Year Consolidated File
- Patient sex: `SEX` (1=male, 2=female)
- Patient race/ethnicity: `RACETHX`
- Age: `AGE18X` / `AGE20X`
- Has usual provider: `HAVEUS42` (1=Yes)
- Survey weights: `PERWT18F`, `VARSTR`, `VARPSU`
- Flu shot: `ADFLST42` (1=Yes, 2=No)
- Pneumonia vaccine: `ADPNEU42`
- Shingles vaccine: `ADSHNG42`
- Breast screening: `ADBRST42`
- Pap test: `ADPAP42`
- Colorectal: `ADCOLN42` or `ADSGMD42`
- Blood pressure: `ADBPCK42`
- Cholesterol: `ADCHLC42`

### Variables NOT Found — BLOCKER
- **Clinician sex**: NOT in the Full Year Consolidated file
  - `ADSEX42` = respondent's own sex from SAQ (NOT clinician)
  - `PHYSCL42` = only 103 valid records (too few)
  - The clinician sex/race variables are likely in a separate MEPS Appendix file
  - Paper does NOT specify which MEPS appendix file was used
- **Clinician race/ethnicity**: NOT in the Full Year Consolidated file

### Partial Results (2018 only, unweighted)
- Adults >=18 with usual provider: 16,050
- With valid flu shot data: ~13,640
- Paper reports N=20,423 across both years

### Barriers to Reproduction
1. Code is "available upon reasonable request" — not publicly shared
2. SAS 9.4 + SUDAAN 11.0.4 — both proprietary
3. **Clinician demographics variable source not specified** — which MEPS file?
4. Paper doesn't document which specific MEPS data files were merged

### Key Finding for Manuscript
This is a textbook case of partial reproducibility:
- Public survey data (MEPS) = good
- No shared code = bad
- Proprietary software (SAS/SUDAAN) = barrier
- Missing documentation of which data files contain key variables = barrier
- Respondent-reported clinician demographics are in an appendix file
  not mentioned in the paper's methods
