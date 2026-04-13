# RepliCAI Design — 2026-04-10

## Overview
Refactor the NIH Reproducibility Study pipeline into **RepliCAI**, a pip-installable
Python package with a Claude Code skill as the primary user interface.

## Primary user
Researchers self-auditing their own paper before submission.

## Interface
- **Primary**: `/repro-audit <doi-or-pmid>` Claude Code skill
- **Secondary**: `replicai audit --doi <doi>` CLI

## Architecture

### Package layout
```
replicai/
├── replicai/
│   ├── __init__.py
│   ├── cli.py                  ← entry point: `replicai` command
│   ├── agents/
│   │   ├── orchestrator.py     ← was auditor_agent.py
│   │   ├── extraction.py
│   │   ├── accessibility.py
│   │   ├── environment.py
│   │   ├── execution.py
│   │   └── comparison.py
│   ├── core/
│   │   ├── paper_parser.py
│   │   ├── data_accessor.py
│   │   ├── llm_interface.py
│   │   ├── scoring_engine.py
│   │   └── modality_classifier.py
│   └── config/                 ← bundled YAML rubric/classifiers
├── .claude/
│   └── skills/
│       └── repro-audit.md      ← Claude Code skill
├── CLAUDE.md                   ← updated for RepliCAI
├── pyproject.toml              ← name="replicai", CLI entry point added
└── README.md
```

### What changes
- `src/` → `replicai/core/` (no logic changes)
- `agents/` → `replicai/agents/` (no logic changes)
- `agents/auditor_agent.py` → `replicai/agents/orchestrator.py`
- All `from src.xxx` → `from replicai.core.xxx`
- All `from agents.xxx` → `from replicai.agents.xxx`
- Remove all `sys.path.insert(0, ...)` hacks
- Config YAMLs bundled into package via `package_data`

### What stays
- All agent logic, prompts, scoring rubric — unchanged
- `papers/`, `results/`, `scripts/` — NIH study artifact, kept alongside

## CLI
```bash
replicai audit --doi 10.1038/s41586-024-xxxxx
replicai audit --pmid 41578418
replicai audit --pdf ./paper.pdf
replicai report --dir ./replicai_results/
```

## Claude Code skill
`/repro-audit <doi-or-pmid>` → calls `replicai audit` → streams phase output →
renders D1-D5 scorecard inline. Individual phase: `/repro-audit --phase extraction <doi>`.

## Testing
Validate on papers 05, 06, 07, 10 (known reproducible from NIH study).
