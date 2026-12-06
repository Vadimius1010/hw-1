"""Инкрементальная загрузка персонажей: STG -> ODS -> SCD2 -> проверки."""

import json
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.decorators import dag, task
from airflow.models.param import Param
from psycopg2.extras import Json, execute_values

from hw2_common import batch_id_from_context, dbt_vars, run_dbt

POSTGRES_CONN_ID = "hw2_postgres"
SAMPLE_DIR = Path("/opt/airflow/sample_data")


@dag(
    dag_id="characters_etl",
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    params={
        "batch_id": Param("batch_001", type="string", pattern=r"^batch_00[12]$"),
    },
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=30),
        "execution_timeout": timedelta(minutes=10),
    },
    tags=["hse", "hw2"],
)
def characters_etl():
    @task
    def extract_to_stg() -> str:
        from airflow.providers.postgres.hooks.postgres import PostgresHook

        batch_id = batch_id_from_context()
        path = SAMPLE_DIR / f"{batch_id}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Нет файла пакета: {path}")
        characters = json.loads(path.read_text(encoding="utf-8"))
        rows = [(batch_id, item["id"], Json(item)) for item in characters]
        hook = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID)
        with hook.get_conn() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) FROM stg.characters_raw WHERE batch_id = %s",
                    (batch_id,),
                )
                before = cursor.fetchone()[0]
                execute_values(
                    cursor,
                    """
                    INSERT INTO stg.characters_raw (batch_id, character_id, payload)
                    VALUES %s
                    ON CONFLICT (batch_id, character_id) DO NOTHING
                    """,
                    rows,
                    template="(%s, %s, %s)",
                )
                cursor.execute(
                    "SELECT COUNT(*) FROM stg.characters_raw WHERE batch_id = %s",
                    (batch_id,),
                )
                after = cursor.fetchone()[0]
        print(f"Пакет {batch_id}: в файле {len(rows)}, было {before}, стало {after}, вставлено {after - before}")
        return batch_id

    @task
    def dbt_run_ods(batch_id: str) -> str:
        run_dbt(["run", "--select", "ods.characters", "--vars", dbt_vars(batch_id)])
        return batch_id

    @task
    def dbt_snapshot_characters(batch_id: str) -> str:
        run_dbt(["snapshot", "--select", "characters_scd"])
        return batch_id

    @task
    def dbt_test(batch_id: str) -> str:
        run_dbt(["test", "--select", "ods.characters"])
        return batch_id

    @task
    def mark_batch_loaded(batch_id: str) -> None:
        from airflow.providers.postgres.hooks.postgres import PostgresHook

        hook = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID)
        with hook.get_conn() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO etl.batch_progress (batch_id, row_count)
                    SELECT batch_id, COUNT(*)
                    FROM stg.characters_raw
                    WHERE batch_id = %s
                    GROUP BY batch_id
                    ON CONFLICT (batch_id) DO UPDATE
                    SET row_count = EXCLUDED.row_count,
                        loaded_at = now()
                    """,
                    (batch_id,),
                )
        print(f"Пакет {batch_id} отмечен в etl.batch_progress")

    mark_batch_loaded(dbt_test(dbt_snapshot_characters(dbt_run_ods(extract_to_stg()))))


characters_etl()
