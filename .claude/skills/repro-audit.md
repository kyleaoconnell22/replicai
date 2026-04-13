---
name: repro-audit
description: Audit any biomedical paper for reproducibility using RepliCAI. Scores D1-D5 (data findable, data accessible, code available, environment reconstructable, results match). Usage: /repro-audit <doi-or-pmid> [--phase <phase>]
---

# RepliCAI Reproducibility Audit

You are running a RepliCAI audit using the `replicai` CLI. Follow these steps exactly.

## Parse the input

Extract the identifier from the user's input:
- DOI format: `10.XXXX/...` → use `--doi`
- PMID format: all digits → use `--pmid`
- Phase flag: `--phase extraction|accessibility|environment|execution|comparison`

## Check installation

```bash
replicai --version 2>/dev/null || echo "NOT INSTALLED"
```

If not installed, run:
```bash
pip install -e /path/to/replicai 2>/dev/null || pip install replicai
```

## Run the audit

For a full audit:
```bash
replicai audit --doi <DOI>
```
or
```bash
replicai audit --pmid <PMID>
```

For a single phase:
```bash
replicai audit --doi <DOI> --phase <PHASE>
```

Stream output to the user as it runs. The pipeline has 5 phases:
1. **Extraction** — parses paper for data/code references and key results
2. **Accessibility** — checks that links resolve and data downloads
3. **Environment** — reconstructs the compute environment
4. **Execution** — attempts to run the code
5. **Comparison** — checks reproduced results against published claims

## Display the scorecard

After the audit completes, display the results as a formatted table:

| Dimension | Score | Notes |
|-----------|-------|-------|
| D1 Data Findable | X/2 | ... |
| D2 Data Accessible | X/2 | ... |
| D3 Code Available | X/2 | ... |
| D4 Environment | X/2 | ... |
| D5 Results Match | X/2 | ... |
| **Total** | **X/10** | |

Then provide 2-3 bullet points of **actionable recommendations** for improving reproducibility based on the scores.

## Interpreting scores

- **8-10**: Highly reproducible — ready for publication
- **6-7**: Mostly reproducible — minor gaps to address
- **4-5**: Partially reproducible — significant barriers exist
- **0-3**: Not reproducible — major remediation needed

Wet-lab papers are scored D1-D3 only (max 6/6).
