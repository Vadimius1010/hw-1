"""Создаёт Connection к хранилищу из переменных окружения."""

import json
import os

from airflow.models import Connection
from airflow.utils.session import create_session

connection = Connection(
    conn_id="hw2_postgres",
    conn_type="postgres",
    host=os.environ["POSTGRES_HOST"],
    port=int(os.environ["POSTGRES_PORT"]),
    schema=os.environ["POSTGRES_DB"],
    login=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    extra=json.dumps({"connect_timeout": 10}),
)

with create_session() as session:
    existing = session.query(Connection).filter(Connection.conn_id == connection.conn_id).one_or_none()
    if existing is None:
        session.add(connection)
    print(f"Connection ready: {connection.conn_id}")
