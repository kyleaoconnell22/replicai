#!/usr/bin/env python3
"""Generate publication-ready figures and tables for the NIH Reproducibility Study.

Figures:
  1. Heatmap: 10 papers × 5 dimensions (updated with D5 reproductions)
  2. Radar: Mean dimension scores (D1 high → D5 drops off)
  3. Intramural vs extramural: box+strip and grouped bar
  4. Modality comparison: bar+strip by research area
  5. Barrier waterfall: failure rates by dimension
  6. Agent reproduction outcomes: match % per paper with comparison counts
  7. Agent workaround taxonomy: barrier type → workaround → outcome

Tables (LaTeX):
  1. Paper characteristics and D1-D5 audit scores
  2. Agent reproduction results
  3. Barrier classification and workarounds
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd
import seaborn as sns

RESULTS_DIR = Path(__file__).parent.parent / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"
PAPERS_DIR = Path(__file__).parent.parent / "papers"

# ── Nature Methods style ──────────────────────────────────────────────

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 8,
    "axes.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.1,
})

DIMENSION_LABELS = {
    "D1_data_findable": "D1: Data\nFindable",
    "D2_data_accessible": "D2: Data\nAccessible",
    "D3_code_methods_available": "D3: Code\nAvailable",
    "D4_environment_reconstructable": "D4: Env\nReconstructable",
    "D5_results_match": "D5: Results\nMatch",
}
DIMENSION_LABELS_SHORT = {
    "D1_data_findable": "D1",
    "D2_data_accessible": "D2",
    "D3_code_methods_available": "D3",
    "D4_environment_reconstructable": "D4",
    "D5_results_match": "D5",
}
DIMENSIONS = list(DIMENSION_LABELS.keys())

# Muted, colorblind-friendly palette
PAL = {
    "blue": "#3574B0",
    "orange": "#E6872E",
    "green": "#4AAF4E",
    "red": "#D14B4B",
    "purple": "#8E6CB8",
    "gray": "#999999",
    "teal": "#2AA5A0",
    "pink": "#D1729B",
}

MODALITY_COLORS = {
    "genomics_omics": PAL["blue"],
    "imaging": PAL["teal"],
    "clinical_ehr": PAL["green"],
    "epidemiology": PAL["orange"],
    "wet_lab": PAL["pink"],
}

MODALITY_LABELS = {
    "genomics_omics": "Genomics/\nOmics",
    "imaging": "Imaging",
    "clinical_ehr": "Clinical/\nEHR",
    "epidemiology": "Epidemiology",
    "wet_lab": "Wet-Lab",
}

PAPER_LABELS = [
    "01 Genomics (I)",
    "02 Genomics (E)",
    "03 Imaging (I)",
    "04 Imaging (E)",
    "05 Clinical (I)",
    "06 Clinical (E)",
    "07 Epi (I)",
    "08 Epi (E)",
    "09 Wet-lab (I)",
    "10 Wet-lab (E)",
]


# ── Reproduction data ─────────────────────────────────────────────────

REPRODUCTION_DATA = [
    {"paper": "01", "label": "HDM Multi-omics", "modality": "genomics_omics",
     "funding": "I", "status": "pending", "match_pct": None, "n_comparisons": None,
     "method": "pydeseq2 on GEO counts", "barrier": "Empty GitHub repo",
     "workaround": "Reconstructed DESeq2 from methods"},
    {"paper": "02", "label": "cosmoDA", "modality": "genomics_omics",
     "funding": "E", "status": "pending", "match_pct": None, "n_comparisons": None,
     "method": "PyPI package + Zenodo data", "barrier": "GitHub repo deleted (404)",
     "workaround": "Recovered code from PyPI tarball"},
    {"paper": "03", "label": "WMH Amyloid PET", "modality": "imaging",
     "funding": "I", "status": "blocked", "match_pct": None, "n_comparisons": None,
     "method": "N/A", "barrier": "All 3 datasets behind DUA",
     "workaround": "None possible without registration"},
    {"paper": "04", "label": "Diffusion MRI", "modality": "imaging",
     "funding": "E", "status": "pending", "match_pct": None, "n_comparisons": None,
     "method": "MATLAB→Python translation", "barrier": "MATLAB license required",
     "workaround": "Translated to Python (numpy/scipy/dipy)"},
    {"paper": "05", "label": "Cushing DXA", "modality": "clinical_ehr",
     "funding": "I", "status": "reproduced", "match_pct": 97.4, "n_comparisons": 38,
     "method": "Python stats on Figshare data", "barrier": "Published URL has typo",
     "workaround": "Corrected figsharecom → figshare.com"},
    {"paper": "06", "label": "Benzo Pilot", "modality": "clinical_ehr",
     "funding": "E", "status": "reproduced", "match_pct": 92.3, "n_comparisons": 27,
     "method": "Arithmetic consistency checks", "barrier": "No individual-level data",
     "workaround": "Back-calculated CIs from summary stats"},
    {"paper": "07", "label": "MEPS Preventive", "modality": "epidemiology",
     "funding": "I", "status": "reproduced", "match_pct": 70.0, "n_comparisons": 12,
     "method": "Python from methods + MEPS data", "barrier": "SAS/SUDAAN proprietary; variables undocumented",
     "workaround": "Translated SAS→Python; found vars via codebook search"},
    {"paper": "08", "label": "TB Phylogeo", "modality": "epidemiology",
     "funding": "E", "status": "pending", "match_pct": None, "n_comparisons": 62,
     "method": "Parabricks BWA+GATK→IQ-TREE", "barrier": "5,909 WGS samples need HPC",
     "workaround": "Running 200-sample subset on GCP GPU"},
    {"paper": "09", "label": "VDAC Proteomics", "modality": "wet_lab",
     "funding": "I", "status": "pending", "match_pct": None, "n_comparisons": None,
     "method": "FragPipe on MassIVE raw data", "barrier": "Proprietary Proteome Discoverer",
     "workaround": "Open-source FragPipe reanalysis"},
    {"paper": "10", "label": "EpiFlow", "modality": "wet_lab",
     "funding": "E", "status": "reproduced", "match_pct": 100.0, "n_comparisons": 189,
     "method": "Python reimplementation of R analysis", "barrier": "renv 284-package restore failed",
     "workaround": "Cross-language reproduction (R→Python)"},
]


def load_data() -> pd.DataFrame:
    return pd.read_csv(RESULTS_DIR / "scores_summary.csv")


# ── Figure 1: Heatmap ────────────────────────────────────────────────

def fig1_heatmap(df: pd.DataFrame):
    score_cols = [f"{d}_score" for d in DIMENSIONS]
    matrix = df[score_cols].copy()
    matrix.columns = [DIMENSION_LABELS[d] for d in DIMENSIONS]
    matrix.index = PAPER_LABELS

    # Replace NaN (N/A for wet-lab D4/D5) with -1 for distinct coloring
    mask = matrix.isna()
    matrix = matrix.fillna(-0.5)

    # Custom colormap: gray for N/A, red→yellow→green for 0→1→2
    cmap = LinearSegmentedColormap.from_list(
        "repro", ["#D14B4B", "#F5C242", "#4AAF4E"], N=256
    )
    cmap.set_under("#E0E0E0")  # N/A cells

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    sns.heatmap(
        matrix, annot=True, fmt=".0f", cmap=cmap,
        vmin=0, vmax=2, center=1,
        linewidths=0.8, linecolor="white",
        cbar_kws={"label": "Score (0–2)", "shrink": 0.7},
        mask=mask, ax=ax,
    )
    # Fill N/A cells
    for i in range(mask.shape[0]):
        for j in range(mask.shape[1]):
            if mask.iloc[i, j]:
                ax.add_patch(plt.Rectangle((j, i), 1, 1, fill=True,
                             facecolor="#E8E8E8", edgecolor="white", lw=0.8))
                ax.text(j + 0.5, i + 0.5, "N/A", ha="center", va="center",
                        fontsize=7, color="#999999", style="italic")

    ax.set_title("Reproducibility Scores by Paper and Dimension", fontsize=10, pad=10)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(axis="y", rotation=0, labelsize=7)
    ax.tick_params(axis="x", labelsize=7)

    fig.savefig(FIGURES_DIR / "fig1_heatmap.pdf")
    fig.savefig(FIGURES_DIR / "fig1_heatmap.png")
    plt.close()
    print("  Fig 1: Heatmap")


# ── Figure 2: Radar ──────────────────────────────────────────────────

def fig2_radar(df: pd.DataFrame):
    score_cols = [f"{d}_score" for d in DIMENSIONS]
    means = []
    for col, dim in zip(score_cols, DIMENSIONS):
        applicable = df[f"{dim}_applicable"]
        vals = df.loc[applicable, col].dropna()
        means.append(vals.mean() if len(vals) > 0 else 0)

    labels = [DIMENSION_LABELS[d].replace("\n", " ") for d in DIMENSIONS]
    n = len(labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    means_plot = means + [means[0]]
    angles_plot = angles + [angles[0]]

    fig, ax = plt.subplots(figsize=(4.5, 4.5), subplot_kw=dict(polar=True))
    ax.fill(angles_plot, means_plot, alpha=0.2, color=PAL["blue"])
    ax.plot(angles_plot, means_plot, "o-", color=PAL["blue"], linewidth=1.5, markersize=5)

    # Add value annotations
    for angle, mean, label in zip(angles, means, labels):
        ax.text(angle, mean + 0.15, f"{mean:.1f}", ha="center", va="bottom",
                fontsize=7, fontweight="bold", color=PAL["blue"])

    ax.set_xticks(angles)
    ax.set_xticklabels(labels, size=7)
    ax.set_ylim(0, 2)
    ax.set_yticks([0.5, 1.0, 1.5, 2.0])
    ax.set_yticklabels(["0.5", "1.0", "1.5", "2.0"], size=6, color="#666")
    ax.set_title("Mean Reproducibility Scores\nby Dimension", y=1.12, fontsize=10)

    fig.savefig(FIGURES_DIR / "fig2_radar.pdf")
    fig.savefig(FIGURES_DIR / "fig2_radar.png")
    plt.close()
    print("  Fig 2: Radar")


# ── Figure 3: Intramural vs Extramural ────────────────────────────────

def fig3_intramural_vs_extramural(df: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.5), gridspec_kw={"width_ratios": [1, 1.5]})

    order = ["intramural", "extramural"]
    colors = {"intramural": PAL["blue"], "extramural": PAL["orange"]}

    # Panel A: box + strip
    ax = axes[0]
    sns.boxplot(data=df, x="funding_type", y="reproducibility_pct",
                order=order, palette=colors, width=0.45, linewidth=0.8,
                fliersize=0, ax=ax)
    sns.stripplot(data=df, x="funding_type", y="reproducibility_pct",
                  order=order, color="black", size=5, alpha=0.5, ax=ax)

    # Add means as annotation
    for i, ft in enumerate(order):
        m = df[df["funding_type"] == ft]["reproducibility_pct"].mean()
        ax.text(i, m + 3, f"μ={m:.0f}%", ha="center", fontsize=7, fontweight="bold")

    ax.set_xlabel("")
    ax.set_ylabel("Reproducibility Score (%)")
    ax.set_title("A. Overall Score", fontsize=9, fontweight="bold")
    ax.set_ylim(0, 110)

    # Panel B: grouped bar per dimension
    ax = axes[1]
    dim_data = []
    for dim in DIMENSIONS:
        col = f"{dim}_score"
        for _, row in df.iterrows():
            if row.get(f"{dim}_applicable", True) and pd.notna(row[col]):
                dim_data.append({
                    "dimension": DIMENSION_LABELS_SHORT[dim],
                    "score": row[col],
                    "funding_type": row["funding_type"],
                })
    dim_df = pd.DataFrame(dim_data)

    sns.barplot(data=dim_df, x="dimension", y="score", hue="funding_type",
                hue_order=order, palette=colors, ax=ax, errorbar=None,
                edgecolor="white", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("Mean Score (0–2)")
    ax.set_title("B. By Dimension", fontsize=9, fontweight="bold")
    ax.legend(title="", fontsize=7, loc="upper right", framealpha=0.9)

    fig.tight_layout(w_pad=2)
    fig.savefig(FIGURES_DIR / "fig3_intramural_extramural.pdf")
    fig.savefig(FIGURES_DIR / "fig3_intramural_extramural.png")
    plt.close()
    print("  Fig 3: Intramural vs extramural")


# ── Figure 4: Modality ───────────────────────────────────────────────

def fig4_modality_comparison(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    df_plot = df.copy()
    df_plot["modality_label"] = df_plot["modality"].map(MODALITY_LABELS)

    modality_order = list(MODALITY_LABELS.values())
    colors = [MODALITY_COLORS[m] for m in MODALITY_LABELS.keys()]

    sns.barplot(data=df_plot, x="modality_label", y="reproducibility_pct",
                order=modality_order, palette=colors, ax=ax, errorbar=None,
                edgecolor="white", linewidth=0.5)
    sns.stripplot(data=df_plot, x="modality_label", y="reproducibility_pct",
                  order=modality_order, color="black", size=6, alpha=0.5, ax=ax)

    mean_all = df["reproducibility_pct"].mean()
    ax.axhline(y=mean_all, color=PAL["gray"], linestyle="--", linewidth=0.8, alpha=0.7)
    ax.text(4.5, mean_all + 2, f"mean={mean_all:.0f}%", fontsize=7, color=PAL["gray"],
            ha="right")

    ax.set_xlabel("")
    ax.set_ylabel("Reproducibility Score (%)")
    ax.set_title("Reproducibility by Research Modality", fontsize=10)
    ax.set_ylim(0, 110)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig4_modality.pdf")
    fig.savefig(FIGURES_DIR / "fig4_modality.png")
    plt.close()
    print("  Fig 4: Modality comparison")


# ── Figure 5: Barrier waterfall ───────────────────────────────────────

def fig5_barrier_waterfall(df: pd.DataFrame):
    with open(RESULTS_DIR / "scores_summary.json") as f:
        summary = json.load(f)

    barriers = summary.get("barriers", {})
    labels = []
    rates = []
    for dim in DIMENSIONS:
        b = barriers.get(dim, {})
        labels.append(DIMENSION_LABELS[dim].replace("\n", " "))
        rates.append(b.get("failure_rate", 0))

    # Sort descending
    sorted_pairs = sorted(zip(rates, labels), reverse=True)
    rates = [r for r, _ in sorted_pairs]
    labels = [l for _, l in sorted_pairs]

    fig, ax = plt.subplots(figsize=(5.5, 2.8))
    # Gradient colors from red (high failure) to green (low failure)
    bar_colors = [PAL["red"] if r > 50 else PAL["orange"] if r > 20 else PAL["green"]
                  for r in rates]
    bars = ax.barh(labels, rates, color=bar_colors, height=0.55, edgecolor="white", linewidth=0.5)

    for bar, rate in zip(bars, rates):
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2,
                f"{rate:.0f}%", va="center", fontsize=7, fontweight="bold")

    ax.set_xlabel("Failure Rate (%)")
    ax.set_title("Reproducibility Barriers by Dimension", fontsize=10)
    ax.set_xlim(0, 80)
    ax.invert_yaxis()

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig5_barriers.pdf")
    fig.savefig(FIGURES_DIR / "fig5_barriers.png")
    plt.close()
    print("  Fig 5: Barrier waterfall")


# ── Figure 6: Agent reproduction outcomes ─────────────────────────────

def fig6_reproduction_outcomes():
    """Horizontal bar chart: match % per paper, color-coded by status."""
    fig, ax = plt.subplots(figsize=(7, 4.5))

    papers = REPRODUCTION_DATA[::-1]  # reverse for bottom-to-top
    y_pos = np.arange(len(papers))
    labels = [f"{p['paper']} {p['label']}" for p in papers]

    status_colors = {
        "reproduced": PAL["green"],
        "pending": PAL["blue"],
        "blocked": PAL["red"],
    }

    bar_vals = []
    bar_colors = []
    for p in papers:
        if p["match_pct"] is not None:
            bar_vals.append(p["match_pct"])
        elif p["status"] == "blocked":
            bar_vals.append(0)
        else:
            bar_vals.append(0)  # pending — shown as dashed outline
        bar_colors.append(status_colors[p["status"]])

    bars = ax.barh(y_pos, bar_vals, color=bar_colors, height=0.6,
                   edgecolor="white", linewidth=0.5, alpha=0.85)

    # Add pending bars as outlines
    for i, p in enumerate(papers):
        if p["status"] == "pending":
            ax.barh(y_pos[i], 50, color="none", edgecolor=PAL["blue"],
                    linewidth=1.0, linestyle="--", height=0.6, alpha=0.5)
            ax.text(25, y_pos[i], "running on GCP...", ha="center", va="center",
                    fontsize=6, color=PAL["blue"], style="italic")
        elif p["status"] == "blocked":
            ax.text(3, y_pos[i], "blocked (DUA)", ha="left", va="center",
                    fontsize=6, color="white", fontweight="bold")

    # Annotations for reproduced papers
    for i, p in enumerate(papers):
        if p["match_pct"] is not None:
            n_text = f" ({p['n_comparisons']} checks)" if p["n_comparisons"] else ""
            ax.text(p["match_pct"] + 1.5, y_pos[i],
                    f"{p['match_pct']:.0f}%{n_text}",
                    va="center", fontsize=7, fontweight="bold")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlabel("Reproduction Match (%)")
    ax.set_title("AI Agent Reproduction Outcomes by Paper", fontsize=10)
    ax.set_xlim(0, 115)

    # Legend
    legend_patches = [
        mpatches.Patch(color=PAL["green"], label="Reproduced"),
        mpatches.Patch(color=PAL["blue"], label="Running on GCP"),
        mpatches.Patch(color=PAL["red"], label="Blocked (DUA)"),
    ]
    ax.legend(handles=legend_patches, loc="lower right", fontsize=7, framealpha=0.9)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig6_reproduction_outcomes.pdf")
    fig.savefig(FIGURES_DIR / "fig6_reproduction_outcomes.png")
    plt.close()
    print("  Fig 6: Reproduction outcomes")


# ── Figure 7: Barrier → Workaround → Outcome ─────────────────────────

def fig7_workaround_taxonomy():
    """Grouped summary: barrier types, workaround categories, and outcomes."""
    # Categorize barriers
    barrier_types = {
        "No code shared": 0,
        "Code repo deleted/empty": 0,
        "Data behind DUA/login": 0,
        "Proprietary software": 0,
        "URL error in paper": 0,
        "Variables undocumented": 0,
        "Data not deposited": 0,
    }

    workaround_types = {
        "Reconstructed from methods": 0,
        "Recovered from package manager": 0,
        "Translated to open-source": 0,
        "Corrected URL/identifier": 0,
        "Searched codebook/documentation": 0,
        "Used alternate data source": 0,
        "No workaround possible": 0,
    }

    # Count from reproduction data
    for p in REPRODUCTION_DATA:
        b = p["barrier"].lower()
        if "no code" in b or "no analysis" in b:
            barrier_types["No code shared"] += 1
        if "empty" in b or "deleted" in b or "404" in b:
            barrier_types["Code repo deleted/empty"] += 1
        if "dua" in b or "login" in b or "registration" in b or "behind" in b:
            barrier_types["Data behind DUA/login"] += 1
        if "proprietary" in b or "matlab" in b or "sas" in b:
            barrier_types["Proprietary software"] += 1
        if "typo" in b or "url" in b:
            barrier_types["URL error in paper"] += 1
        if "undocumented" in b:
            barrier_types["Variables undocumented"] += 1
        if "not deposited" in b or "not yet" in b:
            barrier_types["Data not deposited"] += 1

        w = p["workaround"].lower()
        if "reconstruct" in w or "from methods" in w:
            workaround_types["Reconstructed from methods"] += 1
        if "recovered" in w or "pypi" in w or "package" in w:
            workaround_types["Recovered from package manager"] += 1
        if "translat" in w or "python" in w or "open-source" in w:
            workaround_types["Translated to open-source"] += 1
        if "correct" in w or "url" in w:
            workaround_types["Corrected URL/identifier"] += 1
        if "codebook" in w or "search" in w:
            workaround_types["Searched codebook/documentation"] += 1
        if "alternate" in w or "csv" in w:
            workaround_types["Used alternate data source"] += 1
        if "none" in w or "not possible" in w:
            workaround_types["No workaround possible"] += 1

    fig, axes = plt.subplots(1, 2, figsize=(9, 4))

    # Panel A: Barrier types
    ax = axes[0]
    bt = {k: v for k, v in sorted(barrier_types.items(), key=lambda x: x[1], reverse=True) if v > 0}
    bars_a = ax.barh(list(bt.keys()), list(bt.values()), color=PAL["red"],
                     height=0.55, alpha=0.8, edgecolor="white")
    for bar, val in zip(bars_a, bt.values()):
        ax.text(bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=7, fontweight="bold")
    ax.set_xlabel("Papers affected")
    ax.set_title("A. Barriers Encountered", fontsize=9, fontweight="bold")
    ax.invert_yaxis()
    ax.tick_params(axis="y", labelsize=7)

    # Panel B: Workaround types
    ax = axes[1]
    wt = {k: v for k, v in sorted(workaround_types.items(), key=lambda x: x[1], reverse=True) if v > 0}
    colors_w = [PAL["green"] if k != "No workaround possible" else PAL["gray"] for k in wt.keys()]
    bars_b = ax.barh(list(wt.keys()), list(wt.values()), color=colors_w,
                     height=0.55, alpha=0.8, edgecolor="white")
    for bar, val in zip(bars_b, wt.values()):
        ax.text(bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
                str(val), va="center", fontsize=7, fontweight="bold")
    ax.set_xlabel("Times used")
    ax.set_title("B. Agent Workarounds", fontsize=9, fontweight="bold")
    ax.invert_yaxis()
    ax.tick_params(axis="y", labelsize=7)

    fig.tight_layout(w_pad=3)
    fig.savefig(FIGURES_DIR / "fig7_barrier_workarounds.pdf")
    fig.savefig(FIGURES_DIR / "fig7_barrier_workarounds.png")
    plt.close()
    print("  Fig 7: Barrier taxonomy")


# ── Table 1: Paper characteristics ────────────────────────────────────

def table1_paper_characteristics(df: pd.DataFrame):
    """Generate LaTeX table of paper characteristics + D1-D5 scores."""
    rows = []
    for i, (_, row) in enumerate(df.iterrows()):
        paper_num = f"{i+1:02d}"
        modality = row["modality"].replace("_", "/").title()
        funding = "Intra" if row["funding_type"] == "intramural" else "Extra"
        d_scores = []
        for dim in DIMENSIONS:
            val = row[f"{dim}_score"]
            if pd.isna(val):
                d_scores.append("--")
            else:
                d_scores.append(str(int(val)))
        total = f"{row['total_score']:.0f}/{row['max_possible_score']:.0f}"
        pct = f"{row['reproducibility_pct']:.0f}\\%"
        rows.append(f"  {paper_num} & {modality} & {funding} & "
                     + " & ".join(d_scores) + f" & {total} & {pct} \\\\")

    latex = r"""\begin{table}[htbp]
