"""Saves and reads raw files, in a local folder or in Cloud Storage."""

import gzip
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Protocol

from google.cloud import storage

from tech_trends.settings import RAW_FOLDER, read_raw_bucket


class Storage(Protocol):
    """What the pipeline needs from any storage."""

    def write(self, run_id: str, records: Iterable[dict[str, Any]]) -> str: ...

    def read(self, run_id: str) -> list[dict[str, Any]]: ...


def open_storage() -> Storage:
    """Use Cloud Storage when a bucket is set, and the local folder otherwise."""
    bucket = read_raw_bucket()
    if bucket:
        return CloudStorage(storage.Client().bucket(bucket))
    return LocalStorage(RAW_FOLDER)


class LocalStorage:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def write(self, run_id: str, records: Iterable[dict[str, Any]]) -> str:
        """Save a run's records. The final file only appears once it is complete."""
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / file_name(run_id)
        unfinished = path.with_suffix(".unfinished")
        unfinished.write_bytes(compress(records))
        unfinished.replace(path)
        return str(path)

    def read(self, run_id: str) -> list[dict[str, Any]]:
        return decompress((self.folder / file_name(run_id)).read_bytes())


class CloudStorage:
    def __init__(self, bucket: storage.Bucket) -> None:
        self.bucket = bucket

    def write(self, run_id: str, records: Iterable[dict[str, Any]]) -> str:
        """Save a run's records. Cloud Storage only shows a file once it is complete."""
        blob = self.bucket.blob(file_name(run_id))
        blob.upload_from_string(compress(records), content_type="application/gzip")
        return f"gs://{self.bucket.name}/{blob.name}"

    def read(self, run_id: str) -> list[dict[str, Any]]:
        return decompress(self.bucket.blob(file_name(run_id)).download_as_bytes())


def file_name(run_id: str) -> str:
    return f"{run_id}.jsonl.gz"


def compress(records: Iterable[dict[str, Any]]) -> bytes:
    lines = "".join(json.dumps(record) + "\n" for record in records)
    return gzip.compress(lines.encode("utf-8"))


def decompress(content: bytes) -> list[dict[str, Any]]:
    return [json.loads(line) for line in gzip.decompress(content).splitlines()]
