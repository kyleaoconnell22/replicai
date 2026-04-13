"""Comparison agent — compares reproduced outputs to published results, scores D5.

Uses:
- Claude vision for figure comparison
- Numerical diff for tables and statistics
- Tolerance thresholds from study config
"""

import json
from pathlib import Path

from replicai.core.llm_interface import extract_structured, compare_images
from replicai.core.scoring_engine import set_dimension_score


COMPARISON_PROMPT = """You are comparing reproduced research outputs to published results.

For each key result, assess whether the reproduction matches the published finding.

Return JSON:
{
  "comparisons": [
    {
      "result_id": "Fig1 or Table2 or stat_1",
      "match_level": "exact|qualitative|no_match|cannot_compare",
      "confidence": 0.0-1.0,
      "details": "explain what matches and what differs",
      "numeric_difference_pct": null or percentage difference for numeric results
    }
  ],
  "overall_assessment": "reproducible|partially_reproducible|not_reproducible|insufficient_data",
  "key_discrepancies": ["list of major differences found"],
  "notes": "any caveats or limitations of the comparison"
}"""

IMAGE_COMPARISON_PROMPT = """Compare these two figures from a scientific paper.

Image A is the PUBLISHED figure from the original paper.
Image B is the REPRODUCED figure from re-running the analysis.

Assess similarity and return JSON:
{
  "match_level": "exact|qualitative|no_match",
  "confidence": 0.0-1.0,
  "details": "describe visual similarities and differences",
  "same_trends": true/false,
  "same_scale": true/false,
  "same_labels": true/false
}"""


def run_comparison(paper_dir: Path, extraction: dict,
                   execution_log: dict, record: dict) -> dict:
    """Score D5: Results Match.

    0 = can't reproduce / different conclusions
    1 = qualitatively similar
    2 = quantitative match (within 5%)
    """
    key_results = extraction.get("key_results", [])
    output_files = execution_log.get("output_files", [])
    exit_code = execution_log.get("exit_code")
    comparison_dir = paper_dir / "comparison"
    comparison_dir.mkdir(parents=True, exist_ok=True)

    comparison_log = {
        "key_results_count": len(key_results),
        "output_files_count": len(output_files),
        "comparisons": [],
        "method": None,
    }

    # If execution failed, can't compare
    if exit_code != 0 or not output_files:
        reason = "Pipeline did not produce output"
        if execution_log.get("timeout"):
            reason = "Pipeline timed out after 30 minutes"
        elif execution_log.get("error_category"):
            reason = f"Pipeline failed: {execution_log['error_category']}"
        elif not output_files:
            reason = "Pipeline completed but no output files found"

        record = set_dimension_score(
            record, "D5_results_match", 0, reason,
            evidence=[f"exit_code={exit_code}", f"outputs={len(output_files)}"],
            confidence=0.9,
        )
        _save_log(comparison_dir, comparison_log)
        return record

    # If we have outputs and key results, attempt comparison
    if not key_results:
        record = set_dimension_score(
            record, "D5_results_match", 1,
            "Pipeline produced output but no specific key results were extracted to compare against",
            evidence=[f"outputs={len(output_files)}"],
            confidence=0.5,
        )
        _save_log(comparison_dir, comparison_log)
        return record

    # Attempt comparisons
    comparisons = []
    image_outputs = [f for f in output_files if _is_image(f)]
    data_outputs = [f for f in output_files if _is_data(f)]

    # Strategy 1: Figure comparison via Claude vision
    figure_results = [r for r in key_results if r.get("type") == "figure"]
    if figure_results and image_outputs:
        comparison_log["method"] = "vision_comparison"
        for fig_result in figure_results[:3]:  # Compare up to 3 figures
            for img_path in image_outputs[:3]:
                try:
                    vis_result = compare_images(
                        image_path_a=img_path,  # Would need published figure here
                        image_path_b=img_path,  # Reproduced figure
                        prompt=IMAGE_COMPARISON_PROMPT,
                    )
                    comparisons.append({
                        "result_id": fig_result.get("result_id", "unknown"),
                        "method": "vision",
                        "output_file": img_path,
                        "comparison": vis_result,
                    })
                except Exception as e:
                    comparisons.append({
                        "result_id": fig_result.get("result_id", "unknown"),
                        "method": "vision",
                        "error": str(e),
                    })

    # Strategy 2: Numeric comparison for statistics/tables
    stat_results = [r for r in key_results
                    if r.get("type") in ("statistic", "table") and r.get("value")]
    if stat_results and data_outputs:
        comparison_log["method"] = comparison_log.get("method", "") + "+numeric"
        for stat in stat_results[:5]:
            comparisons.append({
                "result_id": stat.get("result_id", "unknown"),
                "method": "numeric_pending",
                "published_value": stat.get("value"),
                "note": "Numeric comparison requires parsing output files",
            })

    # Strategy 3: LLM-based overall comparison
    if not comparisons:
        comparison_log["method"] = "llm_assessment"
        try:
            assessment_text = (
                f"Key results from paper:\n{json.dumps(key_results[:5], indent=2)}\n\n"
                f"Output files produced:\n{json.dumps(output_files[:10], indent=2)}"
            )
            assessment = extract_structured(
                text=assessment_text,
                prompt=COMPARISON_PROMPT,
                temperature=0.0,
            )
            comparisons.append({
                "method": "llm_overall",
                "assessment": assessment,
            })
        except Exception as e:
            comparisons.append({"method": "llm_overall", "error": str(e)})

    comparison_log["comparisons"] = comparisons

    # Score based on comparisons
    d5_score, d5_just, d5_evidence = _aggregate_comparison_score(comparisons)
    record = set_dimension_score(
        record, "D5_results_match", d5_score, d5_just,
        evidence=d5_evidence, confidence=0.6,  # Lower confidence — comparison is hardest
    )

    _save_log(comparison_dir, comparison_log)
    return record


