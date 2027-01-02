import ast
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

_BLOCK_HEADER_RE = re.compile(
    r"^\s*(?:"
    r"(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b|"
    r"(?:export\s+)?(?:abstract\s+)?class\b|"
    r"(?:public|private|protected|static|async|override|\s)*[A-Za-z_]\w*"
    r"\s*\([^;]*\)\s*(?::\s*[\w<>\[\]|& ]+)?\s*\{|"
    r"(?:const|let|var)\s+[A-Za-z_]\w*\s*=\s*(?:async\s*)?\([^)]*\)\s*=>\s*\{|"
    r"func\s+(?:\([^)]+\)\s*)?[A-Za-z_]\w*\s*\("
    r")"
)


@dataclass(frozen=True, slots=True)
class EnclosingScope:
    name: str
    start_line: int
    end_line: int
    snippet: str


def _extract_python_scopes(
    source: str,
    target_lines: set[int],
    *,
    max_scope_lines: int = 80,
) -> list[EnclosingScope]:
    lines = source.splitlines()
    if not lines or not target_lines:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _extract_window_scopes(lines, target_lines)

    nodes: list[tuple[int, int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            start = getattr(node, "lineno", None)
            end = getattr(node, "end_lineno", None)
            if isinstance(start, int) and isinstance(end, int):
                kind = "class" if isinstance(node, ast.ClassDef) else "def"
                nodes.append((start, end, f"{kind} {node.name}"))

    selected: dict[tuple[int, int], EnclosingScope] = {}
    for line_no in sorted(target_lines):
        matching = [n for n in nodes if n[0] <= line_no <= n[1]]
        if not matching:
            continue
        # Prefer the tightest enclosing function/method, or smallest class if top-level in class
        best = min(matching, key=lambda n: (n[1] - n[0], n[0]))
        start, end, label = best
        if end - start + 1 > max_scope_lines:
            start = max(start, line_no - max_scope_lines // 2)
            end = min(end, start + max_scope_lines - 1)
        key = (start, end)
        if key not in selected:
            snippet = "\n".join(
                f"[L{i}] {lines[i - 1]}" for i in range(max(1, start), min(len(lines), end) + 1)
            )
            selected[key] = EnclosingScope(
                name=label,
                start_line=start,
                end_line=end,
                snippet=snippet,
            )

    if not selected:
        return _extract_window_scopes(lines, target_lines)
    return sorted(selected.values(), key=lambda s: s.start_line)


def _extract_brace_scopes(
    source: str,
    target_lines: set[int],
    *,
    max_scope_lines: int = 80,
) -> list[EnclosingScope]:
    lines = source.splitlines()
    if not lines or not target_lines:
        return []

    selected: dict[tuple[int, int], EnclosingScope] = {}
    for line_no in sorted(target_lines):
        if line_no < 1 or line_no > len(lines):
            continue
        header_idx: int | None = None
        for idx in range(line_no - 1, max(-1, line_no - 60), -1):
            if _BLOCK_HEADER_RE.match(lines[idx]):
                header_idx = idx
                break
        if header_idx is None:
            continue

        depth = 0
        opened = False
        end_idx = min(len(lines) - 1, header_idx + max_scope_lines - 1)
        for idx in range(header_idx, min(len(lines), header_idx + max_scope_lines)):
            line = lines[idx]
            depth += line.count("{") - line.count("}")
            if "{" in line:
                opened = True
            if opened and depth <= 0 and idx >= line_no - 1:
                end_idx = idx
                break

        start = header_idx + 1
        end = max(line_no, end_idx + 1)
        if start <= line_no <= end:
            key = (start, end)
            if key not in selected:
                snippet = "\n".join(
                    f"[L{i}] {lines[i - 1]}" for i in range(start, min(len(lines), end) + 1)
                )
                label = lines[header_idx].strip()[:80]
                selected[key] = EnclosingScope(
                    name=label,
                    start_line=start,
                    end_line=end,
                    snippet=snippet,
                )

    if not selected:
        return _extract_window_scopes(lines, target_lines)
    return sorted(selected.values(), key=lambda s: s.start_line)


def _extract_window_scopes(
    lines: list[str],
    target_lines: set[int],
    *,
    radius: int = 12,
) -> list[EnclosingScope]:
    if not lines or not target_lines:
        return []
    ranges: list[tuple[int, int]] = []
    for line_no in sorted(target_lines):
        if line_no < 1 or line_no > len(lines):
            continue
        start = max(1, line_no - radius)
        end = min(len(lines), line_no + radius)
        if ranges and start <= ranges[-1][1] + 2:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], end))
        else:
            ranges.append((start, end))

    return [
        EnclosingScope(
            name=f"lines {start}-{end}",
            start_line=start,
            end_line=end,
            snippet="\n".join(f"[L{i}] {lines[i - 1]}" for i in range(start, end + 1)),
        )
        for start, end in ranges
    ]


def extract_enclosing_context(
    *,
    file_path: str,
    source_code: str,
    changed_lines: set[int],
) -> list[EnclosingScope]:
    """Extract enclosing function/class context around changed lines for a file."""
    ext = PurePosixPath(file_path).suffix.lower()
    if ext == ".py":
        return _extract_python_scopes(source_code, changed_lines)
    if ext in {".js", ".jsx", ".ts", ".tsx", ".java", ".php", ".go", ".cs", ".cpp", ".c"}:
        return _extract_brace_scopes(source_code, changed_lines)
    return _extract_window_scopes(source_code.splitlines(), changed_lines)


def build_ast_context_section(
    *,
    file_contents: dict[str, str],
    valid_lines_by_file: dict[str, set[int]],
    max_total_chars: int = 20_000,
) -> str:
    """Format enclosing AST/scope context blocks for modified PR files."""
    if not file_contents:
        return ""
    blocks: list[str] = []
    used_chars = 0
    for file_path, content in file_contents.items():
        changed = valid_lines_by_file.get(file_path, set())
        if not changed or not content.strip():
            continue
        scopes = extract_enclosing_context(
            file_path=file_path,
            source_code=content,
            changed_lines=changed,
        )
        for scope in scopes:
            chunk = (
                f"--- ENCLOSING CONTEXT: {file_path} ({scope.name}, "
                f"L{scope.start_line}-L{scope.end_line}) ---\n{scope.snippet}\n"
            )
            if used_chars + len(chunk) > max_total_chars:
                return "\n".join(blocks)
            blocks.append(chunk)
            used_chars += len(chunk)
    return "\n".join(blocks)
