#!/usr/bin/env python3
"""
Multi-agent reproducibility scoring: Claude Code × Codex × Gemini CLI.

Each agent independently scores all 10 papers on D1-D5, 3 runs each.
Total: 3 agents × 3 runs × 10 papers = 90 scoring passes.

Outputs:
  results/scoring/raw_scores.json       — all 90 individual scores
  results/scoring/aggregate_scores.csv  — mean ± stdev per paper×dimension
  results/scoring/agreement.json        — Fleiss' kappa + per-agent consistency

Usage:
  # Score all papers with all agents (3 runs each)
  python scripts/multi_agent_scoring.py

  # Score specific paper(s)
  python scripts/multi_agent_scoring.py --papers 01 05 10

  # Single agent, single run (for testing)
  python scripts/multi_agent_scoring.py --agents claude --runs 1 --papers 05

  # Resume from partial run (skips existing scores)
  python scripts/multi_agent_scoring.py --resume
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

BASE_DIR = Path(__file__).parent.parent
PAPERS_DIR = BASE_DIR / "papers"
CONFIG_DIR = BASE_DIR / "config"
SCORING_DIR = BASE_DIR / "results" / "scoring"

# ── Agent CLI commands ────────────────────────────────────────────────

AGENTS = {
    "claude": {
        "label": "Claude Code (Sonnet)",
    },
    "codex": {
        "label": "Codex CLI",
    },
    "gemini": {
        "label": "Gemini CLI",
    },
}

DIMENSIONS = ["D1_data_findable", "D2_data_accessible", "D3_code_methods_available",
              "D4_environment_reconstructable", "D5_results_match"]

PAPER_IDS = [f"{i:02d}" for i in range(1, 11)]


def load_rubric() -> str:
    """Load scoring rubric as text for the prompt."""
    with open(CONFIG_DIR / "scoring_rubric.yaml") as f:
        return f.read()


def load_paper_context(paper_id: str) -> str:
    """Load paper metadata and extraction for scoring context."""
    paper_dir = PAPERS_DIR / f"paper_{paper_id}"
    parts = []

    # Extraction (key results, data refs, code refs)
    extraction = paper_dir / "extraction.json"
    if extraction.exists():
        with open(extraction) as f:
            data = json.load(f)
        parts.append(f"## Extracted Metadata\n```json\n{json.dumps(data, indent=2)[:3000]}\n```")

    # Metadata
    meta = paper_dir / "metadata.json"
    if meta.exists():
        with open(meta) as f:
            data = json.load(f)
        parts.append(f"## Paper Metadata\n```json\n{json.dumps(data, indent=2)[:1500]}\n```")

    # Accessibility log
    access = paper_dir / "accessibility_log.json"
    if access.exists():
        with open(access) as f:
            data = json.load(f)
        parts.append(f"## Accessibility Check Results\n```json\n{json.dumps(data, indent=2)[:2000]}\n```")

    # Environment log
    env = paper_dir / "environment_log.json"
    if env.exists():
        with open(env) as f:
            data = json.load(f)
        parts.append(f"## Environment Reconstruction Log\n```json\n{json.dumps(data, indent=2)[:1500]}\n```")

    # Audit log
    audit = paper_dir / "audit_log.md"
    if audit.exists():
        content = audit.read_text()[:2000]
        parts.append(f"## Audit Log\n{content}")

    return "\n\n".join(parts)


def build_scoring_prompt(paper_id: str, rubric_text: str, paper_context: str) -> str:
    """Build the scoring prompt for an agent."""
    return f"""You are an independent reviewer scoring the reproducibility of an NIH-funded research paper.

## Task
Score Paper {paper_id} on the D1-D5 reproducibility rubric below. For each dimension, assign a score of 0, 1, or 2.

## Scoring Rubric
{rubric_text}

## Paper Information
{paper_context}

## Instructions
1. Read the paper metadata, data references, code references, and accessibility results above.
2. For each applicable dimension (D1-D5), assign a score of 0, 1, or 2 based on the rubric criteria.
3. If D4 or D5 is not applicable (wet-lab paper), output null for those dimensions.
4. Provide a brief justification (1-2 sentences) for each score.

