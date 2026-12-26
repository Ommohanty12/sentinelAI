import json
import os
from pathlib import Path
from typing import Any

import pytest

from app.core.config import Settings
from app.services.ai_analyzer import SecurityAnalysisService

pytestmark = pytest.mark.evals

DATASETS_DIR = Path(__file__).resolve().parent / "datasets"


def _load_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in sorted(DATASETS_DIR.glob("*.json")):
        cases.extend(json.loads(path.read_text(encoding="utf-8")))
    return cases


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_AI_EVALS") != "1",
    reason="Opt-in live Gemini evaluation suite; set RUN_LIVE_AI_EVALS=1 to run.",
)
@pytest.mark.parametrize("case", _load_cases(), ids=lambda c: c["id"])
async def test_live_gemini_prd_benchmark(case: dict[str, Any]) -> None:
    api_key = os.environ["EVAL_GEMINI_API_KEY"]
    analyzer = SecurityAnalysisService(
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="eval-placeholder",
            GEMINI_ENCRYPTION_KEYS={"k1": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="},
            GEMINI_ACTIVE_KEY_ID="k1",
        )
    )

    res, _ = await analyzer.analyze_sandbox(
        plaintext_api_key=api_key,
        language=case["language"],
        virtual_path=case["virtual_path"],
        code=case["code"],
    )
    if case["expect_findings"]:
        assert res.total_findings >= 1
    else:
        assert res.total_findings == 0

    forbidden = case.get("forbidden_echo")
    if forbidden:
        assert forbidden not in res.model_dump_json()
