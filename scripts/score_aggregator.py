#!/usr/bin/env python3
"""Aggregate scores across all audited papers and produce summary statistics."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd


PAPERS_DIR = Path(__file__).parent.parent / "papers"
RESULTS_DIR = Path(__file__).parent.parent / "results"

DIMENSIONS = [
    "D1_data_findable",
    "D2_data_accessible",
    "D3_code_methods_available",
    "D4_environment_reconstructable",
    "D5_results_match",
]


def load_all_scores() -> list[dict]:
    """Load scores.json from all paper directories."""
    scores = []
    for paper_dir in sorted(PAPERS_DIR.glob("paper_*")):
        scores_file = paper_dir / "scores.json"
        if scores_file.exists():
            with open(scores_file) as f:
                scores.append(json.load(f))
    return scores


def build_scores_dataframe(scores: list[dict]) -> pd.DataFrame:
    """Convert score records into a flat DataFrame."""
    rows = []
    for s in scores:
        row = {
            "pmid": s["pmid"],
            "doi": s["doi"],
            "modality": s["modality"],
            "funding_type": s["funding_type"],
            "is_computational": s["is_computational"],
            "total_score": s["total_score"],
            "max_possible_score": s["max_possible_score"],
            "reproducibility_pct": s["reproducibility_percentage"],
            "audit_minutes": s.get("audit_duration_minutes"),
        }
        for dim in DIMENSIONS:
            dim_data = s["dimensions"].get(dim, {})
            row[f"{dim}_score"] = dim_data.get("score")
            row[f"{dim}_applicable"] = dim_data.get("applicable", False)
            row[f"{dim}_confidence"] = dim_data.get("agent_confidence")
        rows.append(row)

    return pd.DataFrame(rows)


def compute_summary(df: pd.DataFrame) -> dict:
    """Compute aggregate statistics."""
    summary = {
        "n_papers": len(df),
        "n_intramural": int((df["funding_type"] == "intramural").sum()),
        "n_extramural": int((df["funding_type"] == "extramural").sum()),
        "n_computational": int(df["is_computational"].sum()),
        "n_wet_lab": int((~df["is_computational"]).sum()),
    }

    # Overall reproducibility
    summary["mean_reproducibility_pct"] = round(df["reproducibility_pct"].mean(), 1)
    summary["median_reproducibility_pct"] = round(df["reproducibility_pct"].median(), 1)
    summary["std_reproducibility_pct"] = round(df["reproducibility_pct"].std(), 1)

    # Per-dimension means (only for applicable papers)
    for dim in DIMENSIONS:
        col = f"{dim}_score"
        applicable = df[f"{dim}_applicable"]
        if applicable.any():
            vals = df.loc[applicable, col].dropna()
            summary[f"{dim}_mean"] = round(vals.mean(), 2)
            summary[f"{dim}_median"] = round(vals.median(), 2)
        else:
            summary[f"{dim}_mean"] = None
            summary[f"{dim}_median"] = None

    # Intramural vs extramural comparison
    for ft in ["intramural", "extramural"]:
        subset = df[df["funding_type"] == ft]
        if len(subset) > 0:
            summary[f"{ft}_mean_pct"] = round(subset["reproducibility_pct"].mean(), 1)
            summary[f"{ft}_median_pct"] = round(subset["reproducibility_pct"].median(), 1)

    # Modality breakdown
    modality_stats = {}
    for modality in df["modality"].unique():
        subset = df[df["modality"] == modality]
        modality_stats[modality] = {
            "n": len(subset),
            "mean_pct": round(subset["reproducibility_pct"].mean(), 1),
        }
    summary["modality_breakdown"] = modality_stats

    # Common barriers (dimensions scoring 0)
    barriers = {}
    for dim in DIMENSIONS:
        col = f"{dim}_score"
        applicable = df[f"{dim}_applicable"]
        zeros = df.loc[applicable, col].eq(0).sum() if applicable.any() else 0
        total = applicable.sum()
        barriers[dim] = {
            "failure_count": int(zeros),
            "total_applicable": int(total),
            "failure_rate": round(zeros / total * 100, 1) if total > 0 else 0,
        }
    summary["barriers"] = barriers

    return summary


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    scores = load_all_scores()
    if not scores:
        print("No scored papers found. Run the auditor first.")
        return

    df = build_scores_dataframe(scores)

    # Save CSV
    csv_path = RESULTS_DIR / "scores_summary.csv"
    df.to_csv(csv_path, index=False)
    print(f"Scores CSV: {csv_path}")

    # Compute and save summary
    summary = compute_summary(df)
    summary_path = RESULTS_DIR / "scores_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary JSON: {summary_path}")

    # Print summary
    print(f"\n{'='*60}")
    print(f"NIH REPRODUCIBILITY AUDIT — AGGREGATE RESULTS")
    print(f"{'='*60}")
    print(f"Papers audited: {summary['n_papers']}")
    print(f"  Intramural: {summary['n_intramural']}")
    print(f"  Extramural: {summary['n_extramural']}")
    print(f"  Computational: {summary['n_computational']}")
    print(f"  Wet-lab: {summary['n_wet_lab']}")
    print(f"\nOverall reproducibility: {summary['mean_reproducibility_pct']}% "
          f"(median: {summary['median_reproducibility_pct']}%)")

    if summary.get("intramural_mean_pct") is not None:
        print(f"\nIntramural: {summary['intramural_mean_pct']}% mean")
        print(f"Extramural: {summary.get('extramural_mean_pct', 'N/A')}% mean")

    print(f"\nPer-dimension means:")
    for dim in DIMENSIONS:
        mean = summary.get(f"{dim}_mean")
        label = dim.replace("_", " ").replace("D1 ", "D1: ").replace("D2 ", "D2: ")
        label = label.replace("D3 ", "D3: ").replace("D4 ", "D4: ").replace("D5 ", "D5: ")
        print(f"  {label}: {mean}/2" if mean is not None else f"  {label}: N/A")

    print(f"\nBarriers (failure rate = score 0):")
    for dim, barrier in summary["barriers"].items():
        label = dim.split("_", 1)[1].replace("_", " ").title()
        print(f"  {label}: {barrier['failure_rate']}% "
              f"({barrier['failure_count']}/{barrier['total_applicable']})")


if __name__ == "__main__":
    main()
