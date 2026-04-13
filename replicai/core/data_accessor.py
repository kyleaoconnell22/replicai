"""Repository-specific data download logic for GEO, SRA, Zenodo, GitHub, etc."""

import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
import yaml


CONFIG_PATH = Path(__file__).parent.parent / "config" / "repositories.yaml"


@dataclass
class DownloadResult:
    """Result of a data download attempt."""
    repository: str
    accession: str
    url: str
    success: bool
    file_count: int = 0
    total_size_bytes: int = 0
    download_seconds: float = 0.0
    error: str = ""
    files: list[str] | None = None
    requires_auth: bool = False
    notes: str = ""


def load_repo_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def detect_repositories(text: str) -> list[dict]:
    """Detect repository references in paper text.

    Returns list of dicts with keys: repo, accession, url (if found).
    """
    config = load_repo_config()
    found = []

    for pattern_cfg in config.get("detection_patterns", []):
        matches = re.findall(pattern_cfg["pattern"], text, re.IGNORECASE)
        for match in matches:
            entry = {
                "repo": pattern_cfg["repo"],
                "accession": match if isinstance(match, str) else match[0],
                "url": None,
            }
            # Build URL from template if available
            repo_cfg = config["repositories"].get(pattern_cfg["repo"], {})
            if "url_template" in repo_cfg:
                entry["url"] = repo_cfg["url_template"].format(accession=entry["accession"])
            found.append(entry)

    # Deduplicate by (repo, accession)
    seen = set()
    unique = []
    for entry in found:
        key = (entry["repo"], entry["accession"])
        if key not in seen:
            seen.add(key)
            unique.append(entry)

    return unique


def check_url_accessible(url: str, timeout: float = 15.0) -> tuple[bool, int, str]:
    """Check if a URL is accessible via HTTP HEAD request.

    Returns: (accessible, status_code, error_message)
    """
    try:
        with httpx.Client(follow_redirects=True, timeout=timeout) as client:
            resp = client.head(url)
            return resp.status_code < 400, resp.status_code, ""
    except httpx.TimeoutException:
        return False, 0, "Timeout"
    except Exception as e:
        return False, 0, str(e)


def download_geo(accession: str, output_dir: Path) -> DownloadResult:
    """Download data from GEO (Gene Expression Omnibus)."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # GEO FTP structure: GSE1234 → series/GSE1nnn/GSE1234/
    prefix = accession[:4] + "nnn" if len(accession) > 4 else accession
    suppl_url = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{prefix}/{accession}/suppl/"
    matrix_url = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{prefix}/{accession}/matrix/"

    start = time.time()
    files = []
    total_size = 0

    # Try supplementary files first
    for url in [suppl_url, matrix_url]:
        try:
            with httpx.Client(follow_redirects=True, timeout=30) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    # Parse FTP directory listing for file links
                    file_links = re.findall(r'href="([^"]+\.(?:gz|txt|csv|tar|zip))"', resp.text)
                    for fname in file_links[:5]:  # Limit to 5 files to avoid huge downloads
                        file_url = f"{url}{fname}"
                        out_path = output_dir / fname
                        file_resp = client.get(file_url)
                        if file_resp.status_code == 200:
                            out_path.write_bytes(file_resp.content)
                            files.append(str(out_path))
                            total_size += len(file_resp.content)
        except Exception:
            continue

    elapsed = time.time() - start
    return DownloadResult(
        repository="GEO",
        accession=accession,
        url=suppl_url,
        success=len(files) > 0,
        file_count=len(files),
        total_size_bytes=total_size,
        download_seconds=elapsed,
        files=files,
        error="" if files else "No downloadable files found",
    )


def download_github(url: str, output_dir: Path) -> DownloadResult:
    """Clone a GitHub repository."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Clean URL
    url = url.rstrip("/")
    if not url.startswith("https://"):
        url = f"https://github.com/{url}"

    repo_name = url.split("/")[-1].replace(".git", "")
    clone_dir = output_dir / repo_name

    start = time.time()
    try:
        result = subprocess.run(
            ["git", "clone", "--depth", "1", url, str(clone_dir)],
            capture_output=True, text=True, timeout=120,
        )
        elapsed = time.time() - start

        if result.returncode == 0:
            # Count files
            files = list(clone_dir.rglob("*"))
            file_count = sum(1 for f in files if f.is_file())
            total_size = sum(f.stat().st_size for f in files if f.is_file())
            return DownloadResult(
                repository="GitHub",
                accession=url,
                url=url,
                success=True,
                file_count=file_count,
                total_size_bytes=total_size,
                download_seconds=elapsed,
                files=[str(clone_dir)],
            )
        else:
            return DownloadResult(
                repository="GitHub",
                accession=url,
                url=url,
                success=False,
                download_seconds=elapsed,
                error=result.stderr[:500],
            )
    except subprocess.TimeoutExpired:
        return DownloadResult(
            repository="GitHub",
            accession=url,
            url=url,
            success=False,
            error="Clone timed out (120s)",
        )


