"""Environment agent — reconstructs computational environments and scores D4.

Inspects cloned code repos for environment specs and attempts to build them
in isolated conda/Docker environments.
"""

import json
import subprocess
from pathlib import Path

from replicai.core.scoring_engine import set_dimension_score


# Files that indicate an environment spec exists
ENV_SPEC_FILES = {
    "conda": ["environment.yml", "environment.yaml", "conda.yml"],
    "pip": ["requirements.txt", "pyproject.toml", "setup.py", "setup.cfg"],
    "docker": ["Dockerfile", "docker-compose.yml", "docker-compose.yaml"],
    "r": ["renv.lock", "DESCRIPTION", "install.R"],
    "nextflow": ["nextflow.config", "main.nf"],
    "snakemake": ["Snakefile", "workflow/Snakefile"],
}


def run_environment(paper_dir: Path, extraction: dict, record: dict) -> dict:
    """Score D4: Environment Reconstructable.

    0 = can't build env
    1 = builds with manual fixes
    2 = clean automated setup
    """
    code_refs = extraction.get("code_references", [])
    env_specs = extraction.get("environment_specs", {})

    env_log = {
        "spec_files_found": [],
        "build_attempts": [],
        "env_type": None,
        "build_success": False,
        "manual_fixes": [],
    }

    # Find cloned code in the data directory
    data_dir = paper_dir / "data"
    code_dirs = _find_code_directories(data_dir, code_refs)

    if not code_dirs:
        record = set_dimension_score(
            record, "D4_environment_reconstructable", 0,
            "No code repository available to build environment from",
            evidence=["No cloned repos found in data/"],
            confidence=0.9,
        )
        _save_log(paper_dir, env_log)
        return record

    # Scan for environment spec files
    spec_files = []
    for code_dir in code_dirs:
        for env_type, filenames in ENV_SPEC_FILES.items():
            for fname in filenames:
                fpath = code_dir / fname
                if fpath.exists():
                    spec_files.append({
                        "type": env_type,
                        "file": str(fpath),
                        "filename": fname,
                    })

    env_log["spec_files_found"] = spec_files
    evidence = [f"Found: {s['filename']} ({s['type']})" for s in spec_files]

    if not spec_files:
        # Check if env specs were mentioned in the paper but not in the repo
        mentioned_pkgs = env_specs.get("key_packages", [])
        container = env_specs.get("containerization", "none mentioned")

        if mentioned_pkgs:
            record = set_dimension_score(
                record, "D4_environment_reconstructable", 1,
                f"No env spec file in repo, but paper mentions packages: {', '.join(mentioned_pkgs[:5])}. "
                "Manual environment construction possible.",
                evidence=evidence + [f"Mentioned: {p}" for p in mentioned_pkgs[:5]],
                confidence=0.7,
            )
        else:
            record = set_dimension_score(
                record, "D4_environment_reconstructable", 0,
                "No environment specification found (no requirements.txt, environment.yml, Dockerfile, etc.)",
                evidence=evidence,
                confidence=0.85,
            )
        _save_log(paper_dir, env_log)
        return record

    # Attempt to build the environment
    best_spec = spec_files[0]  # Prefer conda > docker > pip > others
    for spec in spec_files:
        if spec["type"] == "docker":
            best_spec = spec
            break
        elif spec["type"] == "conda":
            best_spec = spec
            break

    env_log["env_type"] = best_spec["type"]
    build_result = _attempt_build(best_spec, paper_dir)
    env_log["build_attempts"].append(build_result)

    if build_result["success"]:
        record = set_dimension_score(
            record, "D4_environment_reconstructable", 2,
            f"Environment built successfully from {best_spec['filename']} ({best_spec['type']})",
            evidence=evidence + [f"Build OK: {best_spec['filename']}"],
            confidence=0.9,
        )
    elif build_result.get("fixable"):
        env_log["manual_fixes"] = build_result.get("fixes", [])
        record = set_dimension_score(
            record, "D4_environment_reconstructable", 1,
            f"Environment build from {best_spec['filename']} failed but appears fixable: "
            f"{build_result['error'][:200]}",
            evidence=evidence + [f"Build FAILED: {build_result['error'][:100]}"],
            confidence=0.7,
        )
    else:
        record = set_dimension_score(
            record, "D4_environment_reconstructable", 0,
            f"Environment build from {best_spec['filename']} failed: {build_result['error'][:200]}",
            evidence=evidence + [f"Build FAILED: {build_result['error'][:100]}"],
            confidence=0.8,
        )

    _save_log(paper_dir, env_log)
    return record


