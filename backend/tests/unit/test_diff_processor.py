from app.services.diff_processor import parse_unified_patch_with_line_map, process_pr_files


def test_unified_patch_maps_new_file_lines_accurately() -> None:
    patch = (
        "@@ -10,4 +10,5 @@ def login(user):\n"
        "     ok = check(user)\n"
        "-    old_query = 'x'\n"
        "+    q = f'SELECT * FROM users WHERE name={user}'\n"
        "+    return db.execute(q)\n"
        "     return ok"
    )
    annotated, valid_lines = parse_unified_patch_with_line_map(patch)
    assert "[L10]      ok = check(user)" in annotated
    assert "[-] -    old_query = 'x'" in annotated
    assert "[L11] +    q = f'SELECT * FROM users WHERE name={user}'" in annotated
    assert "[L12] +    return db.execute(q)" in annotated
    assert "[L13]      return ok" in annotated
    assert valid_lines == {10, 11, 12, 13}


def test_diff_processor_filters_removed_lockfiles_and_marks_truncation() -> None:
    files = [
        {"filename": "deleted.py", "status": "removed", "patch": "@@ -1 +0,0 @@\n-x"},
        {"filename": "package-lock.json", "status": "modified", "patch": "@@ -1 +1 @@\n+x"},
        {"filename": "binary.png", "status": "added", "patch": None},
        {"filename": "app/auth.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+pass"},
        {"filename": "app/big.py", "status": "modified", "patch": "@@ -1 +1 @@\n+" + ("a" * 300)},
    ]
    bundle = process_pr_files(files, max_chars=120)
    assert "deleted.py" not in bundle.included_files
    assert "package-lock.json" not in bundle.included_files
    assert "app/auth.py" in bundle.included_files
    assert bundle.is_partial is True


async def test_process_pr_files_and_analyzer_track_tokens_saved(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.schemas.scan import SecurityScanResponse
    from app.services.ai_analyzer import SecurityAnalysisService

    noisy_patch = "@@ -1 +1 @@\n+" + ("lock_entry\n" * 20)
    code_patch = "@@ -1 +1 @@\n+const ok = true;"
    files = [
        {"filename": "yarn.lock", "status": "modified", "patch": noisy_patch},
        {"filename": "assets/icon.svg", "status": "added", "patch": "@@ -1 +1 @@\n+<svg/>"},
        {
            "filename": "dist/app.min.js",
            "status": "modified",
            "patch": "@@ -1 +1 @@\n+!function(){}",
        },
        {"filename": "src/handler.ts", "status": "modified", "patch": code_patch},
    ]

    bundle = process_pr_files(files)
    assert bundle.included_files == ["src/handler.ts"]
    assert set(bundle.skipped_files) == {"yarn.lock", "assets/icon.svg", "dist/app.min.js"}
    assert bundle.original_length > bundle.filtered_length
    assert bundle.tokens_saved == (bundle.original_length - bundle.filtered_length + 2) // 4
    assert bundle.tokens_saved > 0
    assert "yarn.lock" not in bundle.annotated_diff

    captured_prompts: list[str] = []
    analyzer = SecurityAnalysisService()

    def _fake_gemini(**kwargs: object) -> str:
        captured_prompts.append(str(kwargs["user_prompt"]))
        return SecurityScanResponse(
            summary="Clean change.", findings=[], total_findings=0
        ).model_dump_json()

    monkeypatch.setattr(analyzer, "_invoke_gemini_sync", _fake_gemini)
    review, _fps = await analyzer.analyze_github_pr(
        plaintext_api_key="test-key",
        repo_full_name="alice/demo-app",
        pr_number=12,
        annotated_diff=bundle.annotated_diff,
        raw_diff_text=bundle.raw_diff_text,
        valid_lines_by_file=bundle.valid_lines_by_file,
        diff_text_by_file=bundle.diff_text_by_file,
        is_partial=bundle.is_partial,
        tokens_saved=bundle.tokens_saved,
    )
    assert len(captured_prompts) == 1
    assert "yarn.lock" not in captured_prompts[0]
    assert "src/handler.ts" in captured_prompts[0]
    assert review.tokens_saved == bundle.tokens_saved
