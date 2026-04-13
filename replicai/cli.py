"""RepliCAI CLI — `replicai audit` entry point."""

import argparse
import json
import sys
from pathlib import Path


def cmd_audit(args):
    """Run a full reproducibility audit on a paper."""
    from replicai.agents.orchestrator import audit_paper

    paper_dir = Path(args.dir) if args.dir else None

    if paper_dir is None:
        # Bootstrap a paper dir from DOI/PMID
        import tempfile, os
        paper_dir = Path(tempfile.mkdtemp(prefix="replicai_"))
        print(f"Working directory: {paper_dir}")

        # Write minimal metadata.json so the pipeline can start
        from replicai.core.paper_parser import fetch_paper_metadata
        identifier = args.doi or args.pmid
        id_type = "doi" if args.doi else "pmid"

        print(f"Fetching metadata for {id_type.upper()}: {identifier} ...")
        try:
            metadata = fetch_paper_metadata(identifier, id_type)
        except Exception as e:
            print(f"ERROR fetching metadata: {e}")
            print("Try providing --dir with a pre-populated paper directory.")
            sys.exit(1)

        with open(paper_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
        print(f"Metadata saved: {metadata.get('title', 'N/A')[:80]}")

    if not paper_dir.exists():
        print(f"ERROR: Directory not found: {paper_dir}")
        sys.exit(1)
    if not (paper_dir / "metadata.json").exists():
        print(f"ERROR: No metadata.json in {paper_dir}")
        sys.exit(1)

    record = audit_paper(paper_dir)

    print(f"\nResults saved to: {paper_dir}/scores.json")
    if args.json:
        print(json.dumps(record, indent=2))

    return record


def cmd_report(args):
    """Pretty-print a saved audit result."""
    scores_path = Path(args.dir) / "scores.json"
    audit_log_path = Path(args.dir) / "audit_log.md"

    if audit_log_path.exists():
        print(audit_log_path.read_text())
    elif scores_path.exists():
        with open(scores_path) as f:
            record = json.load(f)
        print(json.dumps(record, indent=2))
    else:
        print(f"ERROR: No scores.json or audit_log.md in {args.dir}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        prog="replicai",
        description="RepliCAI — AI-powered reproducibility auditor for biomedical research",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # audit subcommand
    audit_p = sub.add_parser("audit", help="Run a reproducibility audit on a paper")
    id_group = audit_p.add_mutually_exclusive_group()
    id_group.add_argument("--doi",  help="DOI of the paper (e.g. 10.1038/s41586-024-xxxxx)")
    id_group.add_argument("--pmid", help="PubMed ID (e.g. 41578418)")
    id_group.add_argument("--pdf",  help="Path to local PDF")
    audit_p.add_argument("--dir",  help="Pre-populated paper directory (skips metadata fetch)")
    audit_p.add_argument("--phase", choices=["extraction","accessibility","environment","execution","comparison"],
                         help="Run a single phase only")
    audit_p.add_argument("--json", action="store_true", help="Print full JSON result")
    audit_p.set_defaults(func=cmd_audit)

    # report subcommand
    report_p = sub.add_parser("report", help="Display results from a saved audit")
    report_p.add_argument("--dir", required=True, help="Path to audit output directory")
    report_p.set_defaults(func=cmd_report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
