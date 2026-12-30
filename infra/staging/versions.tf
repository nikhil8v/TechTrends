terraform {
  required_version = "~> 1.17.0"

  # The bucket is given to "terraform init", because every owner has a different one.
  backend "gcs" {
    prefix = "tech-trends"
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

provider "google" {
  project               = var.project_id
  region                = "us-central1"
  billing_project       = var.project_id
  user_project_override = true
}
