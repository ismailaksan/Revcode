"""Git process metrics extractor (commit frequency, author diversity, code churn, recency, hotspot risk)."""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse

import numpy as np


@dataclass
class GitFileProcessMetrics:
    """Language-agnostic software evolution and process metrics extracted from Git history."""

    commit_count: int
    unique_authors: int
    added_lines: int
    deleted_lines: int
    churn_lines: int
    recent_commits_30d: int
    days_since_last_commit: float
    is_hotspot: bool
    process_risk_probability: float


COMMIT_HEADER_PREFIX = "__REVCODE_COMMIT__|"


def compute_git_process_risk(
    commit_count: int,
    unique_authors: int,
    churn_lines: int,
    recent_commits_30d: int,
    days_since_last_commit: float,
) -> tuple[float, bool]:
    """
    Compute empirical process defect probability in [0.04, 0.96] from Git change history.

    Grounded in Nagappan & Ball (2005), Moser et al. (2008), and Rahman & Devanbu (2013):
    high code churn, frequent revisions, multiple distinct authors touching the same module,
    and recent bursty changes strongly correlate with post-release defects.
    """
    if commit_count <= 0:
        return 0.12, False

    commit_norm = float(np.clip(math.log1p(commit_count) / math.log1p(35.0), 0.0, 1.0))
    churn_norm = float(np.clip(math.log1p(churn_lines) / math.log1p(1400.0), 0.0, 1.0))
    author_norm = float(np.clip((unique_authors - 1) / 6.0, 0.0, 1.0))
    recent_norm = float(np.clip(recent_commits_30d / 10.0, 0.0, 1.0))
    recency_decay = float(math.exp(-max(days_since_last_commit, 0.0) / 75.0))

    score = (
        0.06
        + 0.28 * churn_norm
        + 0.25 * commit_norm
        + 0.20 * author_norm
        + 0.13 * recent_norm
        + 0.08 * recency_decay
    )
    prob = float(round(np.clip(score, 0.04, 0.96), 4))
    is_hotspot = bool(
        (commit_count >= 10 and churn_lines >= 280)
        or (recent_commits_30d >= 5 and unique_authors >= 3)
        or prob >= 0.62
    )
    return prob, is_hotspot


def fuse_static_and_git_risk(
    static_probabilities: np.ndarray,
    module_ids: list[str],
    git_metrics_map: Mapping[str, GitFileProcessMetrics],
    git_weight: float = 0.28,
) -> np.ndarray:
    """
    Combine ML static code defect probabilities with language-agnostic Git process risk.

    Modules without Git history keep their pure static ML score unchanged.
    """
    static_arr = np.asarray(static_probabilities, dtype=float)
    if not git_metrics_map:
        return static_arr

    w = float(np.clip(git_weight, 0.0, 0.60))
    fused = static_arr.copy()
    for idx, mod_id in enumerate(module_ids):
        gm = git_metrics_map.get(mod_id)
        if gm is not None and gm.commit_count > 0:
            fused[idx] = float(
                np.clip((1.0 - w) * static_arr[idx] + w * gm.process_risk_probability, 0.01, 0.99)
            )
    return fused


