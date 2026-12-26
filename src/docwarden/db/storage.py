import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from docwarden.models import DriftIssue, GenerationResult


class DocWardenStorage:
    """Local SQLite persistence for scan runs, drift issues, and validation metrics."""

    def __init__(self, db_path: str | Path = ".docwarden/state.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        """Create tables if they do not already exist."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scan_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    repo_path TEXT NOT NULL,
                    model_name TEXT,
                    timestamp TEXT NOT NULL,
                    total_functions INTEGER NOT NULL,
                    drifted_count INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS drift_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    file_path TEXT NOT NULL,
                    function_name TEXT NOT NULL,
                    lineno INTEGER NOT NULL,
                    issue_type TEXT NOT NULL,
                    param_name TEXT,
                    message TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES scan_runs(id)
                );

                CREATE TABLE IF NOT EXISTS generation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    file_path TEXT NOT NULL,
                    function_name TEXT NOT NULL,
                    lineno INTEGER NOT NULL,
                    model_name TEXT NOT NULL,
                    attempt_1_valid INTEGER NOT NULL,
                    attempt_2_valid INTEGER,
                    hallucinated_params_attempt_1 TEXT NOT NULL,
                    hallucinated_params_attempt_2 TEXT NOT NULL,
                    old_docstring TEXT,
                    new_docstring TEXT,
                    accepted INTEGER NOT NULL,
                    applied INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (run_id) REFERENCES scan_runs(id)
                );
                """
            )

    def save_scan_run(
        self,
        repo_path: str,
        total_functions: int,
        issues: list[DriftIssue],
        model_name: str | None = None,
    ) -> int:
        """Persist a scan run and its drift issues, returning the new run_id."""
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scan_runs (repo_path, model_name, timestamp, total_functions, drifted_count)
                VALUES (?, ?, ?, ?, ?)
                """,
                (repo_path, model_name, timestamp, total_functions, len(issues)),
            )
            run_id = int(cur.lastrowid)
            conn.executemany(
                """
                INSERT INTO drift_issues (run_id, file_path, function_name, lineno, issue_type, param_name, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        i.file_path,
                        i.function_name,
                        i.lineno,
                        i.issue_type,
                        i.param_name,
                        i.message,
                    )
                    for i in issues
                ],
            )
        return run_id

    def save_generation_logs(
        self,
        run_id: int,
        results: list[GenerationResult],
        applied: bool = False,
    ) -> None:
        """Persist LLM generation and validation outcomes for a scan run."""
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO generation_logs (
                    run_id, file_path, function_name, lineno, model_name,
                    attempt_1_valid, attempt_2_valid,
                    hallucinated_params_attempt_1, hallucinated_params_attempt_2,
                    old_docstring, new_docstring, accepted, applied
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        r.file_path,
                        r.function_name,
                        r.lineno,
                        r.model_name,
                        int(r.attempt_1_valid),
                        None if r.attempt_2_valid is None else int(r.attempt_2_valid),
                        json.dumps(r.hallucinated_params_attempt_1),
                        json.dumps(r.hallucinated_params_attempt_2),
                        r.old_docstring,
                        r.new_docstring,
                        int(r.accepted),
                        int(applied and r.accepted),
                    )
                    for r in results
                ],
            )

    def list_runs(self, limit: int = 20) -> list[dict]:
        """Return recent scan runs ordered newest first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scan_runs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_run_details(self, run_id: int) -> dict | None:
        """Return a single scan run along with its drift issues and generation logs."""
        with self._connect() as conn:
            run = conn.execute("SELECT * FROM scan_runs WHERE id = ?", (run_id,)).fetchone()
            if run is None:
                return None

            issues = conn.execute(
                "SELECT * FROM drift_issues WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
            logs = conn.execute(
                "SELECT * FROM generation_logs WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()

        parsed_logs = []
        for row in logs:
            item = dict(row)
            item["attempt_1_valid"] = bool(item["attempt_1_valid"])
            item["attempt_2_valid"] = (
                None if item["attempt_2_valid"] is None else bool(item["attempt_2_valid"])
            )
            item["accepted"] = bool(item["accepted"])
            item["applied"] = bool(item["applied"])
            item["hallucinated_params_attempt_1"] = json.loads(
                item["hallucinated_params_attempt_1"]
            )
            item["hallucinated_params_attempt_2"] = json.loads(
                item["hallucinated_params_attempt_2"]
            )
            parsed_logs.append(item)

        return {
            "run": dict(run),
            "drift_issues": [dict(r) for r in issues],
            "generation_logs": parsed_logs,
        }

    def get_metrics_summary(self) -> dict:
        """Compute aggregate hallucination and validation metrics across all runs."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_generated,
                    SUM(CASE WHEN attempt_1_valid = 1 THEN 1 ELSE 0 END) AS passed_attempt_1,
                    SUM(CASE WHEN attempt_1_valid = 0 AND accepted = 1 THEN 1 ELSE 0 END) AS fixed_on_retry,
                    SUM(CASE WHEN accepted = 0 THEN 1 ELSE 0 END) AS rejected
                FROM generation_logs
                """
            ).fetchone()

        total = row["total_generated"] or 0
        passed_1 = row["passed_attempt_1"] or 0
        fixed_2 = row["fixed_on_retry"] or 0
        rejected = row["rejected"] or 0

        attempt_1_hallucination_pct = round(((total - passed_1) / total) * 100, 2) if total else 0.0
        final_hallucination_pct = round((rejected / total) * 100, 2) if total else 0.0

        return {
            "total_generated": total,
            "passed_attempt_1": passed_1,
            "fixed_on_retry": fixed_2,
            "rejected": rejected,
            "attempt_1_hallucination_pct": attempt_1_hallucination_pct,
            "final_hallucination_pct": final_hallucination_pct,
        }