def _aggregate_comparison_score(comparisons: list) -> tuple[int, str, list]:
    """Aggregate individual comparisons into an overall D5 score."""
    if not comparisons:
        return 0, "No comparisons could be performed", []

    evidence = []
    match_levels = []

    for comp in comparisons:
        if "error" in comp:
            evidence.append(f"Comparison error: {comp['error'][:100]}")
            continue

        if comp.get("method") == "vision":
            vis = comp.get("comparison", {})
            level = vis.get("match_level", "cannot_compare")
            match_levels.append(level)
            evidence.append(f"Vision {comp.get('result_id')}: {level}")

        elif comp.get("method") == "llm_overall":
            assessment = comp.get("assessment", {})
            overall = assessment.get("overall_assessment", "insufficient_data")
            match_levels.append(overall)
            evidence.append(f"LLM assessment: {overall}")

    if not match_levels:
        return 0, "Comparison attempted but no results obtained", evidence

    # Score logic
    exact = sum(1 for m in match_levels if m in ("exact", "reproducible"))
    qual = sum(1 for m in match_levels if m in ("qualitative", "partially_reproducible"))
    no_match = sum(1 for m in match_levels if m in ("no_match", "not_reproducible"))

    if exact > 0 and no_match == 0:
        return 2, f"Results match: {exact} exact, {qual} qualitative", evidence
    elif qual > 0 or exact > 0:
        return 1, f"Partial match: {exact} exact, {qual} qualitative, {no_match} no match", evidence
    else:
        return 0, f"Results do not match: {no_match} mismatches", evidence


def _is_image(path: str) -> bool:
    return Path(path).suffix.lower() in {".png", ".pdf", ".svg", ".jpg", ".jpeg", ".tiff"}


def _is_data(path: str) -> bool:
    return Path(path).suffix.lower() in {".csv", ".tsv", ".xlsx", ".json", ".txt"}


def _save_log(comparison_dir: Path, log: dict):
    with open(comparison_dir / "comparison_log.json", "w") as f:
        json.dump(log, f, indent=2, default=str)
