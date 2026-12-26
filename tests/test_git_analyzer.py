import subprocess
from pathlib import Path

from docwarden.core.git_analyzer import (
    extract_commits,
    find_git_root,
    generate_changelog_markdown,
    get_file_git_context,
)


def _run_git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _create_dummy_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "dummy_repo"
    repo.mkdir()
    _run_git(repo, "init")
    _run_git(repo, "config", "user.name", "Test Dev")
    _run_git(repo, "config", "user.email", "dev@example.com")

    app_file = repo / "app.py"
    app_file.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    _run_git(repo, "add", "app.py")
    _run_git(repo, "commit", "-m", "feat: add initial math helper")

    app_file.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    _run_git(repo, "add", "app.py")
    _run_git(repo, "commit", "-m", "fix: add type hints to add()")

    readme = repo / "README.md"
    readme.write_text("# Dummy Repo\n", encoding="utf-8")
    _run_git(repo, "add", "README.md")
    _run_git(repo, "commit", "-m", "docs: add project readme")

    return repo


def test_find_git_root_and_non_git_folder(tmp_path: Path):
    repo = _create_dummy_repo(tmp_path)
    assert find_git_root(repo / "app.py") == repo.resolve()

    outside = tmp_path / "not_a_repo"
    outside.mkdir()
    assert find_git_root(outside) is None


def test_get_file_git_context_only_returns_commits_for_that_file(tmp_path: Path):
    repo = _create_dummy_repo(tmp_path)
    context = get_file_git_context(repo / "app.py")

    assert context is not None
    assert "fix: add type hints to add()" in context
    assert "feat: add initial math helper" in context
    assert "docs: add project readme" not in context


def test_extract_commits_and_categorization(tmp_path: Path):
    repo = _create_dummy_repo(tmp_path)
    commits = extract_commits(repo)

    assert len(commits) == 3
    categories = {c.subject: c.category for c in commits}
    assert categories == {
        "feat: add initial math helper": "feat",
        "fix: add type hints to add()": "fix",
        "docs: add project readme": "docs",
    }


def test_generate_changelog_markdown(tmp_path: Path):
    repo = _create_dummy_repo(tmp_path)
    md = generate_changelog_markdown(repo)

    assert "# Changelog" in md
    assert "## Features" in md
    assert "## Bug Fixes" in md
    assert "## Documentation" in md
    assert "feat: add initial math helper" in md