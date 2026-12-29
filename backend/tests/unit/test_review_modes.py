from app.schemas.scan import SecurityScanResponse
from app.services.ai_analyzer import SecurityAnalysisService
from app.services.prompts import REVIEW_MODE_INSTRUCTIONS, build_system_instruction


def test_build_system_instruction_tailors_each_review_mode() -> None:
    for mode, snippet in REVIEW_MODE_INSTRUCTIONS.items():
        prompt = build_system_instruction(mode)
        assert snippet in prompt

    # Unknown mode safely falls back to balanced
    assert REVIEW_MODE_INSTRUCTIONS["balanced"] in build_system_instruction("unknown_mode")


async def test_analyze_github_pr_injects_active_review_mode_instruction(
    monkeypatch,  # type: ignore[no-untyped-def]
) -> None:
    captured_system: list[str] = []
    analyzer = SecurityAnalysisService()

    def _fake_gemini(**kwargs: object) -> str:
        captured_system.append(str(kwargs["system_instruction"]))
        return SecurityScanResponse(
            summary="Performance review complete.",
            findings=[],
            total_findings=0,
        ).model_dump_json()

    monkeypatch.setattr(analyzer, "_invoke_gemini_sync", _fake_gemini)

    await analyzer.analyze_github_pr(
        plaintext_api_key="test-key",
        repo_full_name="alice/demo",
        pr_number=7,
        annotated_diff="[L1] +for x in items: pass",
        raw_diff_text="+for x in items: pass",
        valid_lines_by_file={"app.py": {1}},
        diff_text_by_file={"app.py": "+for x in items: pass"},
        is_partial=False,
        tokens_saved=120,
        review_mode="performance",
    )

    assert len(captured_system) == 1
    assert "Performance & Big-O Check" in captured_system[0]
