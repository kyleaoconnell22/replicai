"""Master auditor agent — orchestrates the full reproducibility audit for one paper.

Sequences the five sub-agents:
  extraction → accessibility → environment → execution → comparison
with modality-aware branching (wet-lab papers stop after D3).

Usage:
    python agents/auditor_agent.py --paper-dir papers/paper_01
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scoring_engine import (
    create_score_record, finalize_scores, save_scores,
)
from agents.extraction_agent import run_extraction
from agents.accessibility_agent import run_accessibility
from agents.environment_agent import run_environment
from agents.execution_agent import run_execution
from agents.comparison_agent import run_comparison


def load_metadata(paper_dir: Path) -> dict:
    with open(paper_dir / "metadata.json") as f:
        return json.load(f)


def audit_paper(paper_dir: Path) -> dict:
    """Run the full reproducibility audit for one paper."""
    start_time = time.time()

    metadata = load_metadata(paper_dir)
    pmid = metadata.get("pmid", "unknown")
    is_computational = metadata.get("is_computational", True)

    print(f"\n{'='*70}")
    print(f"AUDITING: PMID {pmid}")
    print(f"  Title: {metadata.get('title', 'N/A')[:75]}")
    print(f"  Modality: {metadata.get('modality_label', 'N/A')} ({metadata.get('modality', '')})")
    print(f"  Funding: {metadata.get('funding_type', 'N/A')}")
    print(f"  Computational: {is_computational}")
    print(f"  PMC: {metadata.get('pmc_id', 'N/A')}")
    print(f"{'='*70}")

    # Create score record
    record = create_score_record(
        pmid=pmid,
        doi=metadata.get("doi", ""),
        modality=metadata.get("modality", ""),
        funding_type=metadata.get("funding_type", ""),
        is_computational=is_computational,
    )

    # ── Agent 1: Extraction ────────────────────────────────────────────
    print(f"\n  [1/5] EXTRACTION AGENT")
    try:
        extraction = run_extraction(paper_dir, metadata)
    except Exception as e:
        print(f"    ERROR in extraction: {e}")
        extraction = {
            "data_references": [], "code_references": [], "key_results": [],
            "methods_summary": {}, "environment_specs": {},
            "text_source": "error", "raw_text_available": False,
        }

    n_data = len(extraction.get("data_references", []))
    n_code = len(extraction.get("code_references", []))
    n_results = len(extraction.get("key_results", []))
    print(f"    Found: {n_data} data refs, {n_code} code refs, {n_results} key results")

    # ── Agent 2: Accessibility (D1, D2, D3) ────────────────────────────
    print(f"\n  [2/5] ACCESSIBILITY AGENT")
    try:
        record = run_accessibility(paper_dir, extraction, record)
    except Exception as e:
        print(f"    ERROR in accessibility: {e}")
        from src.scoring_engine import set_dimension_score
        for dim in ["D1_data_findable", "D2_data_accessible", "D3_code_methods_available"]:
            record = set_dimension_score(record, dim, 0, f"Agent error: {e}", confidence=0.0)

    _print_scores(record, ["D1_data_findable", "D2_data_accessible", "D3_code_methods_available"])

    # ── Modality branching ─────────────────────────────────────────────
    if not is_computational:
        print(f"\n  [SKIP] Wet-lab paper — D4/D5 not applicable")
    else:
        # ── Agent 3: Environment (D4) ──────────────────────────────────
        print(f"\n  [3/5] ENVIRONMENT AGENT")
        try:
            record = run_environment(paper_dir, extraction, record)
        except Exception as e:
            print(f"    ERROR in environment: {e}")
            from src.scoring_engine import set_dimension_score
            record = set_dimension_score(
                record, "D4_environment_reconstructable", 0,
                f"Agent error: {e}", confidence=0.0,
            )
        _print_scores(record, ["D4_environment_reconstructable"])

        # ── Agent 4: Execution ─────────────────────────────────────────
        print(f"\n  [4/5] EXECUTION AGENT")
        try:
            execution_log = run_execution(paper_dir, extraction)
            exit_code = execution_log.get("exit_code")
            duration = execution_log.get("duration_seconds", 0)
            print(f"    Exit code: {exit_code}, Duration: {duration}s")
        except Exception as e:
            print(f"    ERROR in execution: {e}")
            execution_log = {"exit_code": -1, "output_files": [], "error_category": "agent_error"}

        # ── Agent 5: Comparison (D5) ───────────────────────────────────
        print(f"\n  [5/5] COMPARISON AGENT")
        try:
            record = run_comparison(paper_dir, extraction, execution_log, record)
        except Exception as e:
            print(f"    ERROR in comparison: {e}")
            from src.scoring_engine import set_dimension_score
            record = set_dimension_score(
                record, "D5_results_match", 0,
                f"Agent error: {e}", confidence=0.0,
            )
        _print_scores(record, ["D5_results_match"])

    # ── Finalize ───────────────────────────────────────────────────────
    elapsed = (time.time() - start_time) / 60.0
    record = finalize_scores(record, duration_minutes=round(elapsed, 1))
    save_scores(record, paper_dir)

    # Write audit log (human-readable)
    _write_audit_log(paper_dir, metadata, record, extraction)

    print(f"\n  {'='*50}")
    print(f"  FINAL SCORE: {record['total_score']}/{record['max_possible_score']} "
          f"({record['reproducibility_percentage']}%)")
    print(f"  Duration: {elapsed:.1f} minutes")
    print(f"  {'='*50}")

    return record


def _print_scores(record: dict, dimensions: list):
    """Print current scores for given dimensions."""
    for dim in dimensions:
        d = record["dimensions"].get(dim, {})
        if d.get("applicable"):
            score = d.get("score", "?")
            just = d.get("justification", "")[:80]
            print(f"    {dim}: {score}/2 — {just}")


def _write_audit_log(paper_dir: Path, metadata: dict, record: dict, extraction: dict):
    """Write a human-readable audit log."""
    lines = [
        f"# Audit Log: PMID {metadata.get('pmid', 'unknown')}",
        f"",
        f"**Title:** {metadata.get('title', 'N/A')}",
        f"**DOI:** {metadata.get('doi', 'N/A')}",
        f"**Journal:** {metadata.get('journal', 'N/A')}",
        f"**Modality:** {metadata.get('modality_label', 'N/A')}",
        f"**Funding:** {metadata.get('funding_type', 'N/A')}",
        f"",
        f"## Scores",
        f"",
        f"| Dimension | Score | Justification |",
        f"|-----------|-------|---------------|",
    ]

    for dim_key, dim_data in record["dimensions"].items():
        name = dim_key.replace("_", " ").title()
        if dim_data["applicable"]:
            score = f"{dim_data['score']}/2"
            just = dim_data["justification"][:100]
        else:
            score = "N/A"
            just = "Not applicable for this paper type"
        lines.append(f"| {name} | {score} | {just} |")

    lines.extend([
        f"",
        f"**Total: {record['total_score']}/{record['max_possible_score']} "
        f"({record['reproducibility_percentage']}%)**",
        f"",
        f"**Audit duration:** {record.get('audit_duration_minutes', '?')} minutes",
        f"**Timestamp:** {record.get('audit_timestamp', '?')}",
        f"",
        f"## Extraction Summary",
        f"- Text source: {extraction.get('text_source', 'N/A')}",
        f"- Data references: {len(extraction.get('data_references', []))}",
        f"- Code references: {len(extraction.get('code_references', []))}",
        f"- Key results: {len(extraction.get('key_results', []))}",
    ])

    das = extraction.get("data_availability_statement")
    if das:
        lines.append(f"- Data availability statement: {das[:200]}")

    cas = extraction.get("code_availability_statement")
    if cas:
        lines.append(f"- Code availability statement: {cas[:200]}")

    with open(paper_dir / "audit_log.md", "w") as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Audit a single paper for reproducibility")
    parser.add_argument("--paper-dir", required=True, help="Path to paper directory")
    args = parser.parse_args()

    paper_dir = Path(args.paper_dir)
    if not (paper_dir / "metadata.json").exists():
        print(f"ERROR: {paper_dir}/metadata.json not found")
        sys.exit(1)

    record = audit_paper(paper_dir)
    print(f"\nScores saved to {paper_dir}/scores.json")


if __name__ == "__main__":
    main()
