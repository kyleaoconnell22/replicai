"""Execution agent — re-runs the analysis pipeline in a sandboxed environment.

Identifies the entry point, adapts data paths, and executes with a timeout.
"""

import json
import subprocess
import time
from pathlib import Path


# Entry point file patterns, ordered by priority
ENTRY_POINTS = [
    "Makefile",
    "Snakefile",
    "main.nf",
    "run.sh", "run.py", "main.py", "pipeline.py",
    "analysis.py", "analysis.R", "main.R", "run.R",
    "01_*.py", "01_*.R",  # numbered scripts
]

TIMEOUT_SECONDS = 1800  # 30 minutes


def run_execution(paper_dir: Path, extraction: dict) -> dict:
    """Re-execute the analysis pipeline.

    Returns an execution log dict.
    """
    exec_dir = paper_dir / "execution"
    exec_dir.mkdir(parents=True, exist_ok=True)

    execution_log = {
        "entry_point": None,
        "entry_point_detection": "none",
        "command": None,
        "exit_code": None,
        "stdout_file": None,
        "stderr_file": None,
        "output_files": [],
        "timeout": False,
        "duration_seconds": 0,
        "error_category": None,
    }

    # Find code directories
    data_dir = paper_dir / "data"
    code_dir = _find_main_code_dir(data_dir)

    if not code_dir:
        execution_log["error_category"] = "no_code"
        execution_log["exit_code"] = -1
        _save_log(exec_dir, execution_log)
        return execution_log

    # Detect entry point
    entry_point, detection_method = _detect_entry_point(code_dir, extraction)
    execution_log["entry_point"] = str(entry_point) if entry_point else None
    execution_log["entry_point_detection"] = detection_method

    if not entry_point:
        execution_log["error_category"] = "no_entry_point"
        execution_log["exit_code"] = -1
        _save_log(exec_dir, execution_log)
        return execution_log

    # Build execution command
    cmd = _build_command(entry_point, code_dir)
    execution_log["command"] = cmd

    if not cmd:
        execution_log["error_category"] = "unknown_entry_type"
        execution_log["exit_code"] = -1
        _save_log(exec_dir, execution_log)
        return execution_log

    # Execute with timeout
    print(f"    Executing: {' '.join(cmd[:5])}...")
    stdout_path = exec_dir / "stdout.log"
    stderr_path = exec_dir / "stderr.log"
    execution_log["stdout_file"] = str(stdout_path)
    execution_log["stderr_file"] = str(stderr_path)

    start = time.time()
    try:
        with open(stdout_path, "w") as stdout_f, open(stderr_path, "w") as stderr_f:
            result = subprocess.run(
                cmd,
                cwd=str(code_dir),
                stdout=stdout_f,
                stderr=stderr_f,
                timeout=TIMEOUT_SECONDS,
            )
        execution_log["exit_code"] = result.returncode
        execution_log["duration_seconds"] = round(time.time() - start, 1)

        if result.returncode == 0:
            execution_log["error_category"] = None
            # Collect output files
            execution_log["output_files"] = _collect_outputs(code_dir, exec_dir)
        else:
            execution_log["error_category"] = _categorize_error(stderr_path)

    except subprocess.TimeoutExpired:
        execution_log["timeout"] = True
        execution_log["exit_code"] = -1
        execution_log["error_category"] = "timeout"
        execution_log["duration_seconds"] = TIMEOUT_SECONDS

    _save_log(exec_dir, execution_log)
    return execution_log


def _find_main_code_dir(data_dir: Path) -> Path | None:
    """Find the main code directory (deepest git repo)."""
    if not data_dir.exists():
        return None

    for item in sorted(data_dir.rglob(".git")):
        return item.parent

    # Fallback: any directory with Python/R files
    for item in data_dir.iterdir():
        if item.is_dir():
            py_files = list(item.rglob("*.py"))
            r_files = list(item.rglob("*.R"))
            if py_files or r_files:
                return item

    return None


def _detect_entry_point(code_dir: Path, extraction: dict) -> tuple[Path | None, str]:
    """Detect the main entry point for execution."""
    # Check extraction for hints
    methods = extraction.get("methods_summary", {})
    pipeline = methods.get("analysis_pipeline", "")

    # Check README for run instructions
    readme = None
    for fname in ["README.md", "README.rst", "README.txt", "README"]:
        rpath = code_dir / fname
        if rpath.exists():
            readme = rpath.read_text(errors="ignore")[:5000]
            break

    # Check for common entry point files
    for pattern in ENTRY_POINTS:
        matches = list(code_dir.glob(pattern))
        if matches:
            return matches[0], "filename_pattern"

    return None, "not_found"


def _build_command(entry_point: Path, code_dir: Path) -> list[str] | None:
    """Build the shell command to execute the entry point."""
    name = entry_point.name.lower()

    if name == "makefile":
        return ["make", "-f", str(entry_point)]
    elif name == "snakefile":
        return ["snakemake", "-s", str(entry_point), "--cores", "1", "--dry-run"]
    elif name == "main.nf":
        return ["nextflow", "run", str(entry_point), "-profile", "test", "--dry-run"]
    elif name.endswith(".py"):
        return ["python", str(entry_point)]
    elif name.endswith(".r"):
        return ["Rscript", str(entry_point)]
    elif name.endswith(".sh"):
        return ["bash", str(entry_point)]

    return None


def _categorize_error(stderr_path: Path) -> str:
    """Categorize the execution error from stderr."""
    try:
        stderr = stderr_path.read_text(errors="ignore")[:5000].lower()
    except Exception:
        return "unknown"

    if "modulenotfounderror" in stderr or "importerror" in stderr:
        return "missing_dependency"
    elif "filenotfounderror" in stderr or "no such file" in stderr:
        return "missing_file"
    elif "permission denied" in stderr:
        return "permission"
    elif "memoryerror" in stderr or "killed" in stderr:
        return "resource_limit"
    elif "syntaxerror" in stderr:
        return "syntax_error"
    elif "connectionerror" in stderr or "urlerror" in stderr:
        return "network_error"
    else:
        return "runtime_error"


def _collect_outputs(code_dir: Path, exec_dir: Path) -> list[str]:
    """Collect output files generated by the pipeline."""
    output_exts = {".png", ".pdf", ".svg", ".jpg", ".csv", ".tsv", ".xlsx",
                   ".html", ".json", ".txt", ".log"}
    outputs = []

    # Check common output directories
    for out_dir_name in ["output", "outputs", "results", "figures", "plots", "out"]:
        out_dir = code_dir / out_dir_name
        if out_dir.exists():
            for f in out_dir.rglob("*"):
                if f.is_file() and f.suffix.lower() in output_exts:
                    outputs.append(str(f))

    return outputs[:50]  # Cap at 50 files


def _save_log(exec_dir: Path, log: dict):
    with open(exec_dir / "execution_log.json", "w") as f:
        json.dump(log, f, indent=2, default=str)
