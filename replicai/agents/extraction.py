"""Extraction agent — parses paper full text to extract structured reproducibility info.

Uses Claude API to extract:
- Data references (repositories, accession numbers, URLs)
- Code references (GitHub URLs, software versions)
- Key results (figures, tables, statistics to verify)
- Methods summary (computational pipeline description)
- Environment specs (OS, language versions, packages)
"""

import json
import re
from pathlib import Path

import httpx

from replicai.core.llm_interface import extract_structured
from replicai.core.data_accessor import detect_repositories


EXTRACTION_PROMPT = """You are analyzing a biomedical research paper for a reproducibility audit.
Extract the following structured information from the paper text. Return ONLY valid JSON.

{
  "data_references": [
    {
      "repo_type": "GEO|SRA|Zenodo|Figshare|Dryad|GitHub|TCIA|OpenNeuro|PhysioNet|ClinicalTrials.gov|other",
      "accession_id": "e.g. GSE123456, SRP123456, NCT12345678",
      "url": "full URL if provided",
      "description": "what this data contains",
      "is_primary": true/false  // is this the main dataset of the study?
    }
  ],
  "code_references": [
    {
      "repo_type": "GitHub|GitLab|Bitbucket|CRAN|PyPI|Zenodo|other",
      "url": "full URL",
      "language": "Python|R|MATLAB|Stata|SAS|other",
      "version": "version if mentioned",
      "description": "what the code does"
    }
  ],
  "key_results": [
    {
      "result_id": "Fig1|Table2|stat_1|etc",
      "type": "figure|table|statistic|claim",
      "description": "brief description of the result",
      "value": "specific numeric value, p-value, OR, HR, etc. if available",
      "is_primary": true/false  // is this the main finding?
    }
  ],
  "methods_summary": {
    "study_design": "e.g. retrospective cohort, RCT, cross-sectional, in vitro",
    "sample_size": "N if mentioned",
    "analysis_pipeline": "step-by-step description of the computational/analytical pipeline",
    "statistical_methods": ["list of statistical methods used"],
    "software_tools": ["list of software packages/tools mentioned with versions"]
  },
  "environment_specs": {
    "operating_system": "if mentioned",
    "programming_languages": ["with versions if given"],
    "key_packages": ["name==version pairs"],
    "containerization": "Docker|Singularity|none mentioned",
    "workflow_manager": "Nextflow|Snakemake|CWL|none mentioned"
  },
  "data_availability_statement": "exact text of the data availability statement, or null if none",
  "code_availability_statement": "exact text of the code availability statement, or null if none"
}

Be thorough — extract EVERY data reference, code link, and repository mention.
If something is not found, use null or empty arrays. Do NOT make up information."""


def fetch_pmc_text(pmc_id: str) -> str | None:
    """Fetch full text from PMC via the NCBI E-utilities API.

    Returns plain text of the article, or None if unavailable.
    """
    if not pmc_id:
        return None

    # Strip "PMC" prefix if present
    pmc_num = pmc_id.replace("PMC", "")
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    params = {
        "db": "pmc",
        "id": pmc_num,
        "rettype": "xml",
        "retmode": "text",
    }

    try:
        with httpx.Client(timeout=30) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                return resp.text
    except Exception as e:
        print(f"    WARNING: Could not fetch PMC text: {e}")

    return None


def extract_text_from_pmc_xml(xml_text: str) -> str:
    """Extract readable text from PMC XML, focusing on key sections."""
    # Simple extraction — pull text from body, abstract, and back matter
    import re

    # Remove XML tags but keep content
    text = re.sub(r'<[^>]+>', ' ', xml_text)
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    # Truncate to ~80K chars to stay within Claude context limits
    if len(text) > 80000:
        text = text[:80000] + "\n[TRUNCATED]"

    return text


def fetch_abstract_from_pubmed(pmid: str) -> str | None:
    """Fallback: fetch abstract if full text unavailable."""
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    params = {
        "db": "pubmed",
        "id": pmid,
        "rettype": "abstract",
        "retmode": "text",
    }

    try:
        with httpx.Client(timeout=15) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                return resp.text
    except Exception:
        pass
    return None


