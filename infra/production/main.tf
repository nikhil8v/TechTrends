module "tech_trends" {
  source = "../modules/tech_trends"

  environment          = "production"
  project_id           = var.project_id
  alert_email          = var.alert_email
  billing_account      = var.billing_account
  monthly_budget       = var.monthly_budget
  github_repository_id = var.github_repository_id

  pipeline_arguments = ["run", "daily"]
  schedule           = "0 6 * * *"
}

# Production reads its images from staging's repository.
resource "google_artifact_registry_repository_iam_member" "production_reads_images" {
  for_each = {
    deployer  = module.tech_trends.deployer_member
    cloud_run = "serviceAccount:service-${module.tech_trends.project_number}@serverless-robot-prod.iam.gserviceaccount.com"
  }

  project    = var.staging_project_id
  repository = "tech-trends"
  location   = "us-central1"
  role       = "roles/artifactregistry.reader"
  member     = each.value
}

output "settings" {
  value = module.tech_trends
}
