import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

_DIFF_GIT_HEADER_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")

IGNORED_LOCKFILES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "uv.lock",
        "composer.lock",
        "gemfile.lock",
        "cargo.lock",
    }
)

IGNORED_ASSET_AND_MIN_EXTENSIONS: tuple[str, ...] = (
    ".lock",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".ico",
    ".webp",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".woff",
    ".woff2",
    ".ttf",
    ".map",
    ".min.js",
    ".min.css",
)

IGNORED_BUILD_DIRS: frozenset[str] = frozenset(
    {
        "node_modules",
        "dist",
        "build",
        ".next",
        "vendor",
        "__pycache__",
    }
)


@dataclass(slots=True)
class FilteredDiffResult:
    """Result of filtering noisy files from a unified diff with token savings metrics."""

    cleaned_diff: str
    original_length: int
    filtered_length: int
    tokens_saved: int
    included_files: list[str]
    skipped_files: list[str]


def estimate_tokens_saved(original_length: int, filtered_length: int) -> int:
    """Estimate saved tokens via round-half-up((original_length - filtered_length) / 4)."""
    char_diff = max(0, original_length - filtered_length)
    return (char_diff + 2) // 4


def is_noisy_file(filename: str) -> bool:
    """Return True for lockfiles, binary/image assets, minified/map files, and build dirs."""
    normalized = filename.strip().replace("\\", "/")
    if not normalized:
        return True

    posix = PurePosixPath(normalized)
    if posix.name.lower() in IGNORED_LOCKFILES:
        return True
    if any(part.lower() in IGNORED_BUILD_DIRS for part in posix.parts):
        return True

    lowered = normalized.lower()
    return any(lowered.endswith(ext) for ext in IGNORED_ASSET_AND_MIN_EXTENSIONS)


def filter_raw_diff(raw_diff: str) -> FilteredDiffResult:
    """Strip noisy/non-code file sections from a raw unified git diff and compute savings."""
    original_length = len(raw_diff)
    if not raw_diff.strip():
        return FilteredDiffResult(
            cleaned_diff="",
            original_length=original_length,
            filtered_length=0,
            tokens_saved=estimate_tokens_saved(original_length, 0),
            included_files=[],
            skipped_files=[],
        )

    sections: list[tuple[str | None, list[str]]] = []
    current_file: str | None = None
    current_lines: list[str] = []

    for line in raw_diff.splitlines(keepends=True):
        header_match = _DIFF_GIT_HEADER_RE.match(line.rstrip("\r\n"))
        if header_match:
            if current_lines:
                sections.append((current_file, current_lines))
            current_file = header_match.group(2).strip()
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_file, current_lines))

    kept_chunks: list[str] = []
    included_files: list[str] = []
    skipped_files: list[str] = []

    for file_path, lines in sections:
        if file_path is not None and is_noisy_file(file_path):
            skipped_files.append(file_path)
            continue
        kept_chunks.append("".join(lines))
        if file_path is not None:
            included_files.append(file_path)

    cleaned_diff = "".join(kept_chunks).strip() if kept_chunks else ""
    filtered_length = len(cleaned_diff)
    return FilteredDiffResult(
        cleaned_diff=cleaned_diff,
        original_length=original_length,
        filtered_length=filtered_length,
        tokens_saved=estimate_tokens_saved(original_length, filtered_length),
        included_files=included_files,
        skipped_files=skipped_files,
    )


def filter_pr_file_entries(
    files: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str], bool, int]:
    """Filter GitHub PR file entries and return (supported, skipped, is_partial, raw_chars)."""
    supported: list[dict[str, Any]] = []
    skipped_files: list[str] = []
    is_partial = False
    raw_patches: list[str] = []

    for entry in files:
        filename = str(entry.get("filename", "")).strip()
        status = str(entry.get("status", ""))
        patch = entry.get("patch")

        if isinstance(patch, str) and patch.strip():
            raw_patches.append(patch)

        is_valid_patch = isinstance(patch, str) and bool(patch.strip())
        if status != "removed" and is_valid_patch and filename and not is_noisy_file(filename):
            supported.append(entry)
        else:
            if status != "removed" and patch is None:
                # Missing patch on modified/added file (binary or oversized GitHub diff)
                is_partial = True
            if filename:
                skipped_files.append(filename)

    original_length = len("\n".join(raw_patches)) if raw_patches else 0
    return supported, skipped_files, is_partial, original_length
