#!/usr/bin/env bash
# Paper 01: HDM Multi-Omics — DESeq2 RNA-seq Reproduction
# Runs pydeseq2 on GEO GSE308855 raw counts to reproduce Fig 4A DEG counts
#
# GCP VM: e2-standard-4 (4 vCPU, 16 GB RAM) + 20 GB disk
# Estimated cost: ~$0.50
# Estimated time: 15-30 minutes
#
# Published results (Fig 4A):
#   Normal lung: 1,390 DEGs (HDM vs Vehicle)
#   Tumor: 599 DEGs (HDM vs Vehicle)
#   Cutoffs: FDR < 0.05, |log2FC| >= 1

set -euo pipefail

WORKDIR=/tmp/paper_01
RESULTS_BUCKET="gs://nih-repro-results/paper_01"
GEO_URL="https://ftp.ncbi.nlm.nih.gov/geo/series/GSE308nnn/GSE308855/suppl/GSE308855_raw_counts.txt.gz"

mkdir -p $WORKDIR/{data,results}
cd $WORKDIR

# ── Install dependencies ─────────────────────────────────────────────
apt-get update -qq && apt-get install -y -qq python3-pip wget 2>/dev/null
pip3 install -q pydeseq2 pandas numpy scikit-learn

# ── Download GEO count matrix ────────────────────────────────────────
echo "Downloading GSE308855 raw counts..."
wget -q "$GEO_URL" -O data/GSE308855_raw_counts.txt.gz
echo "  Downloaded: $(ls -lh data/GSE308855_raw_counts.txt.gz | awk '{print $5}')"

# ── Run reproduction script ──────────────────────────────────────────
cat > reproduce.py << 'PYEOF'
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from pydeseq2.dds import DeseqDataSet
from pydeseq2.ds import DeseqStats

# Sample metadata from GEO GSE308855
SAMPLE_META = {
    "M_37_2_H1": {"tissue": "Normal", "treatment": "VEH"},
    "M_37_2_T1": {"tissue": "Tumor",  "treatment": "VEH"},
    "M_37_3_H1": {"tissue": "Normal", "treatment": "HDM"},
    "M_37_3_T2": {"tissue": "Tumor",  "treatment": "VEH"},
    "M_38_2_H2": {"tissue": "Normal", "treatment": "VEH"},
    "M_38_2_T2": {"tissue": "Tumor",  "treatment": "VEH"},
    "M_39_1_H2": {"tissue": "Normal", "treatment": "HDM"},
    "M_39_1_T3": {"tissue": "Tumor",  "treatment": "HDM"},
    "M_39_3_H2": {"tissue": "Normal", "treatment": "HDM"},
    "M_39_3_T1": {"tissue": "Tumor",  "treatment": "HDM"},
    "M_40_2_H2": {"tissue": "Normal", "treatment": "VEH"},
    "M_40_2_T2": {"tissue": "Tumor",  "treatment": "HDM"},
}

FDR_CUTOFF = 0.05
LFC_CUTOFF = 1.0

def load_counts(path):
    df = pd.read_csv(path, sep="\t", index_col=0)
    if "Length" in df.columns:
        df = df.drop(columns=["Length"])
    return df

def run_deseq2(counts, metadata, tissue_label):
    mask = metadata["tissue"] == tissue_label
    meta_sub = metadata.loc[mask].copy()
    counts_sub = counts[meta_sub.index.tolist()]

    # Filter low-count genes
    keep = counts_sub.sum(axis=1) >= 10
    counts_filt = counts_sub.loc[keep]
    print(f"\n{tissue_label}: {len(meta_sub)} samples, {counts_filt.shape[0]} genes after filtering")

    counts_t = counts_filt.T
    meta_sub["treatment"] = pd.Categorical(meta_sub["treatment"], categories=["VEH", "HDM"])

    dds = DeseqDataSet(counts=counts_t, metadata=meta_sub, design="~treatment")
    dds.deseq2()

    stat_res = DeseqStats(dds, contrast=["treatment", "HDM", "VEH"])
    stat_res.summary()
    results_df = stat_res.results_df.copy()

    sig = results_df[
        (results_df["padj"] < FDR_CUTOFF) & (results_df["log2FoldChange"].abs() >= LFC_CUTOFF)
    ]
    n_up = int((sig["log2FoldChange"] > 0).sum())
    n_down = int((sig["log2FoldChange"] < 0).sum())

    results_df.to_csv(f"results/deseq2_{tissue_label.lower()}_results.tsv", sep="\t")
    return len(sig), n_up, n_down

# Load data
counts = load_counts("data/GSE308855_raw_counts.txt.gz")
print(f"Count matrix: {counts.shape[0]} genes x {counts.shape[1]} samples")

records = []
for s in counts.columns:
    meta = SAMPLE_META[s]
    records.append({"sample": s, "tissue": meta["tissue"], "treatment": meta["treatment"]})
metadata = pd.DataFrame(records).set_index("sample")

# Run both tissues
normal_deg, normal_up, normal_down = run_deseq2(counts, metadata, "Normal")
tumor_deg, tumor_up, tumor_down = run_deseq2(counts, metadata, "Tumor")

# Compare to published
pub_normal, pub_tumor = 1390, 599
normal_pct = ((normal_deg - pub_normal) / pub_normal) * 100
tumor_pct = ((tumor_deg - pub_tumor) / pub_tumor) * 100

print(f"\n{'='*60}")
print(f"Normal DEGs: reproduced={normal_deg} published={pub_normal} diff={normal_pct:+.1f}%")
print(f"Tumor DEGs:  reproduced={tumor_deg} published={pub_tumor} diff={tumor_pct:+.1f}%")

results = {
    "paper_id": "01",
    "pmid": "41610471",
    "analysis": "RNA-seq DESeq2 (Fig 4A)",
    "method": "pydeseq2 on GCP e2-standard-4",
    "normal_lung": {
        "reproduced_degs": normal_deg, "published_degs": pub_normal,
        "pct_difference": round(normal_pct, 1),
        "up_hdm": normal_up, "down_hdm": normal_down,
    },
    "tumor": {
        "reproduced_degs": tumor_deg, "published_degs": pub_tumor,
        "pct_difference": round(tumor_pct, 1),
        "up_hdm": tumor_up, "down_hdm": tumor_down,
    },
    "match": abs(normal_pct) <= 15 and abs(tumor_pct) <= 15,
    "timestamp": datetime.now(timezone.utc).isoformat(),
}

with open("results/reproduction_results.json", "w") as f:
    json.dump(results, f, indent=2)

print(f"\nResults saved to results/reproduction_results.json")
PYEOF

python3 reproduce.py 2>&1 | tee results/run_log.txt

# ── Upload results ────────────────────────────────────────────────────
echo "Uploading results..."
gsutil -m cp -r results/ "$RESULTS_BUCKET/" 2>/dev/null || \
  echo "gsutil upload failed — results in $WORKDIR/results/"

echo "Paper 01 reproduction complete!"
