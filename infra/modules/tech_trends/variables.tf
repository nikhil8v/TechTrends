variable "project_id" {
  description = "The Google Cloud project to create everything in."
  type        = string
}

variable "environment" {
  description = "Either staging or production. It must match the GitHub environment's name."
  type        = string

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "The environment must be staging or production."
  }
}

variable "region" {
  description = "Where to run and store everything."
  type        = string
  default     = "us-central1"
}

variable "pipeline_arguments" {
  description = "The arguments for the pipeline command."
  type        = list(string)
}

variable "schedule" {
  description = "When to run the pipeline, in cron format and UTC. Null means never."
  type        = string
  default     = null
}

variable "alert_email" {
  description = "The address that receives alerts."
  type        = string
}

variable "billing_account" {
  description = "The billing account ID, for the budget alert."
  type        = string
}

variable "monthly_budget" {
  description = "The budget in the billing account's own currency. It sends alerts, but does not stop spending."
  type        = number
}

variable "github_repository_id" {
  description = "The numeric ID of the GitHub repository that may deploy. Unlike a name, it can't be reused."
  type        = string
}
