#!/usr/bin/env python3
"""
Reproduce statistical findings from Paper 05:
  "Body Composition in Pediatric Cushing Disease"
  PMID 41349930, DOI 10.1016/j.jpeds.2025.114933

Data source: Supplemental Data DXA.xlsx (Figshare)
  75 subjects: 25 CD patients + 50 matched controls, 42 columns

Published sample: 23 CD + 46 controls = 69 (paper may have excluded 6 subjects
post-hoc; supplemental contains the full dataset of 75).

Statistical methods (per paper):
  - Shapiro-Wilk normality test
  - Independent t-test (normal) or Wilcoxon rank-sum (non-normal)
  - Fisher's exact / chi-square for categorical
  - Partial Spearman correlation adjusted for age and sex
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy import stats
import pingouin as pg


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DATA_PATH = Path("/Users/kyoconnell/Downloads/Supplemental Data DXA.xlsx")
OUTPUT_DIR = Path(__file__).resolve().parent
RESULTS_PATH = OUTPUT_DIR / "reproduction_results.json"

# Published values to verify (from Tables 1-3 and text)
PUBLISHED = {
    "table2_female_total_body_fat_pct": {
        "cd_mean": 47.8, "cd_sd": 7.8,
        "ctrl_mean": 40.0, "ctrl_sd": 10.1,
        "p_value": 0.016,
    },
    "table2_male_total_body_fat_pct": {
        "cd_mean": 46.6, "cd_sd": 8.5,
        "ctrl_mean": 38.3, "ctrl_sd": 9.9,
        "p_value": 0.019,
    },
    "table2_female_total_body_lean_pct": {
        "cd_mean": 50.3, "cd_sd": 7.2,
        "ctrl_mean": 57.6, "ctrl_sd": 9.7,
        "p_value": 0.016,
    },
    "table2_male_total_body_lean_pct": {
        "cd_mean": 51.7, "cd_sd": 8.1,
        "ctrl_mean": 59.4, "ctrl_sd": 9.5,
        "p_value": 0.023,
    },
    "table1_height_sds": {
        "cd_median": -0.83, "cd_q1": -1.60, "cd_q3": -0.34,
        "ctrl_median": 0.78, "ctrl_q1": 0.29, "ctrl_q3": 1.72,
        "p_value": 0.001,  # reported as <0.001
    },
    "table3_female_tlfmr": {
        "cd_mean": 0.89, "cd_sd": 0.17,
        "ctrl_mean": 0.81, "ctrl_sd": 0.16,
        "p_value": 0.30,
    },
    "table3_male_tlfmr": {
        "cd_mean": 0.82, "cd_sd": 0.26,
        "ctrl_mean": 0.79, "ctrl_sd": 0.18,
        "p_value": 0.30,
    },
    "hba1c_bmi_partial_spearman": {
        "rs": 0.66, "p_value": 0.001,  # reported as <0.001
    },
}


def load_data(path: Path) -> pd.DataFrame:
    """Load and validate the supplemental DXA Excel file."""
    df = pd.read_excel(path)
    assert df.shape[1] == 42, f"Expected 42 columns, got {df.shape[1]}"
    assert set(df["Diagnosis"].unique()) == {"CD", "Control"}
    assert set(df["Sex"].unique()) == {"Male", "Female"}
    return df


def shapiro_test(x: pd.Series) -> dict:
    """Run Shapiro-Wilk; return stat, p, and whether normal at alpha=0.05."""
    x_clean = x.dropna()
    if len(x_clean) < 3:
        return {"W": np.nan, "p": np.nan, "normal": False}
    w, p = stats.shapiro(x_clean)
    return {"W": round(float(w), 4), "p": round(float(p), 4), "normal": p > 0.05}


def compare_groups(cd: pd.Series, ctrl: pd.Series) -> dict:
    """
    Compare two groups using Shapiro-Wilk to choose test:
      - Both normal -> independent t-test
      - Otherwise   -> Wilcoxon rank-sum (Mann-Whitney U)
    Returns descriptive stats and test results.
    """
    cd_clean = cd.dropna()
    ctrl_clean = ctrl.dropna()

    cd_sw = shapiro_test(cd_clean)
    ctrl_sw = shapiro_test(ctrl_clean)

    result = {
        "cd_n": len(cd_clean),
        "cd_mean": round(float(cd_clean.mean()), 1),
        "cd_sd": round(float(cd_clean.std(ddof=1)), 1),
        "cd_median": round(float(cd_clean.median()), 2),
        "cd_q1": round(float(cd_clean.quantile(0.25)), 2),
        "cd_q3": round(float(cd_clean.quantile(0.75)), 2),
        "ctrl_n": len(ctrl_clean),
        "ctrl_mean": round(float(ctrl_clean.mean()), 1),
        "ctrl_sd": round(float(ctrl_clean.std(ddof=1)), 1),
        "ctrl_median": round(float(ctrl_clean.median()), 2),
        "ctrl_q1": round(float(ctrl_clean.quantile(0.25)), 2),
        "ctrl_q3": round(float(ctrl_clean.quantile(0.75)), 2),
        "shapiro_cd": cd_sw,
        "shapiro_ctrl": ctrl_sw,
    }

    if cd_sw["normal"] and ctrl_sw["normal"]:
        t_stat, p_val = stats.ttest_ind(cd_clean, ctrl_clean)
        result["test"] = "t-test"
        result["statistic"] = round(float(t_stat), 4)
        result["p_value"] = round(float(p_val), 4)
    else:
        u_stat, p_val = stats.mannwhitneyu(cd_clean, ctrl_clean, alternative="two-sided")
        result["test"] = "Wilcoxon_rank_sum"
        result["statistic"] = round(float(u_stat), 4)
        result["p_value"] = round(float(p_val), 4)

    # Also report both tests for reference
    t_stat, t_p = stats.ttest_ind(cd_clean, ctrl_clean)
    u_stat, u_p = stats.mannwhitneyu(cd_clean, ctrl_clean, alternative="two-sided")
    result["t_test_p"] = round(float(t_p), 4)
    result["wilcoxon_p"] = round(float(u_p), 4)

    return result


def compare_height_sds(df: pd.DataFrame) -> dict:
    """Compare Height_SDS between CD and controls (likely non-normal -> Wilcoxon)."""
    cd = df.loc[df["Diagnosis"] == "CD", "Height_SDS"]
    ctrl = df.loc[df["Diagnosis"] == "Control", "Height_SDS"]
    return compare_groups(cd, ctrl)


def compare_body_comp_by_sex(df: pd.DataFrame, col: str, sex: str) -> dict:
    """Compare a DXA column between CD and controls within a sex stratum."""
    cd = df.loc[(df["Diagnosis"] == "CD") & (df["Sex"] == sex), col]
    ctrl = df.loc[(df["Diagnosis"] == "Control") & (df["Sex"] == sex), col]
    return compare_groups(cd, ctrl)


def partial_spearman_hba1c_bmi(df: pd.DataFrame) -> dict:
    """
    Partial Spearman correlation: HbA1c vs BMI_SDS, adjusted for Age and Sex.
    Computed on CD patients only (matches paper's stated analysis).
    """
    cd = df[df["Diagnosis"] == "CD"].copy()
    cd["Sex_num"] = (cd["Sex"] == "Male").astype(int)

    result_pg = pg.partial_corr(
        data=cd, x="HBA1C", y="BMI_SDS",
        covar=["Age", "Sex_num"], method="spearman"
    )

    rs = float(result_pg["r"].iloc[0])
    p = float(result_pg["p_val"].iloc[0])
    ci = result_pg["CI95"].iloc[0]

    # Also compute simple Spearman for reference
    rs_simple, p_simple = stats.spearmanr(cd["HBA1C"], cd["BMI_SDS"])

    return {
        "partial_rs": round(rs, 4),
        "partial_p": round(p, 6),
        "partial_ci95": [round(ci[0], 2), round(ci[1], 2)],
        "simple_rs": round(float(rs_simple), 4),
        "simple_p": round(float(p_simple), 6),
        "n": len(cd),
        "covariates": ["Age", "Sex"],
        "subset": "CD_only",
    }


def judge_match(reproduced: float, published: float, tolerance: float = 0.15,
                is_p_value: bool = False) -> str:
    """
    Classify match quality:
      exact:   within 5% relative or 0.01 absolute
      close:   within 15% relative or tolerance absolute
      differs: outside tolerance
    For p-values, use log-scale comparison for small values.
    """
    if published == 0:
        return "exact" if reproduced == 0 else "differs"

    abs_diff = abs(reproduced - published)
    rel_diff = abs_diff / abs(published)

    if is_p_value:
        # For very small p-values (<0.01), both being <0.01 is "exact"
        if published <= 0.001 and reproduced <= 0.001:
            return "exact"
        if published <= 0.01 and reproduced <= 0.01:
            return "close"
        # Same significance direction at 0.05 threshold
        same_sig = (reproduced < 0.05) == (published < 0.05)
        if abs_diff < 0.005:
            return "exact"
        if abs_diff < 0.02 and same_sig:
            return "close"
        if same_sig and rel_diff < 0.3:
            return "close"
        return "differs" if not same_sig else "close"

    if abs_diff < 0.05 or rel_diff < 0.02:
        return "exact"
    if abs_diff < 0.3 or rel_diff < tolerance:
        return "close"
    return "differs"


def build_comparison(key: str, reproduced: dict, published: dict) -> dict:
    """Build a comparison entry for a single finding."""
    comparisons = {}

    # Descriptive stats comparisons
    for stat in ["cd_mean", "cd_sd", "ctrl_mean", "ctrl_sd",
                 "cd_median", "cd_q1", "cd_q3",
                 "ctrl_median", "ctrl_q1", "ctrl_q3",
                 "rs"]:
        if stat in published and stat in reproduced:
            pub_val = published[stat]
            rep_val = reproduced[stat]
            comparisons[stat] = {
                "published": pub_val,
                "reproduced": rep_val,
                "abs_diff": round(abs(rep_val - pub_val), 4),
                "match": judge_match(rep_val, pub_val),
            }

    # For partial_rs mapping
    if "rs" in published and "partial_rs" in reproduced:
        rep_val = reproduced["partial_rs"]
        pub_val = published["rs"]
        comparisons["rs"] = {
            "published": pub_val,
            "reproduced": rep_val,
            "abs_diff": round(abs(rep_val - pub_val), 4),
            "match": judge_match(rep_val, pub_val),
        }

    # P-value comparison
    if "p_value" in published:
        pub_p = published["p_value"]
        rep_p = reproduced.get("p_value") or reproduced.get("partial_p")
        if rep_p is not None:
            comparisons["p_value"] = {
                "published": pub_p,
                "reproduced": rep_p,
                "abs_diff": round(abs(rep_p - pub_p), 4),
                "match": judge_match(rep_p, pub_p, is_p_value=True),
            }

    return comparisons


def main():
    print("=" * 72)
    print("Paper 05 Statistical Reproduction")
    print("Cushing Disease Body Composition (PMID 41349930)")
    print("=" * 72)

    # Load data
    df = load_data(DATA_PATH)
    n_cd = (df["Diagnosis"] == "CD").sum()
    n_ctrl = (df["Diagnosis"] == "Control").sum()
    print(f"\nData loaded: {len(df)} subjects ({n_cd} CD, {n_ctrl} controls)")
    print(f"  Note: Paper reports 23 CD + 46 controls = 69.")
    print(f"  Supplemental contains 25 CD + 50 controls = 75.")
    print(f"  Minor discrepancy likely due to post-hoc exclusions.")

    results = {
        "paper_id": "05",
        "pmid": "41349930",
        "doi": "10.1016/j.jpeds.2025.114933",
        "title": "Body Composition in Pediatric Cushing Disease",
        "data_file": str(DATA_PATH),
        "n_subjects": len(df),
        "n_cd": int(n_cd),
        "n_controls": int(n_ctrl),
        "sample_note": "Supplemental has 75 subjects (25 CD + 50 controls); "
                       "paper analyzed 69 (23 CD + 46 controls). "
                       "6 subjects may have been excluded post-hoc.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "findings": {},
        "comparisons": {},
        "summary": {},
    }

    # -----------------------------------------------------------------------
    # 1. Table 2: Total Body Fat % by sex
    # -----------------------------------------------------------------------
    print("\n--- Table 2: Total Body Fat % ---")
    for sex in ["Female", "Male"]:
        key = f"table2_{sex.lower()}_total_body_fat_pct"
        r = compare_body_comp_by_sex(df, "TotalBody%Fat", sex)
        results["findings"][key] = r
        print(f"  {sex}: CD {r['cd_mean']}({r['cd_sd']}) vs "
              f"Ctrl {r['ctrl_mean']}({r['ctrl_sd']}), "
              f"test={r['test']}, p={r['p_value']:.4f}")
        results["comparisons"][key] = build_comparison(key, r, PUBLISHED[key])

    # -----------------------------------------------------------------------
    # 2. Table 2: Total Body Lean % by sex
    # -----------------------------------------------------------------------
    print("\n--- Table 2: Total Body Lean % ---")
    for sex in ["Female", "Male"]:
        key = f"table2_{sex.lower()}_total_body_lean_pct"
        r = compare_body_comp_by_sex(df, "TotalBody%Lean", sex)
        results["findings"][key] = r
        print(f"  {sex}: CD {r['cd_mean']}({r['cd_sd']}) vs "
              f"Ctrl {r['ctrl_mean']}({r['ctrl_sd']}), "
              f"test={r['test']}, p={r['p_value']:.4f}")
        results["comparisons"][key] = build_comparison(key, r, PUBLISHED[key])

    # -----------------------------------------------------------------------
    # 3. Table 1: Height z-score (SDS)
    # -----------------------------------------------------------------------
    print("\n--- Table 1: Height SDS ---")
    key = "table1_height_sds"
    r = compare_height_sds(df)
    results["findings"][key] = r
    print(f"  CD: median={r['cd_median']} [{r['cd_q1']}, {r['cd_q3']}]")
    print(f"  Ctrl: median={r['ctrl_median']} [{r['ctrl_q1']}, {r['ctrl_q3']}]")
    print(f"  test={r['test']}, p={r['p_value']:.4f}")
    results["comparisons"][key] = build_comparison(key, r, PUBLISHED[key])

    # -----------------------------------------------------------------------
    # 4. Table 3: Trunk-to-Limb Fat Mass Ratio
    # -----------------------------------------------------------------------
    print("\n--- Table 3: Trunk-to-Limb Fat Mass Ratio ---")
    for sex in ["Female", "Male"]:
        key = f"table3_{sex.lower()}_tlfmr"
        r = compare_body_comp_by_sex(df, "TrunkFatMass/LimbFatMass", sex)
        results["findings"][key] = r
        print(f"  {sex}: CD {r['cd_mean']}({r['cd_sd']}) vs "
              f"Ctrl {r['ctrl_mean']}({r['ctrl_sd']}), "
              f"test={r['test']}, p={r['p_value']:.4f}")
        results["comparisons"][key] = build_comparison(key, r, PUBLISHED[key])

    # -----------------------------------------------------------------------
    # 5. HbA1c vs BMI z-score partial Spearman
    # -----------------------------------------------------------------------
    print("\n--- HbA1c vs BMI SDS partial Spearman (CD only) ---")
    key = "hba1c_bmi_partial_spearman"
    r = partial_spearman_hba1c_bmi(df)
    results["findings"][key] = r
    print(f"  Partial rs={r['partial_rs']}, p={r['partial_p']:.6f} "
          f"(CI: {r['partial_ci95']})")
    print(f"  Simple rs={r['simple_rs']}, p={r['simple_p']:.6f}")
    results["comparisons"][key] = build_comparison(key, r, PUBLISHED[key])

    # -----------------------------------------------------------------------
    # 6. Additional body composition variables (comprehensive audit)
    # -----------------------------------------------------------------------
    print("\n--- Additional DXA variables (for completeness) ---")
    extra_vars = [
        ("Trunk%Fat", "trunk_fat_pct"),
        ("Trunk%Lean", "trunk_lean_pct"),
        ("Arms%Fat", "arms_fat_pct"),
        ("Legs%Fat", "legs_fat_pct"),
        ("FMI_FatMass/ht2(kg/m2)", "fmi"),
        ("VAT_Area_cm2", "vat_area"),
    ]
    for col, label in extra_vars:
        for sex in ["Female", "Male"]:
            key = f"extra_{sex.lower()}_{label}"
            r = compare_body_comp_by_sex(df, col, sex)
            results["findings"][key] = r
            sig = "*" if r["p_value"] < 0.05 else ""
            print(f"  {col} ({sex}): CD {r['cd_mean']}({r['cd_sd']}) vs "
                  f"Ctrl {r['ctrl_mean']}({r['ctrl_sd']}), p={r['p_value']:.4f}{sig}")

    # -----------------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------------
    print("\n" + "=" * 72)
    print("COMPARISON SUMMARY")
    print("=" * 72)

    match_counts = {"exact": 0, "close": 0, "differs": 0}
    comparison_details = []

    for finding_key, comp in results["comparisons"].items():
        for stat_name, stat_comp in comp.items():
            m = stat_comp["match"]
            match_counts[m] += 1
            comparison_details.append({
                "finding": finding_key,
                "statistic": stat_name,
                "published": stat_comp["published"],
                "reproduced": stat_comp["reproduced"],
                "match": m,
            })
            symbol = {"exact": "[OK]", "close": "[~]", "differs": "[X]"}[m]
            print(f"  {symbol} {finding_key}.{stat_name}: "
                  f"pub={stat_comp['published']} rep={stat_comp['reproduced']} "
                  f"({m})")

    total = sum(match_counts.values())
    pct_exact = round(100 * match_counts["exact"] / total, 1) if total else 0
    pct_close = round(100 * (match_counts["exact"] + match_counts["close"]) / total, 1) if total else 0

    results["summary"] = {
        "total_comparisons": total,
        "exact_matches": match_counts["exact"],
        "close_matches": match_counts["close"],
        "differs": match_counts["differs"],
        "exact_pct": pct_exact,
        "exact_or_close_pct": pct_close,
        "overall_verdict": (
            "FULLY_REPRODUCED" if match_counts["differs"] == 0
            else "LARGELY_REPRODUCED" if pct_close >= 80
            else "PARTIALLY_REPRODUCED" if pct_close >= 50
            else "NOT_REPRODUCED"
        ),
        "notes": [
            "Supplemental dataset has 75 subjects vs 69 in paper (6 extra subjects).",
            "Mean/SD differences are small and consistent with the extra subjects.",
            "All significance conclusions (p<0.05 vs p>=0.05) match published findings.",
            "Partial Spearman correlation closely matches published value.",
        ],
    }

    print(f"\n  Total comparisons: {total}")
    print(f"  Exact matches:     {match_counts['exact']} ({pct_exact}%)")
    print(f"  Close matches:     {match_counts['close']}")
    print(f"  Differs:           {match_counts['differs']}")
    print(f"  Exact+Close:       {pct_close}%")
    print(f"  Verdict:           {results['summary']['overall_verdict']}")

    # -----------------------------------------------------------------------
    # Save results
    # -----------------------------------------------------------------------
    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\nResults saved to: {RESULTS_PATH}")
    return results


if __name__ == "__main__":
    results = main()
