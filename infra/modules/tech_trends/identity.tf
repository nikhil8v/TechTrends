# One service account for each part, with only the access that part needs.

resource "google_service_account" "pipeline" {
  account_id   = "pipeline"
  display_name = "Runs the daily pipeline"
}

resource "google_service_account" "dashboard" {
  account_id   = "dashboard"
  display_name = "Reads results for the dashboard"
}

resource "google_service_account" "scheduler" {
  account_id   = "scheduler"
  display_name = "Starts the daily pipeline"
}

resource "google_service_account" "deployer" {
  account_id   = "deployer"
  display_name = "Deploys new images from GitHub Actions"
}

# The pipeline saves raw files, changes tables and reads the GitHub token.

resource "google_storage_bucket_iam_member" "pipeline_uses_raw_files" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectUser"
  member = google_service_account.pipeline.member
}

resource "google_bigquery_dataset_iam_member" "pipeline_changes_tables" {
  dataset_id = google_bigquery_dataset.trends.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = google_service_account.pipeline.member
}

resource "google_secret_manager_secret_iam_member" "pipeline_reads_token" {
  secret_id = google_secret_manager_secret.github_token.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.pipeline.member
}

# The dashboard can read two tables and nothing else.

resource "google_bigquery_table_iam_member" "dashboard_reads_results" {
  for_each = toset(["trend_daily", "pipeline_runs"])

  dataset_id = google_bigquery_dataset.trends.dataset_id
  table_id   = google_bigquery_table.tables[each.key].table_id
  role       = "roles/bigquery.dataViewer"
  member     = google_service_account.dashboard.member
}

# Both need permission to start queries. This does not let them read any data.

resource "google_project_iam_member" "runs_queries" {
  for_each = {
    pipeline  = google_service_account.pipeline.member
    dashboard = google_service_account.dashboard.member
  }

  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = each.value
}

resource "google_cloud_run_v2_job_iam_member" "scheduler_starts_pipeline" {
  name     = google_cloud_run_v2_job.pipeline.name
  location = var.region
  role     = "roles/run.invoker"
  member   = google_service_account.scheduler.member
}

# The deployer can update Cloud Run and use the accounts that Cloud Run runs as.

resource "google_project_iam_member" "deployer_updates_cloud_run" {
  project = var.project_id
  role    = "roles/run.developer"
  member  = google_service_account.deployer.member
}

resource "google_service_account_iam_member" "deployer_uses_accounts" {
  for_each = {
    pipeline  = google_service_account.pipeline.name
    dashboard = google_service_account.dashboard.name
  }

  service_account_id = each.value
  role               = "roles/iam.serviceAccountUser"
  member             = google_service_account.deployer.member
}

# GitHub Actions signs in with a short-lived token from GitHub, so there is no key to leak.

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"

  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.repository_id" = "assertion.repository_id"
  }

  # Only our repository, only the main branch, and only jobs using this GitHub environment.
  # Production's GitHub environment needs approval, so this can't be used without it.
  attribute_condition = join(" && ", [
    "assertion.repository_id == '${var.github_repository_id}'",
    "assertion.ref == 'refs/heads/main'",
    "assertion.environment == '${var.environment}'",
  ])

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github_is_deployer" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository_id/${var.github_repository_id}"
}