def download_zenodo(record_id: str, output_dir: Path) -> DownloadResult:
    """Download files from a Zenodo record."""
    output_dir.mkdir(parents=True, exist_ok=True)
    api_url = f"https://zenodo.org/api/records/{record_id}"

    start = time.time()
    try:
        with httpx.Client(follow_redirects=True, timeout=30) as client:
            resp = client.get(api_url)
            if resp.status_code != 200:
                return DownloadResult(
                    repository="Zenodo", accession=record_id, url=api_url,
                    success=False, error=f"API returned {resp.status_code}",
                )

            data = resp.json()
            files_info = data.get("files", [])
            downloaded = []
            total_size = 0

            for file_info in files_info[:5]:  # Limit downloads
                file_url = file_info.get("links", {}).get("self", "")
                fname = file_info.get("key", "unknown")
                if file_url:
                    file_resp = client.get(file_url)
                    if file_resp.status_code == 200:
                        out_path = output_dir / fname
                        out_path.write_bytes(file_resp.content)
                        downloaded.append(str(out_path))
                        total_size += len(file_resp.content)

            elapsed = time.time() - start
            return DownloadResult(
                repository="Zenodo", accession=record_id, url=api_url,
                success=len(downloaded) > 0,
                file_count=len(downloaded),
                total_size_bytes=total_size,
                download_seconds=elapsed,
                files=downloaded,
            )
    except Exception as e:
        return DownloadResult(
            repository="Zenodo", accession=record_id, url=api_url,
            success=False, error=str(e),
        )


def download_by_repo(repo: str, accession: str, output_dir: Path) -> DownloadResult:
    """Dispatch to the appropriate downloader based on repository type."""
    dispatchers = {
        "geo": lambda: download_geo(accession, output_dir),
        "github": lambda: download_github(accession, output_dir),
        "zenodo": lambda: download_zenodo(accession, output_dir),
    }

    if repo in dispatchers:
        return dispatchers[repo]()

    # Fallback: try direct HTTP download
    if accession.startswith("http"):
        return _download_http(accession, output_dir, repo)

    return DownloadResult(
        repository=repo, accession=accession, url="",
        success=False, error=f"No downloader implemented for {repo}",
        notes="Manual download may be required",
    )


def _download_http(url: str, output_dir: Path, repo: str = "unknown") -> DownloadResult:
    """Generic HTTP download fallback."""
    output_dir.mkdir(parents=True, exist_ok=True)
    fname = url.split("/")[-1] or "download"
    out_path = output_dir / fname

    start = time.time()
    try:
        with httpx.Client(follow_redirects=True, timeout=60) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                out_path.write_bytes(resp.content)
                elapsed = time.time() - start
                return DownloadResult(
                    repository=repo, accession=url, url=url, success=True,
                    file_count=1, total_size_bytes=len(resp.content),
                    download_seconds=elapsed, files=[str(out_path)],
                )
            else:
                return DownloadResult(
                    repository=repo, accession=url, url=url, success=False,
                    error=f"HTTP {resp.status_code}",
                )
    except Exception as e:
        return DownloadResult(
            repository=repo, accession=url, url=url, success=False, error=str(e),
        )
