# Raw files and tables.

data "google_project" "this" {
  project_id = var.project_id
}

resource "google_storage_bucket" "raw" {
  name                        = "${var.project_id}-raw"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age = 90
    }
  }
}

resource "google_bigquery_dataset" "trends" {
  dataset_id = "tech_trends"
  location   = var.region
}

locals {
  # Each table's columns are in schemas/. The value is the date column to partition by.
  tables = {
    tracked_repos      = null
    repo_stars_staging = null
    repo_stars_daily   = "star_date"
    trend_daily        = "trend_date"
    pipeline_runs      = null
  }
}

resource "google_bigquery_table" "tables" {
  for_each = local.tables

  dataset_id          = google_bigquery_dataset.trends.dataset_id
  table_id            = each.key
  schema              = file("${path.module}/schemas/${each.key}.json")
  deletion_protection = true

  dynamic "time_partitioning" {
    for_each = each.value == null ? [] : [each.value]
    content {
      type  = "MONTH"
      field = time_partitioning.value
    }
  }
}

# Stop queries after 20 GiB in a day, so a mistake can't become expensive.
resource "google_cloud_quotas_quota_preference" "bigquery_daily" {
  parent               = "projects/${data.google_project.this.number}"
  name                 = "bigquery-query-usage-per-day"
  service              = "bigquery.googleapis.com"
  quota_id             = "QueryUsagePerDay"
  ignore_safety_checks = "QUOTA_DECREASE_PERCENTAGE_TOO_HIGH"

  quota_config {
    preferred_value = 20 * 1024 # MiB
  }
}