## Required Output Format
You MUST output ONLY a JSON object with this exact structure (no other text before or after):

```json
{{
  "paper_id": "{paper_id}",
  "scores": {{
    "D1_data_findable": {{"score": <0|1|2>, "justification": "..."}},
    "D2_data_accessible": {{"score": <0|1|2>, "justification": "..."}},
    "D3_code_methods_available": {{"score": <0|1|2>, "justification": "..."}},
    "D4_environment_reconstructable": {{"score": <0|1|2|null>, "justification": "..."}},
    "D5_results_match": {{"score": <0|1|2|null>, "justification": "..."}}
  }}
}}
```

Output ONLY the JSON. No markdown fences, no explanation before or after."""


def parse_claude_output(raw: str) -> str:
    """Extract text from Claude Code JSON output."""
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data.get("result", raw)
        if isinstance(data, list):
            parts = []
            for block in data:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block.get("text", ""))
            return "\n".join(parts) if parts else raw
    except (json.JSONDecodeError, TypeError):
        pass
    return raw


def extract_scores_json(raw_text: str) -> dict | None:
    """Extract the JSON scores object from agent output."""
    # Try direct parse
    try:
        data = json.loads(raw_text.strip())
        if "scores" in data:
            return data
    except (json.JSONDecodeError, TypeError):
        pass

    # Try extracting JSON from markdown fences or mixed text
    patterns = [
        r'```json\s*(\{.*?\})\s*```',
        r'```\s*(\{.*?\})\s*```',
        r'(\{[^{}]*"scores"[^{}]*\{.*?\}\s*\})',
    ]
    for pattern in patterns:
        match = re.search(pattern, raw_text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                if "scores" in data:
                    return data
            except (json.JSONDecodeError, TypeError):
                continue

    # Last resort: find anything that looks like scores
    match = re.search(r'\{.*"D1_data_findable".*\}', raw_text, re.DOTALL)
    if match:
        # Walk backwards to find the outer brace
        text = match.group(0)
        # Balance braces
        depth = 0
        end = 0
        for i, c in enumerate(text):
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end > 0:
            try:
                return json.loads(text[:end])
            except json.JSONDecodeError:
                pass

    return None


def run_agent(agent_name: str, prompt: str, timeout: int = 300) -> tuple[str, float]:
    """Run a scoring agent via its CLI. Prompt is written to a temp file
    and passed via $(cat file) to avoid shell escaping issues."""

    # Write prompt to temp file
    prompt_file = os.path.join(SCORING_DIR, f"_prompt_{agent_name}.txt")
    with open(prompt_file, "w") as f:
        f.write(prompt)

    pf = f'"{prompt_file}"'

    if agent_name == "claude":
        shell_cmd = (f'claude -p "$(cat {pf})" --output-format json '
                     f'--max-turns 1 --allowedTools "" --model sonnet')
        cwd = "/tmp"
    elif agent_name == "codex":
        shell_cmd = f'codex-deloitte exec --skip-git-repo-check "$(cat {pf})"'
        cwd = str(BASE_DIR)
    elif agent_name == "gemini":
        shell_cmd = f'gemini -p "$(cat {pf})" --yolo'
        cwd = str(BASE_DIR)
    else:
        raise ValueError(f"Unknown agent: {agent_name}")

    start = time.monotonic()
    try:
        result = subprocess.run(
            shell_cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
        )
        raw = result.stdout
        if result.returncode != 0 and not raw:
            raw = result.stderr
    except subprocess.TimeoutExpired:
        raw = f"ERROR: Timed out after {timeout}s"

    latency = time.monotonic() - start

    # Parse Claude JSON output wrapper
    if agent_name == "claude":
        raw = parse_claude_output(raw)

    return raw, latency


def fleiss_kappa(ratings_matrix: np.ndarray) -> float:
    """Compute Fleiss' kappa for inter-rater agreement.

    Args:
        ratings_matrix: (n_subjects × n_categories) matrix where each cell
                        is the count of raters who assigned that category.
    Returns:
        kappa value (-1 to 1).
    """
    n, k = ratings_matrix.shape
    N = ratings_matrix.sum(axis=1)[0]  # number of raters per subject

    if N <= 1:
        return 1.0

    # Proportion of all ratings in each category
    p = ratings_matrix.sum(axis=0) / (n * N)

    # Per-subject agreement
    P_i = (ratings_matrix ** 2).sum(axis=1) - N
    P_i = P_i / (N * (N - 1))

    P_bar = P_i.mean()
    P_e = (p ** 2).sum()

    if P_e == 1.0:
        return 1.0

    return float((P_bar - P_e) / (1 - P_e))


def main():
    parser = argparse.ArgumentParser(description="Multi-agent reproducibility scoring")
    parser.add_argument("--papers", nargs="+", default=PAPER_IDS,
                        help="Paper IDs to score (default: all 10)")
    parser.add_argument("--agents", nargs="+", default=list(AGENTS.keys()),
                        choices=list(AGENTS.keys()),
                        help="Agents to use (default: all 3)")
    parser.add_argument("--runs", type=int, default=3,
                        help="Runs per agent per paper (default: 3)")
    parser.add_argument("--resume", action="store_true",
                        help="Skip existing scores")
    parser.add_argument("--timeout", type=int, default=300,
                        help="Timeout per agent call in seconds")
    args = parser.parse_args()

    SCORING_DIR.mkdir(parents=True, exist_ok=True)

    # Load existing scores if resuming
    scores_path = SCORING_DIR / "raw_scores.json"
    if args.resume and scores_path.exists():
        with open(scores_path) as f:
            all_scores = json.load(f)
    else:
        all_scores = []

    existing_keys = {
        (s["paper_id"], s["agent"], s["run"])
        for s in all_scores
    }

    rubric_text = load_rubric()

    total = len(args.papers) * len(args.agents) * args.runs
    done = 0

    print(f"Multi-agent scoring: {len(args.papers)} papers × {len(args.agents)} agents × {args.runs} runs = {total} passes")
    print(f"Agents: {', '.join(args.agents)}")
    print()

    for paper_id in args.papers:
        paper_context = load_paper_context(paper_id)
        prompt = build_scoring_prompt(paper_id, rubric_text, paper_context)

        for agent_name in args.agents:
            for run_num in range(1, args.runs + 1):
                done += 1
                key = (paper_id, agent_name, run_num)

                if key in existing_keys:
                    print(f"  [{done}/{total}] Paper {paper_id} / {agent_name} / run {run_num} — SKIP (exists)")
                    continue

                print(f"  [{done}/{total}] Paper {paper_id} / {agent_name} / run {run_num}...", end=" ", flush=True)

                raw_output, latency = run_agent(agent_name, prompt, timeout=args.timeout)
                scores_data = extract_scores_json(raw_output)

                record = {
                    "paper_id": paper_id,
                    "agent": agent_name,
                    "run": run_num,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "latency_seconds": round(latency, 1),
                    "raw_output_length": len(raw_output),
                    "parse_success": scores_data is not None,
                    "scores": {},
                }

                if scores_data and "scores" in scores_data:
                    for dim in DIMENSIONS:
                        dim_data = scores_data["scores"].get(dim, {})
                        score_val = dim_data.get("score") if isinstance(dim_data, dict) else None
                        justification = dim_data.get("justification", "") if isinstance(dim_data, dict) else ""
                        record["scores"][dim] = {
                            "score": score_val,
                            "justification": justification,
                        }
                    print(f"OK ({latency:.0f}s) — "
                          + " ".join(f"{DIMENSIONS[i].split('_')[0].upper()}={record['scores'][d]['score']}"
                                     for i, d in enumerate(DIMENSIONS)
                                     if record['scores'][d]['score'] is not None))
                else:
                    print(f"PARSE FAILED ({latency:.0f}s)")
                    # Store raw output for debugging
                    record["raw_output_snippet"] = raw_output[:500]

                all_scores.append(record)

                # Save after each run (crash-safe)
                with open(scores_path, "w") as f:
                    json.dump(all_scores, f, indent=2)

    # ── Aggregate ─────────────────────────────────────────────────────

    print("\nAggregating scores...")

    # Build DataFrame-like structure
    rows = []
    for s in all_scores:
        if not s["parse_success"]:
            continue
        for dim in DIMENSIONS:
            score_val = s["scores"].get(dim, {}).get("score")
            if score_val is not None:
                rows.append({
                    "paper_id": s["paper_id"],
                    "agent": s["agent"],
                    "run": s["run"],
                    "dimension": dim,
                    "score": score_val,
                })

    if not rows:
        print("No valid scores to aggregate.")
        return

    # Aggregate: mean and stdev per paper × dimension
    agg = {}
    for r in rows:
        key = (r["paper_id"], r["dimension"])
        agg.setdefault(key, {"all": [], "by_agent": {}})
        agg[key]["all"].append(r["score"])
        agg[key]["by_agent"].setdefault(r["agent"], []).append(r["score"])

    agg_rows = []
    for (paper_id, dim), data in sorted(agg.items()):
        scores = data["all"]
        agent_means = {a: np.mean(v) for a, v in data["by_agent"].items()}
        agent_stds = {a: np.std(v) for a, v in data["by_agent"].items()}
        agg_rows.append({
            "paper_id": paper_id,
            "dimension": dim,
            "mean": round(np.mean(scores), 2),
            "stdev": round(np.std(scores), 2),
            "n_scores": len(scores),
            **{f"{a}_mean": round(agent_means.get(a, 0), 2) for a in AGENTS},
            **{f"{a}_std": round(agent_stds.get(a, 0), 2) for a in AGENTS},
        })

    # Write CSV
    import csv
    csv_path = SCORING_DIR / "aggregate_scores.csv"
    if agg_rows:
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=agg_rows[0].keys())
            writer.writeheader()
            writer.writerows(agg_rows)
        print(f"  Aggregate scores: {csv_path}")

    # ── Inter-agent agreement (Fleiss' kappa per dimension) ───────────

    agreement = {}
    for dim in DIMENSIONS:
        # Build ratings matrix: each paper is a subject, categories are 0/1/2
        papers_with_scores = set()
        for r in rows:
            if r["dimension"] == dim:
                papers_with_scores.add(r["paper_id"])

        if not papers_with_scores:
            continue

        matrix = []
        for pid in sorted(papers_with_scores):
            counts = [0, 0, 0]  # scores 0, 1, 2
            for r in rows:
                if r["paper_id"] == pid and r["dimension"] == dim:
                    counts[r["score"]] += 1
            matrix.append(counts)

        matrix = np.array(matrix)
        if matrix.shape[0] > 1 and matrix.sum(axis=1).min() > 1:
            kappa = fleiss_kappa(matrix)
        else:
            kappa = None

        agreement[dim] = {
            "fleiss_kappa": round(kappa, 3) if kappa is not None else None,
            "n_papers": len(papers_with_scores),
            "n_raters": int(matrix.sum(axis=1).max()) if len(matrix) > 0 else 0,
        }

    agreement_path = SCORING_DIR / "agreement.json"
    with open(agreement_path, "w") as f:
        json.dump(agreement, f, indent=2)
    print(f"  Agreement metrics: {agreement_path}")

    # ── Summary ───────────────────────────────────────────────────────

    print("\n=== Summary ===")
    print(f"Total scoring passes: {len(all_scores)}")
    print(f"Successful parses: {sum(1 for s in all_scores if s['parse_success'])}")
    print(f"Parse failures: {sum(1 for s in all_scores if not s['parse_success'])}")
    print()
    for dim in DIMENSIONS:
        a = agreement.get(dim, {})
        kappa = a.get("fleiss_kappa")
        kappa_str = f"{kappa:.3f}" if kappa is not None else "N/A"
        print(f"  {dim}: Fleiss' κ = {kappa_str}")


if __name__ == "__main__":
    main()
