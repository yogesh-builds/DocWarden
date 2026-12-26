from collections import defaultdict
from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from docwarden.core.docs_builder import build_mkdocs_site
from docwarden.core.drift_detector import detect_path_drift
from docwarden.core.git_analyzer import (
    generate_changelog_markdown,
    get_file_git_context,
)
from docwarden.core.llm_engine import OllamaEngine
from docwarden.core.patcher import patch_file
from docwarden.core.validator import generate_and_validate

app = typer.Typer(
    name="docwarden",
    help="Local-first AI Python documentation generator and drift detector.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def check(path: str = typer.Argument(".", help="Path to Python file or directory.")):
    """Check for docstring drift against function signatures."""
    functions, issues = detect_path_drift(path)

    if not functions:
        console.print(f"[yellow]No Python functions found in '{path}'.[/yellow]")
        raise typer.Exit(code=0)

    if not issues:
        console.print(
            f"[bold green]OK:[/bold green] Scanned {len(functions)} function(s) in '{path}'. No drift detected."
        )
        raise typer.Exit(code=0)

    table = Table(
        title=f"DocWarden Drift Report ({len(issues)} issue(s) across {len(functions)} function(s))"
    )
    table.add_column("File:Line", style="cyan")
    table.add_column("Function", style="magenta")
    table.add_column("Issue", style="yellow")
    table.add_column("Details")

    for issue in issues:
        table.add_row(
            f"{issue.file_path}:{issue.lineno}",
            issue.function_name,
            issue.issue_type,
            issue.message,
        )

    console.print(table)
    raise typer.Exit(code=1)


@app.command()
def generate(
    path: str = typer.Argument(".", help="Path to Python file or directory."),
    model: str = typer.Option("qwen2.5-coder:3b", "--model", "-m", help="Local Ollama model name."),
    limit: int = typer.Option(3, "--limit", "-l", help="Max drifted functions to process (0 = all)."),
    write: bool = typer.Option(False, "--write", "-w", help="Write accepted docstrings back into .py files."),
):
    """Generate and validate docstrings for drifted functions using local Ollama."""
    functions, issues = detect_path_drift(path)
    drifted_keys = {(i.file_path, i.function_name, i.lineno) for i in issues}
    targets = [fn for fn in functions if (fn.file_path, fn.qualname, fn.lineno) in drifted_keys]

    if not targets:
        console.print(f"[bold green]OK:[/bold green] No drifted functions found in '{path}'.")
        raise typer.Exit(code=0)

    if limit > 0:
        targets = targets[:limit]

    engine = OllamaEngine(model=model)
    git_context_cache: dict[str, str | None] = {}
    updates_by_file: dict[str, dict[int, str]] = defaultdict(dict)
    passed_1 = 0
    passed_2 = 0
    failed = 0

    for fn in targets:
        if fn.file_path not in git_context_cache:
            git_context_cache[fn.file_path] = get_file_git_context(fn.file_path)

        console.print(
            f"\n[cyan]Generating for[/cyan] [bold]{fn.qualname}[/bold] ({fn.file_path}:{fn.lineno})..."
        )
        result = generate_and_validate(fn, engine, git_context=git_context_cache[fn.file_path])

        if result.attempt_1_valid:
            passed_1 += 1
            status = "[bold green]PASS (Attempt 1)[/bold green]"
        elif result.accepted:
            passed_2 += 1
            status = f"[bold yellow]FIXED (Attempt 2 — caught {result.hallucinated_params_attempt_1})[/bold yellow]"
        else:
            failed += 1
            status = f"[bold red]REJECTED (still hallucinated {result.hallucinated_params_attempt_2})[/bold red]"

        if result.accepted and result.new_docstring:
            updates_by_file[fn.file_path][fn.lineno] = result.new_docstring

        body = result.new_docstring or "(No valid docstring accepted)"
        console.print(Panel(body, title=f"{fn.qualname} — {status}", border_style="blue"))

    if write and updates_by_file:
        patched_files = 0
        for file_path, file_updates in updates_by_file.items():
            if patch_file(file_path, file_updates):
                patched_files += 1
        console.print(f"\n[bold green]Patched {patched_files} file(s) on disk.[/bold green]")
    elif not write and updates_by_file:
        console.print("\n[dim]Preview mode: re-run with --write to apply accepted docstrings.[/dim]")

    console.print(
        f"\n[bold]Summary ({model}):[/bold] "
        f"{passed_1} passed 1st try | {passed_2} fixed on retry | {failed} rejected"
    )


@app.command()
def changelog(
    path: str = typer.Argument(".", help="Path inside a Git repository."),
    limit: int = typer.Option(50, "--limit", "-l", help="Maximum number of recent commits to include."),
    output: str | None = typer.Option(None, "--output", "-o", help="Optional file path to write CHANGELOG.md."),
):
    """Generate a Markdown changelog from Git commit history."""
    md = generate_changelog_markdown(path, max_commits=limit)

    if output:
        out_path = Path(output)
        out_path.write_text(md, encoding="utf-8")
        console.print(f"[bold green]Wrote changelog to[/bold green] {out_path}")
    else:
        console.print(Markdown(md))


@app.command()
def docs(
    source: str = typer.Argument(".", help="Path to Python source directory."),
    output: str = typer.Option(".", "--output", "-o", help="Output directory for mkdocs.yml and docs/."),
    site_name: str = typer.Option("DocWarden Docs", "--site-name", help="Title for the MkDocs site."),
):
    """Generate an MkDocs documentation site (mkdocs.yml, API pages, and changelog)."""
    written = build_mkdocs_site(source_path=source, output_dir=output, site_name=site_name)
    console.print(f"[bold green]Generated {len(written)} MkDocs file(s)[/bold green] in '{output}'.")
    console.print("[dim]Run 'mkdocs serve' inside the output directory to preview the site.[/dim]")


@app.command()
def ui(
    host: str = typer.Option("127.0.0.1", "--host", help="Host interface to bind."),
    port: int = typer.Option(8000, "--port", "-p", help="Port to serve the local API and dashboard."),
):
    """Launch the local DocWarden web dashboard and REST API."""
    import uvicorn

    console.print(f"[bold cyan]DocWarden UI[/bold cyan] running at http://{host}:{port}")
    uvicorn.run("docwarden.web.server:app", host=host, port=port, reload=False)

@app.command()
def version():
    """Show the current DocWarden version."""
    console.print("docwarden v0.1.0")


if __name__ == "__main__":
    app()