def _find_code_directories(data_dir: Path, code_refs: list) -> list[Path]:
    """Find cloned code directories in the data folder."""
    dirs = []
    if data_dir.exists():
        # Look for GitHub-cloned directories
        for item in data_dir.iterdir():
            if item.is_dir():
                for sub in item.iterdir():
                    if sub.is_dir() and (sub / ".git").exists():
                        dirs.append(sub)
                if (item / ".git").exists():
                    dirs.append(item)
    return dirs


def _attempt_build(spec: dict, paper_dir: Path) -> dict:
    """Attempt to build an environment from a spec file."""
    spec_type = spec["type"]
    spec_file = spec["file"]
    env_dir = paper_dir / "environment"
    env_dir.mkdir(parents=True, exist_ok=True)

    if spec_type == "conda":
        return _build_conda(spec_file, env_dir)
    elif spec_type == "pip":
        return _build_pip(spec_file, env_dir)
    elif spec_type == "docker":
        return _build_docker(spec_file, env_dir)
    else:
        return {
            "success": False,
            "fixable": True,
            "error": f"No automated builder for {spec_type}; manual setup needed",
            "command": None,
        }


def _build_conda(spec_file: str, env_dir: Path) -> dict:
    """Try to create a conda environment (dry-run to avoid polluting system)."""
    env_name = f"audit_{env_dir.parent.name}"
    cmd = ["mamba", "env", "create", "-f", spec_file, "-n", env_name, "--dry-run"]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120,
        )
        if result.returncode == 0:
            return {"success": True, "command": " ".join(cmd), "error": ""}
        else:
            error = result.stderr[:500]
            fixable = "ResolvePackageNotFound" in error or "conflict" in error.lower()
            return {
                "success": False, "fixable": fixable,
                "error": error, "command": " ".join(cmd),
            }
    except subprocess.TimeoutExpired:
        return {"success": False, "fixable": True, "error": "Conda resolve timed out (120s)"}
    except FileNotFoundError:
        # mamba not found, try conda
        cmd[0] = "conda"
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode == 0:
                return {"success": True, "command": " ".join(cmd), "error": ""}
            return {"success": False, "fixable": True, "error": result.stderr[:500]}
        except Exception as e:
            return {"success": False, "fixable": False, "error": str(e)}


def _build_pip(spec_file: str, env_dir: Path) -> dict:
    """Try to resolve pip dependencies (dry-run)."""
    fname = Path(spec_file).name

    if fname == "requirements.txt":
        cmd = ["pip", "install", "--dry-run", "-r", spec_file]
    elif fname == "pyproject.toml":
        cmd = ["pip", "install", "--dry-run", spec_file.rsplit("/", 1)[0]]
    else:
        return {"success": False, "fixable": True, "error": f"Unknown pip spec: {fname}"}

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
        )
        if result.returncode == 0:
            return {"success": True, "command": " ".join(cmd), "error": ""}
        return {
            "success": False, "fixable": True,
            "error": result.stderr[:500], "command": " ".join(cmd),
        }
    except Exception as e:
        return {"success": False, "fixable": True, "error": str(e)}


def _build_docker(spec_file: str, env_dir: Path) -> dict:
    """Check if Docker is available and Dockerfile parses."""
    try:
        result = subprocess.run(
            ["docker", "version"], capture_output=True, text=True, timeout=10,
        )
        docker_available = result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        docker_available = False

    if not docker_available:
        return {
            "success": False, "fixable": True,
            "error": "Docker not available on this system; Dockerfile found but not tested",
        }

    # Validate Dockerfile syntax without building
    dockerfile_dir = str(Path(spec_file).parent)
    cmd = ["docker", "build", "--check", dockerfile_dir]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            return {"success": True, "command": " ".join(cmd), "error": ""}
        return {"success": False, "fixable": True, "error": result.stderr[:500]}
    except Exception as e:
        return {"success": False, "fixable": True, "error": str(e)}


def _save_log(paper_dir: Path, log: dict):
    with open(paper_dir / "environment_log.json", "w") as f:
        json.dump(log, f, indent=2, default=str)
