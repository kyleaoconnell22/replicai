#!/usr/bin/env python3
"""
Reproduce DESeq2 differential expression analysis from Paper 01:
  HDM Multi-omics Profiling (PMID 41610471, Neoplasia)

Published results (Fig 4A):
  - 1,390 DEGs in normal lung tissue (HDM vs Vehicle)
  - 599 DEGs in tumor tissue (HDM vs Vehicle)
  - Cutoffs: FDR < 0.05 and |log2FC| >= 1

Data source: GEO GSE308855 (raw counts from featureCounts)
Method: pydeseq2 (Python implementation of DESeq2)
"""

import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from pydeseq2.dds import DeseqDataSet
from pydeseq2.ds import DeseqStats

# ---------------------------------------------------------------------------
# Sample metadata from GEO (GSE308855) — authoritative mapping
# ---------------------------------------------------------------------------
# Sample metadata: treatment assigned per MOUSE, confirmed via
# Methylation/sample_annotation.csv in the GitHub repo:
#   Mouse 37 = VEH, Mouse 38 = VEH, Mouse 39 = HDM, Mouse 40 = HDM
# Column naming: M_{mouse}_{rep}_{H=Normal|T=Tumor}{sample}
SAMPLE_META = {
    "M_37_2_H1": {"tissue": "Normal", "treatment": "VEH"},   # m37=VEH
    "M_37_2_T1": {"tissue": "Tumor",  "treatment": "VEH"},   # m37=VEH
    "M_37_3_H1": {"tissue": "Normal", "treatment": "VEH"},   # m37=VEH (was HDM — FIXED)
    "M_37_3_T2": {"tissue": "Tumor",  "treatment": "VEH"},   # m37=VEH
    "M_38_2_H2": {"tissue": "Normal", "treatment": "VEH"},   # m38=VEH
    "M_38_2_T2": {"tissue": "Tumor",  "treatment": "VEH"},   # m38=VEH
    "M_39_1_H2": {"tissue": "Normal", "treatment": "HDM"},   # m39=HDM
    "M_39_1_T3": {"tissue": "Tumor",  "treatment": "HDM"},   # m39=HDM
    "M_39_3_H2": {"tissue": "Normal", "treatment": "HDM"},   # m39=HDM
    "M_39_3_T1": {"tissue": "Tumor",  "treatment": "HDM"},   # m39=HDM
    "M_40_2_H2": {"tissue": "Normal", "treatment": "HDM"},   # m40=HDM (was VEH — FIXED)
    "M_40_2_T2": {"tissue": "Tumor",  "treatment": "HDM"},   # m40=HDM
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COUNTS_FILE = os.path.join(BASE_DIR, "data", "GSE308855_raw_counts.txt.gz")
OUTPUT_FILE = os.path.join(BASE_DIR, "reproduction_results.json")

FDR_CUTOFF = 0.05
LFC_CUTOFF = 1.0


def load_counts(path):
    """Load the featureCounts count matrix, set Geneid as index, drop Length."""
    df = pd.read_csv(path, sep="\t", index_col=0)
    if "Length" in df.columns:
        df = df.drop(columns=["Length"])
    return df


def build_metadata(sample_names):
    """Build a metadata DataFrame aligned to count matrix columns."""
    records = []
    for s in sample_names:
        meta = SAMPLE_META[s]
        records.append({"sample": s, "tissue": meta["tissue"], "treatment": meta["treatment"]})
    return pd.DataFrame(records).set_index("sample")


def run_deseq2(counts, metadata, tissue_label):
    """
    Run DESeq2 for HDM vs VEH within one tissue type.
    Returns the full results DataFrame and the number of DEGs.
    """
    # Subset to the tissue
    mask = metadata["tissue"] == tissue_label
    meta_sub = metadata.loc[mask].copy()
    counts_sub = counts[meta_sub.index.tolist()]

    print(f"\n{'='*60}")
    print(f"Tissue: {tissue_label}")
    print(f"Samples: {meta_sub.index.tolist()}")
    print(f"  HDM: {meta_sub[meta_sub['treatment'] == 'HDM'].index.tolist()}")
    print(f"  VEH: {meta_sub[meta_sub['treatment'] == 'VEH'].index.tolist()}")

    # Filter low-count genes: keep genes with at least 10 counts total
    gene_sums = counts_sub.sum(axis=1)
    keep = gene_sums >= 10
    counts_filt = counts_sub.loc[keep]
    print(f"Genes after filtering (sum >= 10): {counts_filt.shape[0]}")

    # pydeseq2 expects samples as rows, genes as columns
    counts_t = counts_filt.T

    # Set reference level to VEH so contrast is HDM vs VEH
    meta_sub["treatment"] = pd.Categorical(
        meta_sub["treatment"], categories=["VEH", "HDM"]
    )

    # Fit DESeq2 model
    dds = DeseqDataSet(
        counts=counts_t,
        metadata=meta_sub,
        design="~treatment",
    )
    dds.deseq2()

    # Statistical testing: HDM vs VEH
    stat_res = DeseqStats(dds, contrast=["treatment", "HDM", "VEH"])
    stat_res.summary()
    results_df = stat_res.results_df.copy()

    # Apply cutoffs
    sig = results_df[
        (results_df["padj"] < FDR_CUTOFF)
        & (results_df["log2FoldChange"].abs() >= LFC_CUTOFF)
    ]

    n_up = int((sig["log2FoldChange"] > 0).sum())
    n_down = int((sig["log2FoldChange"] < 0).sum())
    n_total = len(sig)

    print(f"\nDEGs (FDR < {FDR_CUTOFF}, |log2FC| >= {LFC_CUTOFF}): {n_total}")
    print(f"  Up in HDM: {n_up}")
    print(f"  Down in HDM: {n_down}")

    # Save full results to TSV
    out_tsv = os.path.join(BASE_DIR, f"deseq2_{tissue_label.lower()}_results.tsv")
    results_df.to_csv(out_tsv, sep="\t")
    print(f"Full results saved to: {out_tsv}")

    return results_df, n_total, n_up, n_down


def main():
    print("Loading count matrix...")
    counts = load_counts(COUNTS_FILE)
    print(f"Count matrix: {counts.shape[0]} genes x {counts.shape[1]} samples")
    print(f"Samples: {counts.columns.tolist()}")

    metadata = build_metadata(counts.columns.tolist())
    print(f"\nMetadata:\n{metadata}")

    # Run DESeq2 for each tissue
    normal_df, normal_deg, normal_up, normal_down = run_deseq2(counts, metadata, "Normal")
    tumor_df, tumor_deg, tumor_up, tumor_down = run_deseq2(counts, metadata, "Tumor")

    # Compare to published values
    published_normal = 1390
    published_tumor = 599

    normal_pct_diff = ((normal_deg - published_normal) / published_normal) * 100
    tumor_pct_diff = ((tumor_deg - published_tumor) / published_tumor) * 100

    print(f"\n{'='*60}")
    print("COMPARISON TO PUBLISHED RESULTS")
    print(f"{'='*60}")
    print(f"Normal lung DEGs:  Reproduced={normal_deg}  Published={published_normal}  Diff={normal_pct_diff:+.1f}%")
    print(f"Tumor DEGs:        Reproduced={tumor_deg}  Published={published_tumor}  Diff={tumor_pct_diff:+.1f}%")

    # Build output JSON
    results = {
        "paper_id": "01",
        "pmid": "41610471",
        "title": "HDM Multi-omics Profiling of LLC Lung Tumors",
        "analysis": "RNA-seq differential expression (DESeq2)",
        "geo_accession": "GSE308855",
        "method": "pydeseq2 (Python DESeq2 implementation)",
        "cutoffs": {
            "fdr": FDR_CUTOFF,
            "log2fc_abs": LFC_CUTOFF,
        },
        "normal_lung": {
            "comparison": "HDM vs Vehicle",
            "n_hdm": 3,
            "n_veh": 3,
            "reproduced_degs": normal_deg,
            "published_degs": published_normal,
            "pct_difference": round(normal_pct_diff, 1),
            "up_in_hdm": normal_up,
            "down_in_hdm": normal_down,
        },
        "tumor": {
            "comparison": "HDM vs Vehicle",
            "n_hdm": 3,
            "n_veh": 3,
            "reproduced_degs": tumor_deg,
            "published_degs": published_tumor,
            "pct_difference": round(tumor_pct_diff, 1),
            "up_in_hdm": tumor_up,
            "down_in_hdm": tumor_down,
        },
        "reproducibility_assessment": "",  # filled below
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Assess reproducibility
    both_close = abs(normal_pct_diff) <= 15 and abs(tumor_pct_diff) <= 15
    if both_close:
        results["reproducibility_assessment"] = (
            "CLOSE MATCH — reproduced DEG counts within 15% of published values "
            "for both tissue comparisons."
        )
    else:
        results["reproducibility_assessment"] = (
            f"PARTIAL — Normal lung diff {normal_pct_diff:+.1f}%, "
            f"Tumor diff {tumor_pct_diff:+.1f}%. "
            "Differences may be due to pydeseq2 vs R DESeq2 implementation, "
            "gene filtering strategy, or annotation version."
        )

    with open(OUTPUT_FILE, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
