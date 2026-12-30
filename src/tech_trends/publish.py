"""Replaces the results that the dashboard shows."""

from tech_trends.warehouse import Warehouse


def publish_trends(warehouse: Warehouse, list_version: int) -> None:
    warehouse.run_file("publish_trends", {"list_version": list_version})
