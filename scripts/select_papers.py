#!/usr/bin/env python3
"""Paper selection pipeline for the NIH Reproducibility Study.

Selects 10 papers: 5 intramural + 5 extramural NIH-funded, across 5 modalities.
Uses PubMed search, modality classification, dbGaP filtering, and randomized sampling.

Usage:
    python scripts/select_papers.py [--seed 42] [--dry-run]

This script is designed to be run interactively — it outputs candidates for
human review before finalizing the selection.
"""

import argparse
import json
import random
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import yaml
from src.paper_parser import (
    PaperCandidate, parse_pubmed_metadata, detect_funding_type,
    score_data_availability, detect_dbgap_references,
)
from src.modality_classifier import classify_paper


def load_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "study_config.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_modality_config() -> dict:
    config_path = Path(__file__).parent.parent / "config" / "modality_classifiers.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)["modalities"]


def build_query(funding_query: str, modality_filter: str, config: dict) -> str:
    """Build a complete PubMed query for a (funding_type, modality) cell."""
    date_range = f"{config['pubmed']['date_from']}:{config['pubmed']['date_to']}[pdat]"
    boost = config["pubmed"]["data_availability_boost"]
    return f"{funding_query} AND {modality_filter} AND {date_range} AND {boost}"


def search_pubmed(query: str, max_results: int = 50) -> list[str]:
    """Search PubMed and return PMIDs.

    NOTE: This function is a stub. In production, it calls the PubMed MCP tool.
    For initial development, it prints the query for manual execution.
    """
    print(f"\n{'='*80}")
    print(f"PUBMED QUERY:")
    print(f"  {query}")
    print(f"  max_results={max_results}")
    print(f"{'='*80}")
    # In production, this would call:
    #   mcp__plugin_bio-research_pubmed__search_articles(query=query, max_results=max_results)
    # and return the pmids list.
    return []


def get_article_metadata(pmids: list[str]) -> list[dict]:
    """Fetch detailed metadata for a list of PMIDs.

    NOTE: Stub — calls PubMed MCP get_article_metadata in production.
    """
    print(f"\nFetching metadata for {len(pmids)} articles...")
    # In production:
    #   mcp__plugin_bio-research_pubmed__get_article_metadata(pmids=pmids)
    return []


def process_candidates(articles: list[dict], funding_type: str) -> list[PaperCandidate]:
    """Convert raw PubMed articles into scored, classified candidates."""
    candidates = []

    for article in articles:
        candidate = parse_pubmed_metadata(article)
        candidate.funding_type = funding_type

        # Classify modality
        classification = classify_paper(
            abstract=candidate.abstract,
            mesh_terms=candidate.mesh_terms,
            title=candidate.title,
        )
        candidate.modality = classification["modality"]
        candidate.modality_label = classification["label"]
        candidate.is_computational = classification["is_computational"]
        candidate.modality_confidence = classification["confidence"]

        # Check for dbGaP references
        full_text = f"{candidate.title} {candidate.abstract}"
        candidate.has_dbgap_reference = detect_dbgap_references(full_text)

        # Score data availability
        score_data_availability(candidate)

        # Skip dbGaP papers
        if candidate.has_dbgap_reference:
            candidate.selection_reason = "EXCLUDED: dbGaP reference detected"
            continue

        # Skip papers without PMC full text (if configured)
        if not candidate.pmc_id:
            candidate.selection_reason = "EXCLUDED: no PMC full text"
            continue

        candidates.append(candidate)

    return candidates


