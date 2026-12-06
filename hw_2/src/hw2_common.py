"""Общие вызовы dbt и чтение batch_id для DAG ДЗ2."""

import json
import subprocess

ALLOWED_BATCHES = ("batch_001", "batch_002")
DBT = "/opt/dbt-venv/bin/dbt"


def batch_id_from_context() -> str:
    from airflow.operators.python import get_current_context

    batch_id = get_current_context()["params"]["batch_id"]
    if batch_id not in ALLOWED_BATCHES:
        raise ValueError(f"Неизвестный batch_id: {batch_id}")
    return batch_id


def run_dbt(args: list[str]) -> None:
    command = [
        DBT,
        *args,
        "--profiles-dir",
        "/app/dbt",
        "--target-path",
        "/var/dbt/target",
        "--log-path",
        "/var/dbt/logs",
    ]
    completed = subprocess.run(
        command,
        cwd="/app/dbt",
        capture_output=True,
        text=True,
        check=False,
    )
    print(completed.stdout)
    print(completed.stderr)
    if completed.returncode != 0:
        raise RuntimeError(
            f"Команда {' '.join(command)} завершилась с кодом {completed.returncode}"
        )


def dbt_vars(batch_id: str) -> str:
    return json.dumps({"batch_id": batch_id})
