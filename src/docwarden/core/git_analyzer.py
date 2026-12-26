import re
from pathlib import Path

from pydriller import Repository

from docwarden.models import CommitCategory, CommitInfo

CATEGORY_HEADERS: dict[CommitCategory, str] = {
    "feat": "Features",
    "fix": "Bug Fixes",
    "refactor": "Refactoring",
    "docs": "Documentation",
    "other": "Other Changes",
}

CONVENTIONAL_RE = re.compile(r"^(feat|fix|refactor|docs)(?:\([^)]+\))?!?:\s*", re.IGNORECASE)


def find_git_root(path: str | Path) -> Path | None:
    """Walk upward from path to locate the nearest directory containing a .git folder."""
    current = Path(path).resolve()
    if current.is_file():
        current = current.parent

    for directory in (current, *current.parents):
        if (directory / ".git").exists():
            return directory
    return None


def _classify_commit(subject: str) -> CommitCategory:
    match = CONVENTIONAL_RE.match(subject.strip())
    if match:
        return match.group(1).lower()  # type: ignore[return-value]
    return "other"


def get_file_git_context(file_path: str | Path, max_commits: int = 5) -> str | None:
    """Return a concise summary of recent commits touching a file for LLM prompt context."""
    target = Path(file_path).resolve()
    repo_root = find_git_root(target)
    if repo_root is None:
        return None

    try:
        rel_path = target.relative_to(repo_root).as_posix()
    except ValueError:
        return None

    lines: list[str] = []
    repo = Repository(str(repo_root), filepath=rel_path, order="reverse")
    for commit in repo.traverse_commits():
        date_str = commit.committer_date.strftime("%Y-%m-%d")
        subject = commit.msg.splitlines()[0].strip()
        lines.append(f"- [{date_str}] {subject}")
        if len(lines) >= max_commits:
            break

    return "\n".join(lines) if lines else None


def extract_commits(path: str | Path, max_commits: int = 50) -> list[CommitInfo]:
    """Extract and categorize recent commits from the Git repository containing path."""
    repo_root = find_git_root(path)
    if repo_root is None:
        return []

    commits: list[CommitInfo] = []
    repo = Repository(str(repo_root), order="reverse")
    for commit in repo.traverse_commits():
        subject = commit.msg.splitlines()[0].strip() if commit.msg else "(no message)"
        modified = [m.new_path or m.old_path or m.filename for m in commit.modified_files]
        commits.append(
            CommitInfo(
                hash=commit.hash,
                short_hash=commit.hash[:7],
                date=commit.committer_date.strftime("%Y-%m-%d"),
                author=commit.author.name,
                subject=subject,
                category=_classify_commit(subject),
                modified_files=modified,
            )
        )
        if len(commits) >= max_commits:
            break

    return commits


def generate_changelog_markdown(path: str | Path, max_commits: int = 50) -> str:
    """Build a grouped Markdown changelog from Git commit history."""
    commits = extract_commits(path, max_commits=max_commits)
    if not commits:
        return "# Changelog\n\nNo Git commits found.\n"

    grouped: dict[CommitCategory, list[CommitInfo]] = {cat: [] for cat in CATEGORY_HEADERS}
    for commit in commits:
        grouped[commit.category].append(commit)

    lines = ["# Changelog", ""]
    for category, heading in CATEGORY_HEADERS.items():
        entries = grouped[category]
        if not entries:
            continue
        lines.append(f"## {heading}")
        lines.append("")
        for c in entries:
            lines.append(f"- **{c.date}** (`{c.short_hash}`): {c.subject} — *{c.author}*")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"