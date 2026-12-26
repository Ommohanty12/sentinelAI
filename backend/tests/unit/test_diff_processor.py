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
