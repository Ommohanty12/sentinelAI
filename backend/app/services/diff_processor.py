import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from app.services.diff_filter import estimate_tokens_saved, filter_pr_file_entries

_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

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
    original_length: int = 0
    filtered_length: int = 0
    tokens_saved: int = 0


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
    """Filter, prioritize, map hunk line numbers, enforce size limits, and track token savings."""
    supported, skipped_files, is_partial, original_length = filter_pr_file_entries(files)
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

    raw_diff_text = "\n".join(raw_sections)
    filtered_length = len(raw_diff_text)
    tokens_saved = estimate_tokens_saved(original_length, filtered_length)

    return ProcessedDiffBundle(
        annotated_diff="\n".join(annotated_sections),
        raw_diff_text=raw_diff_text,
        valid_lines_by_file=valid_lines_by_file,
        diff_text_by_file=diff_text_by_file,
        included_files=included_files,
        skipped_files=skipped_files,
        is_partial=is_partial,
        original_length=original_length,
        filtered_length=filtered_length,
        tokens_saved=tokens_saved,
    )