def select_papers(
    candidates: list[PaperCandidate],
    seed: int = 42,
    papers_per_cell: int = 1,
    alternates_per_cell: int = 1,
) -> tuple[list[PaperCandidate], list[PaperCandidate]]:
    """Select papers using stratified random sampling.

    Stratifies by (modality, funding_type). Within each cell, ranks by
    data_availability_score and randomly samples from the top candidates.

    Returns:
        Tuple of (selected, alternates).
    """
    rng = random.Random(seed)

    # Group by (modality, funding_type)
    cells: dict[tuple[str, str], list[PaperCandidate]] = {}
    for c in candidates:
        key = (c.modality, c.funding_type)
        cells.setdefault(key, []).append(c)

    selected = []
    alternates = []

    # Target cells: 5 modalities x 2 funding types
    modalities = ["genomics_omics", "imaging", "clinical_ehr", "epidemiology", "wet_lab"]
    funding_types = ["intramural", "extramural"]

    for modality in modalities:
        for funding_type in funding_types:
            key = (modality, funding_type)
            pool = cells.get(key, [])

            if not pool:
                print(f"  WARNING: No candidates for {modality} x {funding_type}")
                continue

            # Sort by data availability score (descending)
            pool.sort(key=lambda c: c.data_availability_score, reverse=True)

            # Take top candidates (top 50%) and randomly sample
            top_n = max(len(pool) // 2, papers_per_cell + alternates_per_cell)
            top_pool = pool[:top_n]
            rng.shuffle(top_pool)

            for i, candidate in enumerate(top_pool):
                if i < papers_per_cell:
                    candidate.selected = True
                    candidate.selection_reason = f"Selected for {modality} x {funding_type}"
                    selected.append(candidate)
                elif i < papers_per_cell + alternates_per_cell:
                    candidate.selection_reason = f"Alternate for {modality} x {funding_type}"
                    alternates.append(candidate)

    return selected, alternates


def save_selection(
    selected: list[PaperCandidate],
    alternates: list[PaperCandidate],
    output_dir: Path,
):
    """Save selection results to the papers/ directory."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save individual paper metadata
    for i, paper in enumerate(selected, 1):
        paper_dir = output_dir / f"paper_{i:02d}"
        paper_dir.mkdir(parents=True, exist_ok=True)
        with open(paper_dir / "metadata.json", "w") as f:
            json.dump(paper.to_dict(), f, indent=2)

    # Save full selection log
    log = {
        "selection_timestamp": __import__("datetime").datetime.now().isoformat(),
        "seed": 42,
        "selected": [p.to_dict() for p in selected],
        "alternates": [p.to_dict() for p in alternates],
    }
    with open(output_dir / "selection_log.json", "w") as f:
        json.dump(log, f, indent=2)


def print_selection_summary(
    selected: list[PaperCandidate],
    alternates: list[PaperCandidate],
):
    """Print a human-readable summary of the selection."""
    print("\n" + "=" * 80)
    print("PAPER SELECTION SUMMARY")
    print("=" * 80)

    print(f"\nSelected: {len(selected)} papers")
    print(f"Alternates: {len(alternates)} papers")

    print("\n--- SELECTED ---")
    for i, p in enumerate(selected, 1):
        print(f"\n  Paper {i:02d}: PMID {p.pmid}")
        print(f"    Title: {p.title[:80]}...")
        print(f"    Journal: {p.journal}")
        print(f"    Modality: {p.modality_label} ({p.modality})")
        print(f"    Funding: {p.funding_type}")
        print(f"    Data repos: {', '.join(p.data_repo_mentions) or 'none detected'}")
        print(f"    Code repos: {', '.join(p.code_repo_mentions) or 'none detected'}")
        print(f"    PMC: {p.pmc_id or 'N/A'}")
        print(f"    DA score: {p.data_availability_score}")

    if alternates:
        print("\n--- ALTERNATES ---")
        for p in alternates:
            print(f"  PMID {p.pmid}: {p.modality_label} x {p.funding_type} "
                  f"(DA score: {p.data_availability_score})")

    # Coverage check
    print("\n--- COVERAGE ---")
    modalities_covered = set(p.modality for p in selected)
    funding_covered = set(p.funding_type for p in selected)
    print(f"  Modalities: {modalities_covered}")
    print(f"  Funding types: {funding_covered}")
    print(f"  Intramural: {sum(1 for p in selected if p.funding_type == 'intramural')}")
    print(f"  Extramural: {sum(1 for p in selected if p.funding_type == 'extramural')}")
    print(f"  Computational: {sum(1 for p in selected if p.is_computational)}")
    print(f"  Wet-lab: {sum(1 for p in selected if not p.is_computational)}")


def main():
    parser = argparse.ArgumentParser(description="Select papers for NIH Reproducibility Study")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--dry-run", action="store_true", help="Print queries without executing")
    parser.add_argument("--from-json", type=str, help="Load candidates from a JSON file instead of PubMed")
    args = parser.parse_args()

    config = load_config()
    modality_config = load_modality_config()

    print("NIH Reproducibility Study — Paper Selection Pipeline")
    print(f"  Seed: {args.seed}")
    print(f"  Date range: {config['pubmed']['date_from']} to {config['pubmed']['date_to']}")
    print(f"  Target: 5 intramural + 5 extramural across 5 modalities")

    if args.from_json:
        # Load pre-fetched candidates
        with open(args.from_json) as f:
            data = json.load(f)
        all_candidates = [PaperCandidate(**c) for c in data]
        print(f"\nLoaded {len(all_candidates)} candidates from {args.from_json}")
    else:
        # Build and run queries
        all_candidates = []

        funding_queries = {
            "intramural": config["pubmed"]["intramural_query"],
            "extramural": config["pubmed"]["extramural_query"],
        }

        for funding_type, funding_query in funding_queries.items():
            for modality_key, mod_cfg in modality_config.items():
                query = build_query(funding_query, mod_cfg["pubmed_filter"], config)

                if args.dry_run:
                    print(f"\n[DRY RUN] {modality_key} x {funding_type}:")
                    print(f"  Query: {query}")
                    continue

                pmids = search_pubmed(query, max_results=config["selection"]["max_candidates_per_query"])
                if pmids:
                    articles = get_article_metadata(pmids)
                    candidates = process_candidates(articles, funding_type)
                    all_candidates.extend(candidates)
                    print(f"  {modality_key} x {funding_type}: "
                          f"{len(candidates)} viable candidates from {len(pmids)} results")

        if args.dry_run:
            print("\n[DRY RUN] No papers selected. Run without --dry-run to execute queries.")
            return

    if not all_candidates:
        print("\nNo candidates found. Run with --dry-run to see queries, "
              "or provide candidates via --from-json.")
        return

    # Select papers
    selected, alternates = select_papers(
        all_candidates,
        seed=args.seed,
        papers_per_cell=config["selection"]["papers_per_cell"],
        alternates_per_cell=config["selection"]["alternates_per_cell"],
    )

    # Print summary for human review
    print_selection_summary(selected, alternates)

    # Save results
    papers_dir = Path(__file__).parent.parent / "papers"
    save_selection(selected, alternates, papers_dir)
    print(f"\nSelection saved to {papers_dir}/")
    print("\nREVIEW THE SELECTION ABOVE before proceeding to the audit phase.")


if __name__ == "__main__":
    main()
