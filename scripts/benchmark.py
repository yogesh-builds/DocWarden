import argparse
import json
import time
from pathlib import Path

from rich.console import Console
from rich.table import Table

from docwarden.core.ast_analyzer import analyze_path
from docwarden.core.llm_engine import OllamaEngine
from docwarden.core.validator import generate_and_validate

console = Console()


def benchmark_repo(
    repo_dir: Path,
    engine: OllamaEngine,
    limit: int,
) -> dict:
    """Run generation + validation across functions in a repository."""
    functions = analyze_path(repo_dir)
    # Skip test files so we benchmark real library code
    lib_functions = [
        fn for fn in functions if "test" not in Path(fn.file_path).parts and not fn.name.startswith("test_")
    ]
    targets = lib_functions[:limit] if limit > 0 else lib_functions

    passed_1 = 0
    fixed_2 = 0
    rejected = 0
    hallucination_examples: list[dict] = []

    start = time.perf_counter()
    for idx, fn in enumerate(targets, start=1):
        res = generate_and_validate(fn, engine)
        if res.attempt_1_valid:
            passed_1 += 1
        elif res.accepted:
            fixed_2 += 1
            hallucination_examples.append(
                {
                    "function": fn.qualname,
                    "caught_attempt_1": res.hallucinated_params_attempt_1,
                    "fixed_on_retry": True,
                }
            )
        else:
            rejected += 1
            hallucination_examples.append(
                {
                    "function": fn.qualname,
                    "caught_attempt_1": res.hallucinated_params_attempt_1,
                    "still_hallucinated_attempt_2": res.hallucinated_params_attempt_2,
                    "fixed_on_retry": False,
                }
            )

        if idx % 10 == 0 or idx == len(targets):
            console.print(
                f"  [{repo_dir.name}] {idx}/{len(targets)} — "
                f"pass1={passed_1}, fixed2={fixed_2}, rejected={rejected}"
            )

    elapsed = round(time.perf_counter() - start, 1)
    total = len(targets)
    a1_rate = round(((total - passed_1) / total) * 100, 2) if total else 0.0
    final_rate = round((rejected / total) * 100, 2) if total else 0.0

    return {
        "repo": repo_dir.name,
        "total_functions": total,
        "passed_attempt_1": passed_1,
        "fixed_on_retry": fixed_2,
        "rejected": rejected,
        "attempt_1_hallucination_pct": a1_rate,
        "final_hallucination_pct": final_rate,
        "elapsed_seconds": elapsed,
        "sample_catches": hallucination_examples[:10],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark DocWarden across local OSS repos.")
    parser.add_argument("repos", nargs="+", help="Paths to cloned Python repositories.")
    parser.add_argument("--model", default="qwen2.5-coder:3b", help="Local Ollama model.")
    parser.add_argument(
        "--limit-per-repo",
        type=int,
        default=140,
        help="Max library functions per repo (140 x 3 = 420 functions).",
    )
    parser.add_argument(
        "--output",
        default="benchmark_results.json",
        help="Output JSON report path.",
    )
    args = parser.parse_args()

    engine = OllamaEngine(model=args.model)
    repo_reports = []

    for repo_arg in args.repos:
        repo_path = Path(repo_arg)
        if not repo_path.exists():
            console.print(f"[red]Skipping missing path:[/red] {repo_path}")
            continue
        console.print(f"\n[bold cyan]Benchmarking {repo_path.name}[/bold cyan] with {args.model}...")
        repo_reports.append(benchmark_repo(repo_path, engine, limit=args.limit_per_repo))

    total_fns = sum(r["total_functions"] for r in repo_reports)
    total_p1 = sum(r["passed_attempt_1"] for r in repo_reports)
    total_f2 = sum(r["fixed_on_retry"] for r in repo_reports)
    total_rej = sum(r["rejected"] for r in repo_reports)

    overall_a1 = round(((total_fns - total_p1) / total_fns) * 100, 2) if total_fns else 0.0
    overall_final = round((total_rej / total_fns) * 100, 2) if total_fns else 0.0

    summary = {
        "model": args.model,
        "total_functions": total_fns,
        "passed_attempt_1": total_p1,
        "fixed_on_retry": total_f2,
        "rejected": total_rej,
        "attempt_1_hallucination_pct": overall_a1,
        "final_hallucination_pct": overall_final,
        "repos": repo_reports,
    }

    Path(args.output).write_text(json.dumps(summary, indent=2), encoding="utf-8")

    table = Table(title=f"DocWarden Benchmark Summary ({args.model})")
    table.add_column("Repo", style="cyan")
    table.add_column("Functions", justify="right")
    table.add_column("Attempt 1 Halluc. %", justify="right", style="yellow")
    table.add_column("Post-Retry Halluc. %", justify="right", style="green")
    table.add_column("Time (s)", justify="right")

    for r in repo_reports:
        table.add_row(
            r["repo"],
            str(r["total_functions"]),
            f"{r['attempt_1_hallucination_pct']}%",
            f"{r['final_hallucination_pct']}%",
            str(r["elapsed_seconds"]),
        )
    table.add_row(
        "[bold]OVERALL[/bold]",
        f"[bold]{total_fns}[/bold]",
        f"[bold]{overall_a1}%[/bold]",
        f"[bold]{overall_final}%[/bold]",
        "-",
    )

    console.print("\n", table)
    console.print(f"[dim]Saved full report to {args.output}[/dim]")


if __name__ == "__main__":
    main()