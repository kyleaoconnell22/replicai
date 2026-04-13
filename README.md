# RepliCAI

**AI-powered reproducibility auditor for biomedical research.**

RepliCAI automatically audits any NIH-funded (or any biomedical) paper across five dimensions of reproducibility using a multi-agent Claude pipeline. Give it a DOI or PMID, get back a scored report.

## Quickstart

```bash
pip install replicai
export ANTHROPIC_API_KEY=sk-ant-...

replicai audit --doi 10.1038/s41586-024-xxxxx
replicai audit --pmid 41578418
```

### As a Claude Code skill

Copy `.claude/` into your home directory once:

```bash
cp -r .claude/ ~/.claude/
```

Then in any Claude Code session:

```
/repro-audit 10.1038/s41586-024-xxxxx
/repro-audit 41578418
/repro-audit --phase extraction 10.1038/s41586-024-xxxxx
```

## Scoring rubric (D1–D5)

| Dimension | Question | Max |
|-----------|----------|-----|
| D1 Data Findable | Can datasets be located from the paper? | 2 |
| D2 Data Accessible | Can data actually be downloaded? | 2 |
| D3 Code Available | Is analysis code complete and runnable? | 2 |
| D4 Environment | Can the compute environment be reconstructed? | 2 |
| D5 Results Match | Do reproduced results match published claims? | 2 |

Wet-lab papers are scored D1–D3 only (max 6).

## Architecture

Five sequential Claude-powered agents:

```
extraction → accessibility → environment → execution → comparison
```

Each agent is a focused Claude API call with structured JSON output. The orchestrator chains them with modality-aware branching (wet-lab papers skip D4/D5).

## Development

```bash
git clone https://github.com/kyoconnell/replicai
cd replicai
pip install -e ".[dev]"
pytest
```

## Citation

If you use RepliCAI in your research:

```bibtex
@software{replicai2026,
  author = {O'Connell, Kyle},
  title = {RepliCAI: AI-powered reproducibility auditor for biomedical research},
  year = {2026},
  url = {https://github.com/kyoconnell/replicai}
}
```

## NIH Reproducibility Study

This tool was developed as part of a systematic reproducibility audit of 10 NIH-funded papers (5 intramural, 5 extramural) across 5 biomedical modalities. See `papers/` and `results/` for the full dataset.

## License

MIT
