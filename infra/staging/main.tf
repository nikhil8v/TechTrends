module "tech_trends" {
  source = "../modules/tech_trends"

  environment          = "staging"
  project_id           = var.project_id
  alert_email          = var.alert_email
  billing_account      = var.billing_account
  monthly_budget       = var.monthly_budget
  github_repository_id = var.github_repository_id

  # Staging has no schedule. It runs on 50 repositories after each deployment.
  pipeline_arguments = ["run", "daily", "--limit", "50"]
}

# Both environments use the images in this repository, so production runs exactly what was
# tested in staging. One repository also helps to stay within the free 0.5 GB.
resource "google_artifact_registry_repository" "images" {
  repository_id = "tech-trends"
  location      = "us-central1"
  format        = "DOCKER"

  # Keep rules win over delete rules, so everything except the newest two is deleted.
  cleanup_policies {
    id     = "keep-newest-two"
    action = "KEEP"
    most_recent_versions {
      keep_count = 2
    }
  }
  cleanup_policies {
    id     = "delete-the-rest"
    action = "DELETE"
    condition {
      tag_state = "ANY"
    }
  }
}

resource "google_artifact_registry_repository_iam_member" "deployer_saves_images" {
  repository = google_artifact_registry_repository.images.name
  location   = google_artifact_registry_repository.images.location
  role       = "roles/artifactregistry.writer"
  member     = module.tech_trends.deployer_member
}

output "settings" {
  value = module.tech_trends
}
