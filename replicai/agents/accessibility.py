"""Accessibility agent — tests data/code accessibility and scores D1, D2, D3.

For each reference found by the extraction agent:
- D1: Does the link resolve? Is the accession valid?
- D2: Can the data actually be downloaded?
- D3: Is the code complete and runnable?
"""

import json
import re
from dataclasses import asdict
from pathlib import Path

from replicai.core.data_accessor import check_url_accessible, download_by_repo, detect_repositories
from replicai.core.scoring_engine import set_dimension_score


def run_accessibility(paper_dir: Path, extraction: dict, record: dict) -> dict:
    """Score D1 (findable), D2 (accessible), D3 (code/methods available).

    Args:
        paper_dir: Path to paper directory.
        extraction: Output from extraction agent.
        record: Score record to update.

    Returns:
        Updated score record.
    """
    data_refs = extraction.get("data_references", [])
    code_refs = extraction.get("code_references", [])
    das = extraction.get("data_availability_statement")
    cas = extraction.get("code_availability_statement")

    accessibility_log = {
        "url_checks": [],
        "download_attempts": [],
        "code_checks": [],
    }

    # ── D1: Data Findable ──────────────────────────────────────────────
    d1_score, d1_just, d1_evidence = _score_d1(data_refs, das)
    record = set_dimension_score(
        record, "D1_data_findable", d1_score, d1_just,
        evidence=d1_evidence, confidence=0.85,
    )

    # ── D2: Data Accessible ────────────────────────────────────────────
    d2_score, d2_just, d2_evidence, dl_results = _score_d2(
        data_refs, paper_dir / "data"
    )
    record = set_dimension_score(
        record, "D2_data_accessible", d2_score, d2_just,
        evidence=d2_evidence, confidence=0.80,
    )
    accessibility_log["download_attempts"] = dl_results

    # ── D3: Code/Methods Available ─────────────────────────────────────
    # Also clone any GitHub repos into data/ so D4/D5 can use them
    is_computational = record.get("is_computational", True)
    d3_score, d3_just, d3_evidence = _score_d3(
        code_refs, cas, extraction.get("methods_summary", {}),
        is_computational, paper_dir / "data",
    )
    record = set_dimension_score(
        record, "D3_code_methods_available", d3_score, d3_just,
        evidence=d3_evidence, confidence=0.80,
    )

    # Save accessibility log
    with open(paper_dir / "accessibility_log.json", "w") as f:
        json.dump(accessibility_log, f, indent=2, default=str)

    return record


def _score_d1(data_refs: list, das: str | None) -> tuple[int, str, list]:
    """Score D1: Data Findable.

    0 = no data mention
    1 = mentioned but broken/unclear
    2 = clear working links/accessions
    """
    if not data_refs and not das:
        return 0, "No data references or data availability statement found in paper", []

    evidence = []

    # Check if references have valid-looking accessions/URLs
    valid_refs = []
    broken_refs = []

    for ref in data_refs:
        acc = ref.get("accession_id", "")
        url = ref.get("url", "")
        repo = ref.get("repo_type", "unknown")

        if url:
            accessible, status, err = check_url_accessible(url)
            if accessible:
                valid_refs.append(f"{repo}: {acc or url} (HTTP {status})")
                evidence.append(f"VALID: {url}")
            else:
                broken_refs.append(f"{repo}: {acc or url} (HTTP {status}, {err})")
                evidence.append(f"BROKEN: {url} → {err}")
        elif acc:
            # Accession without URL — check format validity
            if _valid_accession_format(acc, repo):
                valid_refs.append(f"{repo}: {acc} (format valid, URL not tested)")
                evidence.append(f"ACCESSION: {acc} ({repo})")
            else:
                broken_refs.append(f"{repo}: {acc} (invalid format)")
                evidence.append(f"INVALID_FORMAT: {acc}")

    if valid_refs and not broken_refs:
        return 2, f"All {len(valid_refs)} data references valid and accessible", evidence
    elif valid_refs:
        return 1, (f"{len(valid_refs)} valid refs, {len(broken_refs)} broken. "
                    f"Broken: {'; '.join(broken_refs[:3])}"), evidence
    elif das:
        return 1, f"Data availability statement exists but no verifiable links: '{das[:200]}'", evidence
    else:
        return 0, "Data references found but none could be verified", evidence


def _score_d2(data_refs: list, data_dir: Path) -> tuple[int, str, list, list]:
    """Score D2: Data Accessible.

    0 = can't download
    1 = partial/requires registration
    2 = fully downloadable
    """
    if not data_refs:
        return 0, "No data references to download", [], []

    data_dir.mkdir(parents=True, exist_ok=True)
    dl_results = []
    successes = 0
    partial = 0
    failures = 0

    for ref in data_refs:
        repo = ref.get("repo_type", "unknown")
        acc = ref.get("accession_id", "") or ref.get("url", "")

        if not acc:
            continue

        # Attempt download (with size limits — don't download huge datasets)
        result = download_by_repo(repo.lower(), acc, data_dir / repo)
        dl_results.append({
            "repo": repo,
            "accession": acc,
            "success": result.success,
            "file_count": result.file_count,
            "size_bytes": result.total_size_bytes,
            "error": result.error,
            "requires_auth": result.requires_auth,
        })

        if result.success:
            successes += 1
        elif result.requires_auth:
            partial += 1
        else:
            failures += 1

    total = successes + partial + failures
    evidence = [f"{r['repo']}:{r['accession']} → {'OK' if r['success'] else r['error']}"
                for r in dl_results[:10]]

    if successes == total and total > 0:
        return 2, f"All {successes} datasets fully downloadable", evidence, dl_results
    elif successes > 0 or partial > 0:
        return 1, (f"{successes} downloaded, {partial} require auth, "
                    f"{failures} failed out of {total}"), evidence, dl_results
    else:
        return 0, f"Could not download any of {total} datasets", evidence, dl_results


