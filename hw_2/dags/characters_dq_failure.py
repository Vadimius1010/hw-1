"""Отдельный запуск: дубль ключа должен уронить dbt-тест unique."""

from datetime import timedelta

import pendulum
from airflow.decorators import dag, task

from hw2_common import run_dbt

POSTGRES_CONN_ID = "hw2_postgres"


@dag(
    dag_id="characters_dq_failure",
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 0,
        "execution_timeout": timedelta(minutes=10),
    },
    tags=["hse", "hw2", "quality"],
)
def characters_dq_failure():
    @task
    def seed_duplicate() -> None:
        from airflow.providers.postgres.hooks.postgres import PostgresHook

        hook = PostgresHook(postgres_conn_id=POSTGRES_CONN_ID)
        with hook.get_conn() as conn:
            with conn.cursor() as cursor:
                cursor.execute("TRUNCATE dq.bad_rows")
                cursor.execute(
                    """
                    INSERT INTO dq.bad_rows (id, name, status) VALUES
                        (1, 'Duplicate Rick', 'Alive'),
                        (1, 'Duplicate Rick again', 'Alive')
                    """
                )
        run_dbt(["run", "--select", "characters_bad"])
        print("В dq.bad_rows две строки с id = 1")

    @task
    def dbt_test_unique() -> None:
        run_dbt(["test", "--select", "characters_bad"])

    seed_duplicate() >> dbt_test_unique()


characters_dq_failure()
