"""Runs SQL and loads rows, in a local DuckDB file or in BigQuery."""

import csv
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, Self

import duckdb
from google.api_core.exceptions import GoogleAPIError
from google.cloud import bigquery

from tech_trends.settings import (
    CLOUD_REGION,
    SQL_FOLDER,
    WAREHOUSE_FILE,
    read_bigquery_dataset,
)

BIGQUERY_TYPES = {str: "STRING", int: "INT64", datetime: "TIMESTAMP"}


class WarehouseError(Exception):
    """The database could not do what we asked."""


class Warehouse(Protocol):
    """What the pipeline and dashboard need from any database."""

    def run_file(
        self, name: str, parameters: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]: ...

    def replace_rows(
        self, table: str, columns: Sequence[str], rows: Iterable[Sequence]
    ) -> None: ...

    def __enter__(self) -> Self: ...

    def __exit__(self, *error: object) -> None: ...


def open_warehouse(read_only: bool = False) -> Warehouse:
    """Use BigQuery when a dataset is set, and the local DuckDB file otherwise."""
    dataset = read_bigquery_dataset()
    if dataset:
        return BigQueryWarehouse(bigquery.Client(location=CLOUD_REGION), dataset)
    return DuckDBWarehouse(WAREHOUSE_FILE, read_only)


class DuckDBWarehouse:
    def __init__(self, path: Path, read_only: bool = False) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._connection = duckdb.connect(str(path), read_only=read_only)
        except duckdb.Error as error:
            raise WarehouseError(str(error)) from error
        self._connection.execute("SET TimeZone = 'UTC'")
        if not read_only:
            self.run_file("duckdb_create_tables")

    def run_file(
        self, name: str, parameters: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Run a file from the sql folder and return the last statement's rows."""
        return self.query(read_sql(name), parameters)

    def query(self, sql: str, parameters: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        # Our SQL uses BigQuery's @name for parameters. DuckDB writes them as $name.
        try:
            for statement in self._connection.extract_statements(sql.replace("@", "$")):
                values = {name: (parameters or {})[name] for name in statement.named_parameters}
                self._connection.execute(statement, values)
        except duckdb.Error as error:
            self._undo_open_transaction()
            raise WarehouseError(str(error)) from error
        columns = [column[0] for column in self._connection.description or []]
        return [dict(zip(columns, row, strict=True)) for row in self._connection.fetchall()]

    def replace_rows(self, table: str, columns: Sequence[str], rows: Iterable[Sequence]) -> None:
        """Replace everything in a table. Loading a file is much faster than many inserts."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rows.csv"
            write_csv(path, columns, rows)
            self._connection.execute(f"DELETE FROM {table}")
            self._connection.execute(
                f"COPY {table} ({', '.join(columns)}) FROM '{path.as_posix()}' (FORMAT csv, HEADER)"
            )

    def _undo_open_transaction(self) -> None:
        try:
            self._connection.rollback()
        except duckdb.TransactionException:
            pass  # there was no open transaction

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *error: object) -> None:
        self._connection.close()


class BigQueryWarehouse:
    def __init__(self, client: bigquery.Client, dataset: str) -> None:
        self._client = client
        self._dataset = f"{client.project}.{dataset}"

    def run_file(
        self, name: str, parameters: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Run a file from the sql folder. A failed script undoes its open transaction."""
        config = bigquery.QueryJobConfig(
            default_dataset=self._dataset,
            query_parameters=[
                bigquery.ScalarQueryParameter(name, BIGQUERY_TYPES[type(value)], value)
                for name, value in (parameters or {}).items()
            ],
        )
        try:
            rows = self._client.query(read_sql(name), job_config=config).result()
        except GoogleAPIError as error:
            raise WarehouseError(str(error)) from error
        return [dict(row.items()) for row in rows]

    def replace_rows(self, table: str, columns: Sequence[str], rows: Iterable[Sequence]) -> None:
        """Replace everything in a table by loading a file, which BigQuery does for free."""
        table_id = f"{self._dataset}.{table}"
        try:
            schema = self._client.get_table(table_id).schema
            if [field.name for field in schema] != list(columns):
                raise WarehouseError(f"The columns of {table} are not in the expected order")
            config = bigquery.LoadJobConfig(
                source_format=bigquery.SourceFormat.CSV,
                skip_leading_rows=1,
                schema=schema,
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            )
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "rows.csv"
                write_csv(path, columns, rows)
                with path.open("rb") as file:
                    self._client.load_table_from_file(file, table_id, job_config=config).result()
        except GoogleAPIError as error:
            raise WarehouseError(str(error)) from error

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *error: object) -> None:
        self._client.close()


def read_sql(name: str) -> str:
    return (SQL_FOLDER / f"{name}.sql").read_text(encoding="utf-8")


def write_csv(path: Path, columns: Sequence[str], rows: Iterable[Sequence]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)