def _score_d3(code_refs: list, cas: str | None, methods: dict,
              is_computational: bool, data_dir: Path | None = None) -> tuple[int, str, list]:
    """Score D3: Code/Methods Available.

    For computational papers: assess code completeness and clone repos.
    For wet-lab papers: assess protocol detail level.

    0 = no code/protocol
    1 = partial
    2 = complete
    """
    evidence = []

    if is_computational:
        return _score_d3_computational(code_refs, cas, methods, evidence, data_dir)
    else:
        return _score_d3_wet_lab(methods, evidence)


def _score_d3_computational(code_refs: list, cas: str | None,
                            methods: dict, evidence: list,
                            data_dir: Path | None = None) -> tuple[int, str, list]:
    """Score D3 for computational papers. Also clones repos for D4/D5."""
    if not code_refs and not cas:
        return 0, "No code repository or code availability statement found", evidence

    has_github = any("github" in (r.get("url", "") or "").lower() for r in code_refs)
    has_readme = False
    has_requirements = False
    cloned = False

    for ref in code_refs:
        url = ref.get("url") or ""
        if url and "github.com" in url:
            evidence.append(f"GitHub: {url}")
            accessible, status, _ = check_url_accessible(url)
            if accessible:
                # Clone the repo for D4/D5 use
                if data_dir and not cloned:
                    clone_result = download_by_repo("github", url, data_dir / "github")
                    if clone_result.success:
                        cloned = True
                        evidence.append(f"CLONED: {url} ({clone_result.file_count} files)")

                # Check for README and requirements
                readme_url = url.rstrip("/") + "/blob/main/README.md"
                alt_readme = url.rstrip("/") + "/blob/master/README.md"
                for rurl in [readme_url, alt_readme]:
                    ok, _, _ = check_url_accessible(rurl)
                    if ok:
                        has_readme = True
                        evidence.append(f"README found")
                        break

                for dep_file in ["requirements.txt", "environment.yml", "pyproject.toml",
                                 "Dockerfile", "DESCRIPTION", "renv.lock"]:
                    for branch in ["main", "master"]:
                        dep_url = url.rstrip("/") + f"/blob/{branch}/{dep_file}"
                        ok, _, _ = check_url_accessible(dep_url)
                        if ok:
                            has_requirements = True
                            evidence.append(f"Deps found: {dep_file}")
                            break
                    if has_requirements:
                        break
            else:
                evidence.append(f"GitHub INACCESSIBLE: {url} (HTTP {status})")

    tools = methods.get("software_tools", [])
    if tools:
        evidence.append(f"Tools mentioned: {', '.join(tools[:5])}")

    if has_github and has_readme and has_requirements:
        return 2, "Complete code repository with README and dependency spec", evidence
    elif has_github or code_refs:
        return 1, "Code repository exists but may be incomplete", evidence
    elif cas:
        return 1, f"Code availability stated but no verifiable repo: '{cas[:200]}'", evidence
    else:
        return 0, "No code repository found", evidence


def _score_d3_wet_lab(methods: dict, evidence: list) -> tuple[int, str, list]:
    """Score D3 for wet-lab papers — assess protocol completeness."""
    tools = methods.get("software_tools", [])
    pipeline = methods.get("analysis_pipeline", "")
    design = methods.get("study_design", "")

    detail_signals = 0

    if pipeline and len(pipeline) > 100:
        detail_signals += 1
        evidence.append(f"Methods pipeline described ({len(pipeline)} chars)")

    if tools:
        detail_signals += 1
        evidence.append(f"Reagents/tools listed: {', '.join(tools[:5])}")

    if design:
        detail_signals += 1
        evidence.append(f"Study design: {design}")

    # Check for protocol repository mentions
    stat_methods = methods.get("statistical_methods", [])
    if stat_methods:
        detail_signals += 1
        evidence.append(f"Statistical methods: {', '.join(stat_methods[:3])}")

    if detail_signals >= 3:
        return 2, "Detailed methods with reagents, protocols, and statistical methods", evidence
    elif detail_signals >= 1:
        return 1, "Partial methods description", evidence
    else:
        return 0, "Insufficient methods detail for reproduction", evidence


def _valid_accession_format(accession: str, repo_type: str) -> bool:
    """Check if an accession ID has a valid format for its repository."""
    patterns = {
        "GEO": r"^GSE\d{4,}$",
        "geo": r"^GSE\d{4,}$",
        "SRA": r"^(SRR|ERR|DRR|SRP|ERP|DRP|PRJNA|PRJEB)\d+$",
        "sra": r"^(SRR|ERR|DRR|SRP|ERP|DRP|PRJNA|PRJEB)\d+$",
        "ClinicalTrials.gov": r"^NCT\d{8}$",
        "OpenNeuro": r"^ds\d{6}$",
    }
    pattern = patterns.get(repo_type)
    if pattern:
        return bool(re.match(pattern, accession))
    return len(accession) > 2  # fallback: any non-trivial string
