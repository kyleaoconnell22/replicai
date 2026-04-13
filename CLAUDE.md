# RepliCAI

AI-powered reproducibility auditor for biomedical research.
Also contains the NIH Reproducibility Study dataset (10 papers, 2026).

## Package layout
- `replicai/` — pip package (install with `pip install -e .`)
  - `replicai/agents/` — 5 Claude-powered audit agents
  - `replicai/core/` — paper parser, data accessor, scoring engine, LLM interface
  - `replicai/config/` — YAML rubric and classifiers (bundled into package)
  - `replicai/cli.py` — `replicai` CLI entry point
- `papers/paper_XX/` — per-paper audit outputs (NIH study)
- `results/` — aggregate scores and figures (NIH study)
- `scripts/` — study-specific scripts (paper selection, aggregation, figures)

## Key commands
```bash
# Install
pip install -e .

# Audit any paper
replicai audit --doi 10.1038/s41586-024-xxxxx
replicai audit --pmid 41578418

# View results
replicai report --dir papers/paper_05

# NIH study scripts
python scripts/score_aggregator.py
python scripts/generate_figures.py
```

## Claude Code skill
`/repro-audit <doi-or-pmid>` — defined in `.claude/skills/repro-audit.md`

## Scoring rubric (D1–D5, 0-2 each)
- D1: Data Findable — links and accession numbers resolve
- D2: Data Accessible — data can be downloaded
- D3: Code Available — analysis code is complete and runnable
- D4: Environment Reconstructable — compute env can be rebuilt
- D5: Results Match — reproduced results match published claims
- Wet-lab papers: D1-D3 only (max 6)

## Agent pipeline
`extraction → accessibility → environment → execution → comparison`
Orchestrated by `replicai/agents/orchestrator.py`. Each agent outputs structured JSON;
the orchestrator chains them with modality-aware branching.

## Config over code
All scoring criteria, modality keywords, and repository patterns live in
`replicai/config/*.yaml` — change behavior there, not in agent code.
