"""Check the cloud versions against fake Google clients. Staging tests the real ones."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, BinaryIO

import pytest
from google.api_core.exceptions import BadRequest
from google.cloud import bigquery

from tech_trends.storage import CloudStorage
from tech_trends.warehouse import BigQueryWarehouse, WarehouseError

ROOT = Path(__file__).parents[2]


class FakeBucket:
    name = "raw"

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def blob(self, name: str) -> SimpleNamespace:
        def upload(content: bytes, content_type: str) -> None:
            self.files[name] = content

        return SimpleNamespace(
            name=name,
            upload_from_string=upload,
            download_as_bytes=lambda: self.files[name],
        )


class FakeBigQuery:
    project = "project"

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def query(self, sql: str, job_config: bigquery.QueryJobConfig) -> SimpleNamespace:
        if self.error:
            raise self.error
        self.calls.append({"sql": sql, "config": job_config})
        return SimpleNamespace(result=lambda: [{"answer": 1}])

    def get_table(self, table_id: str) -> SimpleNamespace:
        fields = [bigquery.SchemaField("a", "INTEGER"), bigquery.SchemaField("b", "STRING")]
        return SimpleNamespace(schema=fields)

    def load_table_from_file(
        self,
        file: BinaryIO,
        table_id: str,
        job_config: bigquery.LoadJobConfig,
    ) -> SimpleNamespace:
        self.calls.append({"table": table_id, "content": file.read(), "config": job_config})
        return SimpleNamespace(result=lambda: None)


def test_cloud_storage_returns_what_was_saved() -> None:
    storage = CloudStorage(FakeBucket())

    assert storage.write("run", [{"repo_id": 1}, {"repo_id": 2}]) == "gs://raw/run.jsonl.gz"
    assert storage.read("run") == [{"repo_id": 1}, {"repo_id": 2}]


def test_bigquery_gets_typed_parameters_and_our_dataset() -> None:
    client = FakeBigQuery()
    started_at = datetime(2026, 12, 30, tzinfo=UTC)
    values = {"run_id": "r", "started_at": started_at, "code_version": "v"}

    rows = BigQueryWarehouse(client, "trends").run_file("start_run", values)

    config = client.calls[0]["config"]
    assert rows == [{"answer": 1}]
    assert config.default_dataset.dataset_id == "trends"
    assert [(item.name, item.type_) for item in config.query_parameters] == [
        ("run_id", "STRING"),
        ("started_at", "TIMESTAMP"),
        ("code_version", "STRING"),
    ]


def test_bigquery_replaces_the_table_and_keeps_its_schema() -> None:
    client = FakeBigQuery()

    BigQueryWarehouse(client, "trends").replace_rows("table", ["a", "b"], [(1, "x")])

    call = client.calls[0]
    assert call["table"] == "project.trends.table"
    assert call["content"].split() == [b"a,b", b"1,x"]
    assert call["config"].write_disposition == "WRITE_TRUNCATE"
    assert [field.name for field in call["config"].schema] == ["a", "b"]


def test_bigquery_refuses_columns_in_the_wrong_order() -> None:
    with pytest.raises(WarehouseError, match="expected order"):
        BigQueryWarehouse(FakeBigQuery(), "trends").replace_rows("table", ["b", "a"], [])


def test_bigquery_errors_become_warehouse_errors() -> None:
    client = FakeBigQuery(error=BadRequest("broken"))

    with pytest.raises(WarehouseError, match="broken"):
        BigQueryWarehouse(client, "trends").run_file("merge_stars")


def test_local_and_cloud_tables_have_the_same_columns() -> None:
    sql = (ROOT / "sql" / "duckdb_create_tables.sql").read_text(encoding="utf-8")
    local = {
        table: [line.split()[0] for line in body.strip().splitlines()]
        for table, body in re.findall(r"EXISTS (\w+) \((.*?)\n\);", sql, re.DOTALL)
    }
    schemas = ROOT / "infra" / "modules" / "tech_trends" / "schemas"
    cloud = {
        path.stem: [field["name"] for field in json.loads(path.read_text(encoding="utf-8"))]
        for path in schemas.glob("*.json")
    }

    assert local == cloud
