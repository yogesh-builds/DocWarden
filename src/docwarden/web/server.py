import ollama
from collections import defaultdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from docwarden.core.drift_detector import detect_path_drift
from docwarden.core.git_analyzer import (
    extract_commits,
    generate_changelog_markdown,
    get_file_git_context,
)
from docwarden.core.llm_engine import OllamaEngine
from docwarden.core.patcher import patch_file
from docwarden.core.validator import generate_and_validate
from docwarden.db.storage import DocWardenStorage

STATIC_DIR = Path(__file__).parent / "static"


class ScanRequest(BaseModel):
    path: str = "."


class GenerateRequest(BaseModel):
    path: str = "."
    model: str = "qwen2.5-coder:3b"
    limit: int = 5
    write: bool = False


def create_app(db_path: str | Path = ".docwarden/state.db") -> FastAPI:
    """Create and configure the local DocWarden FastAPI application."""
    app = FastAPI(title="DocWarden Local API", version="0.1.0")
    storage = DocWardenStorage(db_path=db_path)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": "0.1.0"}

    @app.post("/api/scan")
    def scan(req: ScanRequest) -> dict:
        target = Path(req.path)
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"Path not found: {req.path}")

        functions, issues = detect_path_drift(target)
        run_id = storage.save_scan_run(
            repo_path=str(target.resolve()),
            total_functions=len(functions),
            issues=issues,
        )
        return {
            "run_id": run_id,
            "total_functions": len(functions),
            "drifted_count": len(issues),
            "issues": [i.model_dump() for i in issues],
        }

    @app.post("/api/generate")
    def generate(req: GenerateRequest) -> dict:
        target = Path(req.path)
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"Path not found: {req.path}")

        functions, issues = detect_path_drift(target)
        run_id = storage.save_scan_run(
            repo_path=str(target.resolve()),
            total_functions=len(functions),
            issues=issues,
            model_name=req.model,
        )

        drifted_keys = {(i.file_path, i.function_name, i.lineno) for i in issues}
        targets = [fn for fn in functions if (fn.file_path, fn.qualname, fn.lineno) in drifted_keys]
        if req.limit > 0:
            targets = targets[: req.limit]

        engine = OllamaEngine(model=req.model)
        git_cache: dict[str, str | None] = {}
        updates_by_file: dict[str, dict[int, str]] = defaultdict(dict)
        results = []

        try:
            for fn in targets:
                if fn.file_path not in git_cache:
                    git_cache[fn.file_path] = get_file_git_context(fn.file_path)
                res = generate_and_validate(fn, engine, git_context=git_cache[fn.file_path])
                results.append(res)
                if res.accepted and res.new_docstring:
                    updates_by_file[fn.file_path][fn.lineno] = res.new_docstring
        except ConnectionError:
            raise HTTPException(
                status_code=503,
                detail="Cannot connect to local Ollama. Start Ollama (`ollama serve`) and try again.",
            )
        except ollama.ResponseError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Ollama error for model '{req.model}': {exc.error}",
            )
        
        patched_files = 0
        if req.write and updates_by_file:
            for file_path, file_updates in updates_by_file.items():
                if patch_file(file_path, file_updates):
                    patched_files += 1

        storage.save_generation_logs(run_id=run_id, results=results, applied=req.write)

        return {
            "run_id": run_id,
            "processed": len(results),
            "patched_files": patched_files,
            "results": [r.model_dump() for r in results],
        }

    @app.get("/api/runs")
    def list_runs(limit: int = 20) -> list[dict]:
        return storage.list_runs(limit=limit)

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: int) -> dict:
        details = storage.get_run_details(run_id)
        if details is None:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        return details

    @app.get("/api/metrics")
    def metrics() -> dict:
        return storage.get_metrics_summary()

    @app.get("/api/changelog")
    def changelog(path: str = ".", limit: int = 50) -> dict:
        commits = extract_commits(path, max_commits=limit)
        markdown = generate_changelog_markdown(path, max_commits=limit)
        return {
            "commits": [c.model_dump() for c in commits],
            "markdown": markdown,
        }

    if (STATIC_DIR / "index.html").exists():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

    return app


app = create_app()