def run_extraction(paper_dir: Path, metadata: dict) -> dict:
    """Run the full extraction pipeline for one paper.

    1. Fetch full text from PMC (or abstract as fallback)
    2. Use regex to detect repository references
    3. Send to Claude for structured extraction
    4. Merge regex + LLM results
    5. Save extraction.json

    Returns the extraction dict.
    """
    pmid = metadata.get("pmid", "")
    pmc_id = metadata.get("pmc_id") or metadata.get("pmc", "")
    title = metadata.get("title", "")

    print(f"    Fetching paper text (PMC: {pmc_id}, PMID: {pmid})...")

    # Try PMC full text first
    paper_text = None
    text_source = "none"

    if pmc_id:
        xml = fetch_pmc_text(pmc_id)
        if xml:
            paper_text = extract_text_from_pmc_xml(xml)
            text_source = "pmc_fulltext"
            print(f"    Got PMC full text ({len(paper_text)} chars)")

    # Fallback to abstract
    if not paper_text:
        abstract = metadata.get("abstract") or fetch_abstract_from_pubmed(pmid)
        if abstract:
            paper_text = f"Title: {title}\n\nAbstract: {abstract}"
            text_source = "abstract_only"
            print(f"    Fallback to abstract ({len(paper_text)} chars)")

    if not paper_text:
        print(f"    ERROR: No text available for PMID {pmid}")
        return _empty_extraction(text_source="unavailable")

    # Step 1: Regex-based repository detection
    regex_repos = detect_repositories(paper_text)
    print(f"    Regex detected {len(regex_repos)} repository references")

    # Step 2: Claude-based structured extraction
    print(f"    Sending to Claude for structured extraction...")
    try:
        llm_extraction = extract_structured(
            text=paper_text,
            prompt=EXTRACTION_PROMPT,
            temperature=0.0,
        )
    except Exception as e:
        print(f"    WARNING: Claude extraction failed: {e}")
        llm_extraction = {}

    # Step 3: Merge regex + LLM results
    extraction = _merge_extractions(llm_extraction, regex_repos, text_source, paper_text)

    # Step 4: Save
    output_path = paper_dir / "extraction.json"
    with open(output_path, "w") as f:
        json.dump(extraction, f, indent=2)

    print(f"    Extraction saved: {len(extraction.get('data_references', []))} data refs, "
          f"{len(extraction.get('code_references', []))} code refs, "
          f"{len(extraction.get('key_results', []))} key results")

    return extraction


def _merge_extractions(llm: dict, regex_repos: list, text_source: str, paper_text: str) -> dict:
    """Merge LLM extraction with regex-detected repos."""
    extraction = {
        "data_references": llm.get("data_references", []),
        "code_references": llm.get("code_references", []),
        "key_results": llm.get("key_results", []),
        "methods_summary": llm.get("methods_summary", {}),
        "environment_specs": llm.get("environment_specs", {}),
        "data_availability_statement": llm.get("data_availability_statement"),
        "code_availability_statement": llm.get("code_availability_statement"),
        "text_source": text_source,
        "text_length": len(paper_text),
        "raw_text_available": text_source == "pmc_fulltext",
    }

    # Add regex-detected repos that LLM missed
    llm_accessions = {
        (r.get("accession_id") or "").lower()
        for r in extraction["data_references"]
    }
    llm_urls = {
        (r.get("url") or "").lower()
        for r in extraction["data_references"] + extraction["code_references"]
    }

    for repo in regex_repos:
        acc = repo.get("accession", "").lower()
        url = (repo.get("url") or "").lower()
        if acc not in llm_accessions and url not in llm_urls:
            entry = {
                "repo_type": repo["repo"],
                "accession_id": repo["accession"],
                "url": repo.get("url") or (f"https://{repo['accession']}" if "github.com" in acc else None),
                "description": f"Detected by regex ({repo['repo']})",
                "is_primary": False,
                "source": "regex",
            }
            # Route GitHub refs to code_references, everything else to data_references
            if repo["repo"] == "github":
                entry["language"] = "unknown"
                entry["version"] = None
                extraction["code_references"].append(entry)
            else:
                extraction["data_references"].append(entry)

    return extraction


def _empty_extraction(text_source: str = "none") -> dict:
    """Return an empty extraction structure."""
    return {
        "data_references": [],
        "code_references": [],
        "key_results": [],
        "methods_summary": {},
        "environment_specs": {},
        "data_availability_statement": None,
        "code_availability_statement": None,
        "text_source": text_source,
        "text_length": 0,
        "raw_text_available": False,
    }
