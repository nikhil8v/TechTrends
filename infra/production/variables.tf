variable "project_id" {
  type = string
}

variable "alert_email" {
  type = string
}

variable "billing_account" {
  type = string
}

variable "monthly_budget" {
  type = number
}

variable "github_repository_id" {
  type = string
}

variable "staging_project_id" {
  description = "The project that holds the container images."
  type        = string
}
