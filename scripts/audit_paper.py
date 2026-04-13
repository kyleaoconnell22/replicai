#!/usr/bin/env python3
"""Audit a single paper for reproducibility. Thin wrapper around auditor_agent.

Usage:
    python scripts/audit_paper.py --paper-id 01
    python scripts/audit_paper.py --paper-dir papers/paper_01
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.auditor_agent import audit_paper


def main():
    parser = argparse.ArgumentParser(description="Audit a paper for reproducibility")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--paper-id", type=str, help="Paper ID (e.g., 01)")
    group.add_argument("--paper-dir", type=str, help="Path to paper directory")
    args = parser.parse_args()

    if args.paper_id:
        paper_dir = Path(__file__).parent.parent / "papers" / f"paper_{args.paper_id}"
    else:
        paper_dir = Path(args.paper_dir)

    if not paper_dir.exists():
        print(f"ERROR: Paper directory not found: {paper_dir}")
        sys.exit(1)

    if not (paper_dir / "metadata.json").exists():
        print(f"ERROR: No metadata.json in {paper_dir}")
        sys.exit(1)

    record = audit_paper(paper_dir)
    print(f"\nAudit complete. Scores saved to {paper_dir}/scores.json")
    return record


if __name__ == "__main__":
    main()
