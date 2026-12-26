import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

_IGNORED_FILENAMES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "uv.lock",
    "composer.lock",
    "gemfile.lock",
    "cargo.lock",
}

_IGNORED_EXTENSIONS = {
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
}

_IGNORED_PATH_PARTS = {"node_modules", "dist", "build", ".next", "vendor", "__pycache__"}

_HIGH_PRIORITY_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".java",
    ".php",
    ".go",
    ".rb",
    ".sql",
    ".yml",
    ".yaml",
}


@dataclass(slots=True)
class ProcessedDiffBundle:
    annotated_diff: str
    raw_diff_text: str
    valid_lines_by_file: dict[str, set[int]]
    diff_text_by_file: dict[str, str]
    included_files: list[str]
    skipped_files: list[str]
    is_partial: bool


def _is_supported_file(file_entry: dict[str, Any]) -> bool:
    status = str(file_entry.get("status", ""))
    if status == "removed":
        return False
    patch = file_entry.get("patch")
    if not isinstance(patch, str) or not patch.strip():
        return False

    filename = str(file_entry.get("filename", "")).strip()
    if not filename:
        return False

    posix = PurePosixPath(filename)
    if posix.name.lower() in _IGNORED_FILENAMES:
        return False
    if any(part in _IGNORED_PATH_PARTS for part in posix.parts):
        return False
    lowered = filename.lower()
    if any(lowered.endswith(ext) for ext in _IGNORED_EXTENSIONS):
        return False
    return True


def _priority_key(file_entry: dict[str, Any]) -> tuple[int, str]:
    filename = str(file_entry.get("filename", ""))
    ext = PurePosixPath(filename).suffix.lower()
    return (0 if ext in _HIGH_PRIORITY_EXTENSIONS else 1, filename)


def parse_unified_patch_with_line_map(patch: str) -> tuple[str, set[int]]:
    """Map unified diff hunks to exact new-file line numbers and annotate lines with [L<n>]."""
    annotated_lines: list[str] = []
    valid_new_lines: set[int] = set()
    new_line_no: int | None = None

    for raw_line in patch.splitlines():
        hunk_match = _HUNK_HEADER_RE.match(raw_line)
        if hunk_match:
            new_line_no = int(hunk_match.group(1))
            annotated_lines.append(raw_line)
            continue

        if new_line_no is None:
            annotated_lines.append(raw_line)
            continue

        if raw_line.startswith("+"):
            valid_new_lines.add(new_line_no)
            annotated_lines.append(f"[L{new_line_no}] {raw_line}")
            new_line_no += 1
        elif raw_line.startswith("-"):
            annotated_lines.append(f"[-] {raw_line}")
        elif raw_line.startswith("\\"):
            annotated_lines.append(raw_line)
        else:
            valid_new_lines.add(new_line_no)
            annotated_lines.append(f"[L{new_line_no}] {raw_line}")
            new_line_no += 1

    return "\n".join(annotated_lines), valid_new_lines


def process_pr_files(
    files: list[dict[str, Any]],
    *,
    max_chars: int = 60_000,
) -> ProcessedDiffBundle:
    """Filter, prioritize, map hunk line numbers, and enforce diff size limits."""
    supported: list[dict[str, Any]] = []
    skipped_files: list[str] = []
    is_partial = False

    for entry in files:
        filename = str(entry.get("filename", ""))
        if _is_supported_file(entry):
            supported.append(entry)
        else:
            if str(entry.get("status", "")) != "removed" and entry.get("patch") is None:
                # Missing patch on modified/added file (binary or oversized GitHub diff)
                is_partial = True
            if filename:
                skipped_files.append(filename)

    supported.sort(key=_priority_key)

    annotated_sections: list[str] = []
    raw_sections: list[str] = []
    valid_lines_by_file: dict[str, set[int]] = {}
    diff_text_by_file: dict[str, str] = {}
    included_files: list[str] = []
    current_chars = 0

    for entry in supported:
        filename = str(entry["filename"]).strip()
        patch = str(entry["patch"])
        annotated_patch, valid_lines = parse_unified_patch_with_line_map(patch)
        section = f"=== FILE: {filename} ===\n{annotated_patch}\n"

        if current_chars + len(section) > max_chars:
            if not included_files:
                # Truncate oversized single file cleanly while keeping partial marker
                remaining = max(500, max_chars - current_chars)
                section = section[:remaining] + "\n... [TRUNCATED]\n"
                annotated_sections.append(section)
                raw_sections.append(patch[:remaining])
                valid_lines_by_file[filename] = valid_lines
                diff_text_by_file[filename] = patch[:remaining]
                included_files.append(filename)
            else:
                skipped_files.append(filename)
            is_partial = True
            continue

        annotated_sections.append(section)
        raw_sections.append(patch)
        valid_lines_by_file[filename] = valid_lines
        diff_text_by_file[filename] = patch
        included_files.append(filename)
        current_chars += len(section)

    return ProcessedDiffBundle(
        annotated_diff="\n".join(annotated_sections),
        raw_diff_text="\n".join(raw_sections),
        valid_lines_by_file=valid_lines_by_file,
        diff_text_by_file=diff_text_by_file,
        included_files=included_files,
        skipped_files=skipped_files,
        is_partial=is_partial,
    )
