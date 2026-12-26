from pathlib import Path

from fastapi.testclient import TestClient

from docwarden.db.storage import DocWardenStorage
from docwarden.models import DriftIssue, GenerationResult
from docwarden.web.server import create_app


def test_storage_persists_runs_and_computes_hallucination_metrics(tmp_path: Path):
    db = DocWardenStorage(db_path=tmp_path / "state.db")

    issue = DriftIssue(
        file_path="app.py",
        function_name="foo",
        lineno=1,
        issue_type="missing_docstring",
        message="Function has no docstring.",
    )
    run_id = db.save_scan_run(repo_path=str(tmp_path), total_functions=4, issues=[issue])

    logs = [
        GenerationResult(
            file_path="app.py",
            function_name="f1",
            lineno=1,
            model_name="qwen2.5-coder:3b",
            new_docstring="Doc 1",
            attempt_1_valid=True,
            accepted=True,
        ),
        GenerationResult(
            file_path="app.py",
            function_name="f2",
            lineno=5,
            model_name="qwen2.5-coder:3b",
            new_docstring="Doc 2",
            attempt_1_valid=True,
            accepted=True,
        ),
        GenerationResult(
            file_path="app.py",
            function_name="f3",
            lineno=10,
            model_name="qwen2.5-coder:3b",
            new_docstring="Doc 3 fixed",
            attempt_1_valid=False,
            attempt_2_valid=True,
            hallucinated_params_attempt_1=["fake_arg"],
            accepted=True,
        ),
        GenerationResult(
            file_path="app.py",
            function_name="f4",
            lineno=15,
            model_name="qwen2.5-coder:3b",
            new_docstring=None,
            attempt_1_valid=False,
            attempt_2_valid=False,
            hallucinated_params_attempt_1=["x"],
            hallucinated_params_attempt_2=["y"],
            accepted=False,
        ),
    ]
    db.save_generation_logs(run_id=run_id, results=logs, applied=True)

    metrics = db.get_metrics_summary()
    assert metrics["total_generated"] == 4
    assert metrics["passed_attempt_1"] == 2
    assert metrics["fixed_on_retry"] == 1
    assert metrics["rejected"] == 1
    assert metrics["attempt_1_hallucination_pct"] == 50.0
    assert metrics["final_hallucination_pct"] == 25.0

    details = db.get_run_details(run_id)
    assert details is not None
    assert len(details["drift_issues"]) == 1
    assert len(details["generation_logs"]) == 4


def test_fastapi_scan_runs_and_metrics_endpoints(tmp_path: Path):
    sample_file = tmp_path / "demo.py"
    sample_file.write_text("def greet(name: str) -> str:\n    return name\n", encoding="utf-8")

    app = create_app(db_path=tmp_path / "api_state.db")
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200

    scan_resp = client.post("/api/scan", json={"path": str(sample_file)})
    assert scan_resp.status_code == 200
    body = scan_resp.json()
    assert body["total_functions"] == 1
    assert body["drifted_count"] == 1

    runs_resp = client.get("/api/runs")
    assert runs_resp.status_code == 200
    assert len(runs_resp.json()) == 1

    run_detail = client.get(f"/api/runs/{body['run_id']}")
    assert run_detail.status_code == 200
    assert len(run_detail.json()["drift_issues"]) == 1

    metrics_resp = client.get("/api/metrics")
    assert metrics_resp.status_code == 200
    assert metrics_resp.json()["total_generated"] == 0