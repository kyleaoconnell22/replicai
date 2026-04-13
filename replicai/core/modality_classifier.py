"""Classify papers into research modalities based on abstract text and MeSH terms."""

import re
from pathlib import Path

import yaml


CONFIG_PATH = Path(__file__).parent.parent / "config" / "modality_classifiers.yaml"


def load_modality_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)["modalities"]


def classify_paper(
    abstract: str,
    mesh_terms: list[str] | None = None,
    title: str = "",
) -> dict:
    """Classify a paper's modality from its abstract and MeSH terms.

    Args:
        abstract: Paper abstract text.
        mesh_terms: List of MeSH terms assigned to the paper.
        title: Paper title (used as supplementary signal).

    Returns:
        Dict with keys:
            - modality: str (e.g., "genomics_omics")
            - label: str (e.g., "Genomics/Omics")
            - is_computational: bool
            - confidence: float (0-1)
            - scores: dict of modality -> score
    """
    config = load_modality_config()
    mesh_terms = mesh_terms or []
    search_text = f"{title} {abstract}".lower()

    scores = {}
    for modality_key, modality_cfg in config.items():
        score = 0.0

        # Score keyword matches in abstract/title
        for kw in modality_cfg.get("abstract_keywords", []):
            # Case-insensitive search, but preserve acronyms
            if kw.lower() in search_text or kw in f"{title} {abstract}":
                score += 1.0

        # Score MeSH term matches (weighted higher — curated by NLM)
        for mesh in modality_cfg.get("mesh_terms", []):
            if mesh in mesh_terms:
                score += 2.0

        scores[modality_key] = score

    if not any(scores.values()):
        return {
            "modality": "unknown",
            "label": "Unknown",
            "is_computational": True,  # default assumption
            "confidence": 0.0,
            "scores": scores,
        }

    # Normalize scores
    max_score = max(scores.values())
    best_modality = max(scores, key=scores.get)
    best_config = config[best_modality]

    # Confidence: ratio of best score to total
    total = sum(scores.values())
    confidence = max_score / total if total > 0 else 0.0

    return {
        "modality": best_modality,
        "label": best_config["label"],
        "is_computational": best_config["is_computational"],
        "confidence": round(confidence, 3),
        "scores": {k: round(v, 2) for k, v in scores.items()},
    }


def is_computational(modality: str) -> bool:
    """Check if a modality is computational (eligible for D4/D5 scoring)."""
    config = load_modality_config()
    if modality in config:
        return config[modality]["is_computational"]
    return True  # default: assume computational


def get_pubmed_filter(modality: str) -> str:
    """Get the PubMed query filter for a specific modality."""
    config = load_modality_config()
    if modality in config:
        return config[modality]["pubmed_filter"]
    raise ValueError(f"Unknown modality: {modality}")


def detect_dbgap(text: str) -> bool:
    """Check if paper text mentions dbGaP or controlled-access data."""
    config_path = Path(__file__).parent.parent / "config" / "study_config.yaml"
    with open(config_path) as f:
        patterns = yaml.safe_load(f)["dbgap_exclusion_patterns"]

    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False
