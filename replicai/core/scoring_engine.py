"""Scoring engine — applies the D1-D5 rubric and produces scores.json for each paper."""

import json
from datetime import datetime, timezone
from pathlib import Path

import yaml


RUBRIC_PATH = Path(__file__).parent.parent / "config" / "scoring_rubric.yaml"


def load_rubric() -> dict:
    with open(RUBRIC_PATH) as f:
        return yaml.safe_load(f)


def create_score_record(
    pmid: str,
    doi: str,
    modality: str,
    funding_type: str,
    is_computational: bool,
) -> dict:
    """Create an empty score record for a paper.

    Args:
        pmid: PubMed ID.
        doi: Digital Object Identifier.
        modality: Classified modality (e.g., "genomics_omics").
        funding_type: "intramural" or "extramural".
        is_computational: Whether the paper is computational (eligible for D4/D5).

    Returns:
        Score record dict with empty dimension scores.
    """
    rubric = load_rubric()
    dimensions = {}

    for dim_key, dim_cfg in rubric["dimensions"].items():
        applies = dim_cfg["applies_to"]
        paper_type = "computational" if is_computational else "wet_lab"

        if paper_type not in applies:
            dimensions[dim_key] = {
                "score": None,
                "max_score": dim_cfg["max_score"],
                "applicable": False,
                "justification": "N/A for wet-lab papers",
                "evidence": [],
                "agent_confidence": None,
            }
        else:
            dimensions[dim_key] = {
                "score": None,
                "max_score": dim_cfg["max_score"],
                "applicable": True,
                "justification": "",
                "evidence": [],
                "agent_confidence": None,
            }

    return {
        "pmid": pmid,
        "doi": doi,
        "modality": modality,
        "funding_type": funding_type,
        "is_computational": is_computational,
        "dimensions": dimensions,
        "total_score": None,
        "max_possible_score": None,
        "reproducibility_percentage": None,
        "audit_timestamp": None,
        "audit_duration_minutes": None,
        "human_override": False,
        "notes": "",
    }


def set_dimension_score(
    record: dict,
    dimension: str,
    score: int,
    justification: str,
    evidence: list[str] | None = None,
    confidence: float | None = None,
) -> dict:
    """Set the score for a specific dimension.

    Args:
        record: The score record to update.
        dimension: Dimension key (e.g., "D1_data_findable").
        score: Score value (0, 1, or 2).
        justification: Why this score was assigned.
        evidence: Supporting evidence (URLs, file paths, etc.).
        confidence: Agent's confidence in this score (0-1).

    Returns:
        Updated score record.
    """
    if dimension not in record["dimensions"]:
        raise ValueError(f"Unknown dimension: {dimension}")

    dim = record["dimensions"][dimension]
    if not dim["applicable"]:
        raise ValueError(f"Dimension {dimension} is N/A for this paper type")

    if score not in (0, 1, 2):
        raise ValueError(f"Score must be 0, 1, or 2. Got: {score}")

    dim["score"] = score
    dim["justification"] = justification
    dim["evidence"] = evidence or []
    dim["agent_confidence"] = confidence

    return record


def finalize_scores(record: dict, duration_minutes: float | None = None) -> dict:
    """Calculate totals and finalize the score record.

    Args:
        record: Score record with all applicable dimensions scored.
        duration_minutes: How long the audit took.

    Returns:
        Finalized score record with totals.
    """
    applicable_dims = {
        k: v for k, v in record["dimensions"].items() if v["applicable"]
    }

    # Check all applicable dimensions are scored
    unscored = [k for k, v in applicable_dims.items() if v["score"] is None]
    if unscored:
        raise ValueError(f"Unscored applicable dimensions: {unscored}")

    total = sum(v["score"] for v in applicable_dims.values())
    max_possible = sum(v["max_score"] for v in applicable_dims.values())

    record["total_score"] = total
    record["max_possible_score"] = max_possible
    record["reproducibility_percentage"] = round(
        (total / max_possible * 100) if max_possible > 0 else 0.0, 1
    )
    record["audit_timestamp"] = datetime.now(timezone.utc).isoformat()
    record["audit_duration_minutes"] = duration_minutes

    return record


def save_scores(record: dict, paper_dir: Path):
    """Save the score record to a paper's directory."""
    paper_dir.mkdir(parents=True, exist_ok=True)
    output_path = paper_dir / "scores.json"
    with open(output_path, "w") as f:
        json.dump(record, f, indent=2)


def load_scores(paper_dir: Path) -> dict:
    """Load a paper's score record."""
    with open(paper_dir / "scores.json") as f:
        return json.load(f)


def get_rubric_criteria(dimension: str, score: int) -> list[str]:
    """Get the criteria text for a specific dimension and score level."""
    rubric = load_rubric()
    if dimension not in rubric["dimensions"]:
        raise ValueError(f"Unknown dimension: {dimension}")
    dim = rubric["dimensions"][dimension]
    if score not in dim["levels"]:
        raise ValueError(f"Invalid score {score} for {dimension}")
    return dim["levels"][score]["criteria"]
