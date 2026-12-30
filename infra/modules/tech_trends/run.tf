# The pipeline job, the dashboard and the daily schedule.

locals {
  # Cloud Run needs an image before we have built one. The first deployment replaces it.
  placeholder_job_image     = "us-docker.pkg.dev/cloudrun/container/job"
  placeholder_service_image = "us-docker.pkg.dev/cloudrun/container/hello"
}

# Terraform creates an empty secret. The owner adds the token with gcloud, so its value is
# never in this code or in Terraform's state.
resource "google_secret_manager_secret" "github_token" {
  secret_id = "github-token"

  replication {
    auto {}
  }
}

resource "google_cloud_run_v2_job" "pipeline" {
  name                = "pipeline"
  location            = var.region
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.pipeline.email
      timeout         = "3600s"
      max_retries     = 1

      containers {
        image   = local.placeholder_job_image
        command = ["python", "-m", "tech_trends.cli"]
        args    = var.pipeline_arguments

        resources {
          limits = {
            cpu    = "1"
            memory = "1Gi"
          }
        }

        env {
          name  = "GOOGLE_CLOUD_PROJECT"
          value = var.project_id
        }
        env {
          name  = "BIGQUERY_DATASET"
          value = google_bigquery_dataset.trends.dataset_id
        }
        env {
          name  = "RAW_BUCKET"
          value = google_storage_bucket.raw.name
        }
        env {
          name = "GITHUB_TOKEN"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.github_token.secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  # GitHub Actions chooses the image. Terraform must not change it back.
  lifecycle {
    ignore_changes = [client, client_version, template[0].template[0].containers[0].image]
  }

  depends_on = [google_secret_manager_secret_iam_member.pipeline_reads_token]
}

resource "google_cloud_run_v2_service" "dashboard" {
  name                = "dashboard"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  scaling {
    min_instance_count = 0
    max_instance_count = 1
  }

  template {
    service_account = google_service_account.dashboard.email
    # Streamlit keeps one connection open for each visitor. This is the longest allowed.
    timeout = "3600s"

    containers {
      # The image starts the dashboard by default, so this needs no command.
      image = local.placeholder_service_image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
        cpu_idle = true # only pay for CPU while someone has the page open
      }

      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "BIGQUERY_DATASET"
        value = google_bigquery_dataset.trends.dataset_id
      }
    }
  }

  lifecycle {
    ignore_changes = [client, client_version, template[0].containers[0].image, template[0].revision]
  }
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.dashboard.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_scheduler_job" "daily" {
  count = var.schedule == null ? 0 : 1

  name      = "daily-pipeline"
  region    = var.region
  schedule  = var.schedule
  time_zone = "Etc/UTC"

  retry_config {
    retry_count = 3
  }

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/${google_cloud_run_v2_job.pipeline.id}:run"

    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
}
