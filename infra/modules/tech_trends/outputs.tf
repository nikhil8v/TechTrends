output "dashboard_url" {
  value = google_cloud_run_v2_service.dashboard.uri
}

output "deployer_email" {
  description = "Save as the GitHub environment variable DEPLOYER."
  value       = google_service_account.deployer.email
}

output "deployer_member" {
  value = google_service_account.deployer.member
}

output "workload_identity_provider" {
  description = "Save as the GitHub environment variable WORKLOAD_IDENTITY_PROVIDER."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "project_number" {
  value = data.google_project.this.number
}
