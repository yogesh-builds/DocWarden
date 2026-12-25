import typer        #Typer converts python functions into CLI commands automatically
from rich.console import Console        #rich adds colors to terminal output  

app = typer.Typer(
    name="docwarden",
    help="Local-first AI Python documentation generator and drift detector.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def check(path: str = typer.Argument(".", help="Path to Python file or directory.")):
    """Check for docstring drift against function signatures."""
    console.print(f"[bold cyan]DocWarden[/bold cyan] scanning: {path}")


@app.command()
def version():
    """Show the current DocWarden version."""
    console.print("docwarden v0.1.0")


if __name__ == "__main__":
    app()