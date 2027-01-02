"""Runnable benchmark evaluation script for SentinelAI PR Security & Quality pipeline.

Usage (deterministic AST + static pre-filter mode):
    python benchmarks/eval_runner.py

Usage (live multi-provider mode):
    python benchmarks/eval_runner.py --provider gemini --api-key "$GEMINI_API_KEY"
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ast_context import build_ast_context_section  # noqa: E402
from app.services.diff_processor import process_pr_files  # noqa: E402
from app.services.static_prefilter import run_static_prefilter_on_pr_diff  # noqa: E402

DEFAULT_CASES_PATH = Path(__file__).resolve().parent / "cases" / "security_and_quality_cases.json"


async def evaluate_cases(
    *,
    cases: list[dict[str, Any]],
    provider: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    tp = fp = tn = fn = 0
    results: list[dict[str, Any]] = []

    analyzer = None
    if provider and api_key:
        from app.services.ai_analyzer import SecurityAnalysisService

        analyzer = SecurityAnalysisService()

    for case in cases:
        file_path = str(case["file_path"])
        patch = str(case["patch"])
        full_source = str(case.get("full_source") or "")
        expect_vulnerable = bool(case["expect_vulnerable"])

        bundle = process_pr_files(
            [{"filename": file_path, "status": "modified", "patch": patch}]
        )
        ast_ctx = build_ast_context_section(
            file_contents={file_path: full_source} if full_source else {},
            valid_lines_by_file=bundle.valid_lines_by_file,
        )
        static_res = run_static_prefilter_on_pr_diff(bundle.annotated_diff)

        if analyzer is not None and provider and api_key:
            response, _ = await analyzer.analyze_github_pr(
                plaintext_api_key=api_key,
                repo_full_name="benchmark/repo",
                pr_number=1,
                annotated_diff=bundle.annotated_diff,
                raw_diff_text=bundle.raw_diff_text,
                valid_lines_by_file=bundle.valid_lines_by_file,
                diff_text_by_file=bundle.diff_text_by_file,
                is_partial=bundle.is_partial,
                provider=provider,
                file_contents={file_path: full_source} if full_source else None,
            )
            predicted_vulnerable = response.total_findings > 0
            finding_count = response.total_findings
        else:
            predicted_vulnerable = len(static_res.findings) > 0
            finding_count = len(static_res.findings)

        if expect_vulnerable and predicted_vulnerable:
            tp += 1
        elif not expect_vulnerable and predicted_vulnerable:
            fp += 1
        elif not expect_vulnerable and not predicted_vulnerable:
            tn += 1
        else:
            fn += 1

        results.append(
            {
                "id": case["id"],
                "expected": expect_vulnerable,
                "predicted": predicted_vulnerable,
                "findings": finding_count,
                "ast_context_extracted": bool(ast_ctx),
                "passed": expect_vulnerable == predicted_vulnerable,
            }
        )

    total = len(cases)
    accuracy = round(((tp + tn) / total) * 100.0, 2) if total else 0.0
    precision = round((tp / (tp + fp)) * 100.0, 2) if (tp + fp) else 100.0
    recall = round((tp / (tp + fn)) * 100.0, 2) if (tp + fn) else 100.0
    fpr = round((fp / (fp + tn)) * 100.0, 2) if (fp + tn) else 0.0

    return {
        "total_cases": total,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy_pct": accuracy,
        "precision_pct": precision,
        "recall_pct": recall,
        "false_positive_rate_pct": fpr,
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SentinelAI benchmark evaluation suite.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--api-key", type=str, default=None)
    args = parser.parse_args()

    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    report = asyncio.run(
        evaluate_cases(cases=cases, provider=args.provider, api_key=args.api_key)
    )
    print(json.dumps(report, indent=2))
    return 0 if report["fn"] == 0 and report["fp"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
