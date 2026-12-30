# Emails about failed runs, missing runs and spending.

resource "google_monitoring_notification_channel" "email" {
  display_name = "Owner"
  type         = "email"

  labels = {
    email_address = var.alert_email
  }
}

resource "google_monitoring_alert_policy" "pipeline_failed" {
  display_name          = "Pipeline failed (${var.environment})"
  combiner              = "OR"
  notification_channels = [google_monitoring_notification_channel.email.id]

  conditions {
    display_name = "A run failed"

    condition_threshold {
      filter = join(" AND ", [
        "resource.type = \"cloud_run_job\"",
        "resource.labels.job_name = \"${google_cloud_run_v2_job.pipeline.name}\"",
        "metric.type = \"run.googleapis.com/job/completed_execution_count\"",
        "metric.labels.result = \"failed\"",
      ])
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"

      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_DELTA"
      }
    }
  }

  documentation {
    content = "The previous results are still live. Follow docs/runbook.md to rerun the pipeline."
  }
}

# This also covers a run that never started. The window is longer than a day, so a run that
# is a little later than yesterday's does not cause an alert.
resource "google_monitoring_alert_policy" "no_recent_success" {
  count = var.schedule == null ? 0 : 1

  display_name          = "No successful run in 26 hours (${var.environment})"
  combiner              = "OR"
  notification_channels = [google_monitoring_notification_channel.email.id]

  conditions {
    display_name = "No successful run"

    condition_prometheus_query_language {
      query = join("", [
        "(sum(increase(run_googleapis_com:job_completed_execution_count{",
        "monitored_resource=\"cloud_run_job\",",
        "job_name=\"${google_cloud_run_v2_job.pipeline.name}\",",
        "result=\"succeeded\"}[26h])) or vector(0)) < 1",
      ])
      duration            = "0s"
      evaluation_interval = "600s"
    }
  }

  documentation {
    content = "Check that Cloud Scheduler started the job, then follow docs/runbook.md."
  }
}

resource "google_billing_budget" "monthly" {
  billing_account = var.billing_account
  display_name    = "Tech trends ${var.environment}"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }

  amount {
    specified_amount {
      units = tostring(var.monthly_budget)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 1.0
  }

  all_updates_rule {
    monitoring_notification_channels = [google_monitoring_notification_channel.email.id]
  }
}
