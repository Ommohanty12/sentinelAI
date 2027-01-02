import re
from dataclasses import dataclass

from app.schemas.scan import SecurityFinding, SeverityLevel

_HARDCODED_PROVIDER_KEY_RE = re.compile(
    r"(?:"
    r"AIza[0-9A-Za-z_-]{20,}"
    r"|sk-ant-[0-9A-Za-z_-]{12,}"
    r"|sk-or-[0-9A-Za-z_-]{12,}"
    r"|gsk_[0-9A-Za-z_-]{12,}"
    r"|sk-(?:live|test|proj)?[0-9A-Za-z_-]{16,}"
    r"|gh[pousr]_[0-9A-Za-z]{16,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r")"
)

_SECRET_ASSIGN_RE = re.compile(
    r"""(?ix)
    \b(?:api_?key|secret_?key|auth_?token|access_?token|private_?key|password|passwd|db_password)\b
    \s*[:=]\s*
    (["'])([^\s"']{10,})\1
    """
)

_PLACEHOLDER_MARKERS = (
    "example",
    "changeme",
    "your_",
    "placeholder",
    "dummy",
    "test",
    "fake",
    "xxxx",
    "****",
)

_SQL_EXEC_CALL_RE = re.compile(
    r"""(?ix)
    (?:
        \.(?:execute|executemany|raw|query)\s*\(
        |
        \b(?:SELECT|INSERT|UPDATE|DELETE)\b
    )
    """
)

_SQLI_INTERPOLATION_RE = re.compile(
    r"""(?ix)
    (?:
        f"\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^"]*\{[^}]+\}
        |
        f'\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^']*\{[^}]+\}
        |
        `[^`]*\b(?:SELECT|INSERT|UPDATE|DELETE)\b[^`]*\$\{[^}]+\}
        |
        (["'])\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^\1]*\1\s*(?:\+|%\s*\(?|\.\s*format\s*\()
        |
        \.\s*(?:execute|executemany|raw|query)\s*\(\s*f(["'])[^\2]*\{[^}]+\}
    )
    """
)

_UNSAFE_EXEC_RE = re.compile(
    r"""(?x)
    \b(?:
        eval\s*\(
        |exec\s*\(
        |os\.system\s*\(
        |pickle\.loads?\s*\(
        |child_process\.exec(?:Sync)?\s*\(
        |new\s+Function\s*\(
        |shell_exec\s*\(
    )
    |subprocess\.(?:run|Popen|call|check_output)\s*\([^)]*shell\s*=\s*True
    |yaml\.load\s*\([^)]*(?!Loader\s*=\s*yaml\.SafeLoader)
    """
)

_SAFE_YAML_RE = re.compile(r"yaml\.(?:safe_load|load\s*\([^)]*SafeLoader)", re.IGNORECASE)
_ADDED_LINE_RE = re.compile(r"^\[L(\d+)\]\s*\+(.*)$")
_NUMBERED_LINE_RE = re.compile(r"^\[L(\d+)\]\s*(.*)$")


@dataclass(frozen=True, slots=True)
class StaticPreFilterResult:
    findings: list[SecurityFinding]
    summary_hints: str


