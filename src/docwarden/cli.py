import typer
from rich.console import Console
from rich.table import Table

from docwarden.core.drift_detector import detect_path_drift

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

    table = Table(title=f"DocWarden Drift Report ({len(issues)} issue(s) across {len(functions)} function(s))")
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
def version():
    """Show the current DocWarden version."""
    console.print("docwarden v0.1.0")


if __name__ == "__main__":
    app()