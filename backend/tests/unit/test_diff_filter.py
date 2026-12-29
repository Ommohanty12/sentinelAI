from app.services.diff_filter import estimate_tokens_saved, filter_raw_diff, is_noisy_file


def test_is_noisy_file_matches_lockfiles_assets_minified_and_build_dirs() -> None:
    noisy_paths = [
        "package-lock.json",
        "frontend/yarn.lock",
        "apps/web/pnpm-lock.yaml",
        "assets/logo.svg",
        "public/banner.png",
        "photos/avatar.jpg",
        "static/vendor.min.js",
        "static/app.js.map",
        "dist/index.js",
        "frontend/build/chunk.js",
        "node_modules/lodash/index.js",
    ]
    for path in noisy_paths:
        assert is_noisy_file(path) is True, f"Expected {path} to be filtered"

    code_paths = [
        "src/auth/login.ts",
        "backend/app/main.py",
        "README.md",
        "src/components/build-card.tsx",
    ]
    for path in code_paths:
        assert is_noisy_file(path) is False, f"Expected {path} to be kept"


def test_estimate_tokens_saved_matches_round_half_up() -> None:
    assert estimate_tokens_saved(100, 100) == 0
    assert estimate_tokens_saved(101, 100) == 0  # 0.25 -> 0
    assert estimate_tokens_saved(102, 100) == 1  # 0.5 -> 1
    assert estimate_tokens_saved(103, 100) == 1  # 0.75 -> 1
    assert estimate_tokens_saved(104, 100) == 1  # 1.0 -> 1
    assert estimate_tokens_saved(50, 100) == 0


def test_filter_raw_diff_strips_noisy_sections_and_reports_savings() -> None:
    raw_diff = (
        "diff --git a/package-lock.json b/package-lock.json\n"
        "index 111..222 100644\n"
        "--- a/package-lock.json\n"
        "+++ b/package-lock.json\n"
        "@@ -1 +1 @@\n"
        "+{\n"
        "diff --git a/dist/bundle.min.js b/dist/bundle.min.js\n"
        "--- a/dist/bundle.min.js\n"
        "+++ b/dist/bundle.min.js\n"
        "@@ -1 +1 @@\n"
        "+console.log(1)\n"
        "diff --git a/src/app.ts b/src/app.ts\n"
        "--- a/src/app.ts\n"
        "+++ b/src/app.ts\n"
        "@@ -1 +1 @@\n"
        "+export const x = 1;\n"
    )
    result = filter_raw_diff(raw_diff)
    assert result.included_files == ["src/app.ts"]
    assert result.skipped_files == ["package-lock.json", "dist/bundle.min.js"]
    assert "package-lock.json" not in result.cleaned_diff
    assert "dist/bundle.min.js" not in result.cleaned_diff
    assert "export const x = 1;" in result.cleaned_diff
    assert result.original_length == len(raw_diff)
    assert result.filtered_length == len(result.cleaned_diff)
    expected_saved = (result.original_length - result.filtered_length + 2) // 4
    assert result.tokens_saved == expected_saved
    assert result.tokens_saved > 0