\centering
\caption{Reproducibility audit scores for 10 NIH-funded papers (2026). D1--D5 scored 0--2; D4--D5 not applicable (--) for wet-lab papers.}
\label{tab:scores}
\small
\begin{tabular}{llcccccccr}
\toprule
Paper & Modality & Fund. & D1 & D2 & D3 & D4 & D5 & Total & \% \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""

    (TABLES_DIR / "table1_scores.tex").write_text(latex)
    print("  Table 1: Paper characteristics")


# ── Table 2: Reproduction results ─────────────────────────────────────

def table2_reproduction_results():
    rows = []
    for p in REPRODUCTION_DATA:
        status_map = {"reproduced": "\\textbf{Reproduced}", "pending": "Running",
                      "blocked": "Blocked"}
        match_str = f"{p['match_pct']:.0f}\\%" if p['match_pct'] else "--"
        n_str = str(p['n_comparisons']) if p['n_comparisons'] else "--"
        rows.append(f"  {p['paper']} & {p['label']} & {p['funding']} & "
                     f"{status_map[p['status']]} & {match_str} & {n_str} & "
                     f"{p['method']} \\\\")

    latex = r"""\begin{table}[htbp]
\centering
\caption{AI agent reproduction results. Match \% = proportion of testable numerical comparisons within tolerance of published values. ``Running'' papers are executing on GCP at time of submission.}
\label{tab:reproduction}
\small
\begin{tabular}{llclrlp{4cm}}
\toprule
\# & Paper & Fund. & Status & Match & $n$ & Method \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""

    (TABLES_DIR / "table2_reproduction.tex").write_text(latex)
    print("  Table 2: Reproduction results")


# ── Table 3: Barrier classification ───────────────────────────────────

def table3_barriers():
    rows = []
    for p in REPRODUCTION_DATA:
        rows.append(f"  {p['paper']} & {p['label']} & {p['barrier']} & "
                     f"{p['workaround']} \\\\")

    latex = r"""\begin{table}[htbp]
\centering
\caption{Barriers encountered during AI agent reproduction and workarounds employed. Each row represents the primary barrier for one paper.}
\label{tab:barriers}
\small
\begin{tabular}{llp{4.5cm}p{5cm}}
\toprule
\# & Paper & Barrier & Agent Workaround \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""

    (TABLES_DIR / "table3_barriers.tex").write_text(latex)
    print("  Table 3: Barrier classification")


# ── Main ──────────────────────────────────────────────────────────────

def main():
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)

    df = load_data()
    print(f"Generating figures and tables for {len(df)} papers...\n")
    print("Figures:")

    fig1_heatmap(df)
    fig2_radar(df)
    fig3_intramural_vs_extramural(df)
    fig4_modality_comparison(df)
    fig5_barrier_waterfall(df)
    fig6_reproduction_outcomes()
    fig7_workaround_taxonomy()

    print("\nTables:")
    table1_paper_characteristics(df)
    table2_reproduction_results()
    table3_barriers()

    print(f"\nAll outputs saved to:\n  {FIGURES_DIR}/\n  {TABLES_DIR}/")


if __name__ == "__main__":
    main()