def extract_git_metrics_from_repo(
    repo_dir: Path,
    max_commits: int = 400,
    now_epoch: float | None = None,
) -> dict[str, GitFileProcessMetrics]:
    """
    Run read-only `git log --numstat` inside `repo_dir` and aggregate per-file process metrics.

    Returns an empty dictionary cleanly if `repo_dir` is not a Git repository or Git is unavailable.
    """
    repo_path = repo_dir.resolve()
    if not (repo_path / ".git").exists():
        return {}

    now_ts = float(now_epoch if now_epoch is not None else time.time())
    thirty_days_sec = 30.0 * 86400.0

    cmd = [
        "git",
        "-C",
        str(repo_path),
        "log",
        f"-n{int(max_commits)}",
        "--no-merges",
        "--numstat",
        f"--format={COMMIT_HEADER_PREFIX}%H|%ae|%ct",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {}

    if proc.returncode != 0 or not proc.stdout.strip():
        return {}

    # Per-file accumulators
    commits_per_file: dict[str, int] = {}
    recent_per_file: dict[str, int] = {}
    authors_per_file: dict[str, set[str]] = {}
    added_per_file: dict[str, int] = {}
    deleted_per_file: dict[str, int] = {}
    latest_ts_per_file: dict[str, float] = {}

    current_author = "unknown"
    current_ts = now_ts

    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith(COMMIT_HEADER_PREFIX):
            parts = line[len(COMMIT_HEADER_PREFIX) :].split("|")
            if len(parts) >= 3:
                current_author = parts[1].strip().lower() or "unknown"
                try:
                    current_ts = float(parts[2].strip())
                except ValueError:
                    current_ts = now_ts
            continue

        cols = raw_line.split("\t")
        if len(cols) != 3:
            continue
        add_s, del_s, rel_file = cols
        if add_s == "-" or del_s == "-":
            # Binary file entry
            continue

        norm_path = _normalize_git_rename_path(rel_file.strip())
        if not norm_path:
            continue

        try:
            added = int(add_s)
            deleted = int(del_s)
        except ValueError:
            continue

        commits_per_file[norm_path] = commits_per_file.get(norm_path, 0) + 1
        if (now_ts - current_ts) <= thirty_days_sec:
            recent_per_file[norm_path] = recent_per_file.get(norm_path, 0) + 1

        authors_per_file.setdefault(norm_path, set()).add(current_author)
        added_per_file[norm_path] = added_per_file.get(norm_path, 0) + added
        deleted_per_file[norm_path] = deleted_per_file.get(norm_path, 0) + deleted
        if norm_path not in latest_ts_per_file or current_ts > latest_ts_per_file[norm_path]:
            latest_ts_per_file[norm_path] = current_ts

    results: dict[str, GitFileProcessMetrics] = {}
    for path_key, c_cnt in commits_per_file.items():
        u_authors = len(authors_per_file.get(path_key, set()))
        added = added_per_file.get(path_key, 0)
        deleted = deleted_per_file.get(path_key, 0)
        churn = added + deleted
        recent_30d = recent_per_file.get(path_key, 0)
        last_ts = latest_ts_per_file.get(path_key, now_ts)
        days_ago = round(max(0.0, (now_ts - last_ts) / 86400.0), 1)

        risk_prob, hotspot = compute_git_process_risk(
            commit_count=c_cnt,
            unique_authors=u_authors,
            churn_lines=churn,
            recent_commits_30d=recent_30d,
            days_since_last_commit=days_ago,
        )
        results[path_key] = GitFileProcessMetrics(
            commit_count=c_cnt,
            unique_authors=u_authors,
            added_lines=added,
            deleted_lines=deleted,
            churn_lines=churn,
            recent_commits_30d=recent_30d,
            days_since_last_commit=days_ago,
            is_hotspot=hotspot,
            process_risk_probability=risk_prob,
        )

    return results


def _normalize_git_rename_path(raw_path: str) -> str:
    """Resolve git numstat rename notation like `src/{old.py => new.py}` into `src/new.py`."""
    p = raw_path.replace("\\", "/").lstrip("/")
    if "=>" not in p:
        return p
    if "{" in p and "}" in p:
        prefix, rest = p.split("{", 1)
        inside, suffix = rest.split("}", 1)
        new_part = inside.split("=>", 1)[1].strip()
        resolved = f"{prefix}{new_part}{suffix}"
        return resolved.replace("//", "/").lstrip("/")
    return p.split("=>", 1)[1].strip().lstrip("/")


def is_remote_git_url(target: str) -> bool:
    """Return True if `target` is an HTTPS/HTTP Git repository URL."""
    trimmed = target.strip()
    if not (trimmed.startswith("https://") or trimmed.startswith("http://")):
        return False
    parsed = urlparse(trimmed)
    return bool(parsed.netloc and parsed.path and len(parsed.path.strip("/")) >= 3)


def clone_shallow_git_repo(repo_url: str, depth: int = 150) -> tuple[Path, str]:
    """
    Clone a remote HTTPS Git repository with shallow commit history into a temporary folder.

    Caller is responsible for removing the returned directory with `cleanup_temp_dir`.
    """
    url = repo_url.strip()
    if not is_remote_git_url(url):
        raise ValueError("Geçerli bir HTTPS Git depo adresi girin (ör. https://github.com/kullanici/proje).")

    parsed = urlparse(url)
    repo_slug = parsed.path.rstrip("/").removesuffix(".git").strip("/") or "remote-repo"
    tmp_dir = Path(tempfile.mkdtemp(prefix="revcode_git_"))

    cmd = [
        "git",
        "clone",
        "--no-single-branch",
        f"--depth={int(depth)}",
        url,
        str(tmp_dir),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        cleanup_temp_dir(tmp_dir)
        raise ValueError("Git deposu klonlama işlemi zaman aşımına uğradı (45 sn).") from exc
    except OSError as exc:
        cleanup_temp_dir(tmp_dir)
        raise ValueError(f"Git komutu çalıştırılamadı: {exc}") from exc

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "Bilinmeyen Git hatası").strip().splitlines()[-1]
        cleanup_temp_dir(tmp_dir)
        raise ValueError(f"Git deposu klonlanamadı: {err_msg}")

    return tmp_dir, repo_slug


def cleanup_temp_dir(path: Path) -> None:
    """Safely remove a temporary directory on Windows even when `.git` packfiles are read-only."""
    def _onerror(func, p, _exc_info):
        try:
            Path(p).chmod(0o700)
            func(p)
        except OSError:
            pass

    if path.exists():
        shutil.rmtree(path, onerror=_onerror)