def _scan_lines(
    *,
    file_path: str,
    lines: list[tuple[int, str]],
) -> list[SecurityFinding]:
    findings: list[SecurityFinding] = []
    seen_keys: set[tuple[str, int, str]] = set()

    def _add(finding: SecurityFinding) -> None:
        key = (finding.file_path, finding.line_start or 0, finding.category)
        if key not in seen_keys:
            seen_keys.add(key)
            findings.append(finding)

    for line_no, code_line in lines:
        stripped = code_line.strip()
        if not stripped or stripped.startswith(("#", "//", "/*", "*")):
            continue

        # 1. Hardcoded credentials / provider keys
        if _HARDCODED_PROVIDER_KEY_RE.search(code_line):
            _add(
                SecurityFinding(
                    category="Hardcoded Credentials",
                    severity=SeverityLevel.CRITICAL,
                    title="Hardcoded API key or private credential detected",
                    file_path=file_path,
                    line_start=line_no,
                    line_end=line_no,
                    description=(
                        "Deterministic static check detected a hardcoded secret token or private "
                        "key committed directly in source code."
                    ),
                    evidence=stripped[:240],
                    recommendation=(
                        "Remove the hardcoded credential from source control, rotate the exposed "
                        "key, and load it from an environment variable or secret manager."
                    ),
                    confidence=0.97,
                )
            )
            continue

        assign_match = _SECRET_ASSIGN_RE.search(code_line)
        if assign_match:
            secret_val = assign_match.group(2)
            lowered = secret_val.lower()
            if not (any(m in lowered for m in _PLACEHOLDER_MARKERS) and len(secret_val) < 20):
                _add(
                    SecurityFinding(
                        category="Hardcoded Credentials",
                        severity=SeverityLevel.HIGH,
                        title="Hardcoded secret assignment in source code",
                        file_path=file_path,
                        line_start=line_no,
                        line_end=line_no,
                        description=(
                            "A non-placeholder secret, password, or token literal is assigned "
                            "directly in source code."
                        ),
                        evidence=stripped[:240],
                        recommendation=(
                            "Move this secret to environment configuration (e.g., os.environ) "
                            "and rotate any committed value."
                        ),
                        suggested_fix_code=None,
                        confidence=0.93,
                    )
                )

        # 2. SQL injection via string interpolation / concatenation
        if _SQL_EXEC_CALL_RE.search(code_line) and _SQLI_INTERPOLATION_RE.search(code_line):
            _add(
                SecurityFinding(
                    category="SQL Injection",
                    severity=SeverityLevel.CRITICAL,
                    title="SQL query constructed with string interpolation",
                    file_path=file_path,
                    line_start=line_no,
                    line_end=line_no,
                    description=(
                        "Dynamic SQL is constructed via string interpolation or concatenation, "
                        "allowing untrusted input to alter query semantics."
                    ),
                    evidence=stripped[:240],
                    recommendation=(
                        "Use parameterized queries or prepared statements with bound parameters "
                        "instead of interpolating variables into SQL strings."
                    ),
                    confidence=0.94,
                )
            )

        # 3. Unsafe code / command execution
        if _UNSAFE_EXEC_RE.search(code_line):
            if "yaml.load" in code_line and _SAFE_YAML_RE.search(code_line):
                continue
            _add(
                SecurityFinding(
                    category="Command Injection",
                    severity=SeverityLevel.HIGH,
                    title="Unsafe dynamic code or shell execution call",
                    file_path=file_path,
                    line_start=line_no,
                    line_end=line_no,
                    description=(
                        "Code invokes an unsafe execution primitive (eval/exec/os.system/"
                        "shell=True/pickle.load/unsafe yaml.load) that can lead to arbitrary "
                        "code or command execution if reached by untrusted input."
                    ),
                    evidence=stripped[:240],
                    recommendation=(
                        "Replace dynamic execution with safe structured alternatives (e.g., "
                        "ast.literal_eval, json.loads, yaml.safe_load, or argument lists with "
                        "shell=False)."
                    ),
                    confidence=0.90,
                )
            )

    return findings


def run_static_prefilter_on_pr_diff(annotated_diff: str) -> StaticPreFilterResult:
    """Run deterministic security checks across [L<n>] + lines in an annotated PR diff."""
    findings: list[SecurityFinding] = []
    current_file: str | None = None
    file_lines: dict[str, list[tuple[int, str]]] = {}

    for raw in annotated_diff.splitlines():
        if raw.startswith("=== FILE: ") and raw.endswith(" ==="):
            current_file = raw[len("=== FILE: ") : -len(" ===")].strip()
            file_lines.setdefault(current_file, [])
            continue
        if current_file is None:
            continue
        match = _ADDED_LINE_RE.match(raw)
        if match:
            file_lines[current_file].append((int(match.group(1)), match.group(2)))

    for file_path, lines in file_lines.items():
        findings.extend(_scan_lines(file_path=file_path, lines=lines))

    hints = "\n".join(
        f"- [{f.severity.value}] {f.file_path}:{f.line_start} ({f.category}): {f.title}"
        for f in findings
    )
    return StaticPreFilterResult(findings=findings, summary_hints=hints)


def run_static_prefilter_on_snippet(*, virtual_path: str, code: str) -> StaticPreFilterResult:
    """Run deterministic security checks on a standalone code snippet."""
    numbered = [(idx, line) for idx, line in enumerate(code.splitlines(), start=1)]
    findings = _scan_lines(file_path=virtual_path, lines=numbered)
    hints = "\n".join(
        f"- [{f.severity.value}] {f.file_path}:{f.line_start} ({f.category}): {f.title}"
        for f in findings
    )
    return StaticPreFilterResult(findings=findings, summary_hints=hints)
