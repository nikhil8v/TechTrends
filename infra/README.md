# Google Cloud setup

> This has been checked with `terraform validate` but never applied. Expect to fix small
> problems the first time you use it.

`modules/tech_trends` describes one environment. `staging` and `production` use it with
different settings, and each has its own Google Cloud project.

## Expected cost

Free limits were checked on 31 December 2026. Most are shared by every project on the same
billing account. The use column is an estimate, not a measurement.

| Service | Free each month | Expected use |
|---|---|---|
| Cloud Run job | 240,000 vCPU-seconds | Under 15,000: about 5 minutes a day |
| Cloud Run dashboard | 180,000 vCPU-seconds, 360,000 GiB-seconds | Depends on visitors, see below |
| BigQuery queries | 1 TiB | A few GiB |
| BigQuery storage | 10 GiB | Under 0.1 GiB |
| Cloud Storage | 5 GB in `us-central1` | About 0.1 GB |
| Artifact Registry | 0.5 GB | About 0.4 GB for two images |
| Secret Manager | 6 active versions | 2 |
| Cloud Scheduler | 3 jobs | 1 |
| Monitoring alerts | No charge before September 2027 | 3 alerts |

**The dashboard is the main risk.** Streamlit keeps a connection open while its page is
open, and Cloud Run counts that as running time. The free limit covers about 50 hours of an
open page a month. A page open all month would cost roughly $60. The budget sends an alert
but does not stop spending.

A free trial ends after 90 days or when its credit runs out. Upgrade the billing account
before then, or Google stops everything and later deletes it.

## Set it up

You need the `gcloud` and `terraform` commands, and a GitHub token that can read public
repositories. Do these steps for staging first, then for production.

1. Create a project and link it to your billing account.
2. Sign in, choose the project and switch on the services.
   ```
   gcloud auth login
   gcloud auth application-default login
   gcloud config set project YOUR_PROJECT
   gcloud auth application-default set-quota-project YOUR_PROJECT
   gcloud services enable artifactregistry.googleapis.com bigquery.googleapis.com \
     billingbudgets.googleapis.com cloudquotas.googleapis.com \
     cloudresourcemanager.googleapis.com cloudscheduler.googleapis.com \
     iam.googleapis.com iamcredentials.googleapis.com monitoring.googleapis.com \
     run.googleapis.com secretmanager.googleapis.com sts.googleapis.com \
     storage.googleapis.com
   ```
3. Create a private bucket for Terraform's state.
   ```
   gcloud storage buckets create gs://YOUR_PROJECT-tfstate --location us-central1 \
     --uniform-bucket-level-access --public-access-prevention
   ```
4. In `infra/staging` or `infra/production`, copy `terraform.tfvars.example` to
   `terraform.tfvars` and fill it in. Get the repository's ID with
   `gh api repos/OWNER/REPOSITORY --jq .id`.
5. Create the empty secret, then add the GitHub token yourself. Cloud Run can't start
   without it. Paste the token, then press Enter and Ctrl+D.
   ```
   terraform init -backend-config="bucket=YOUR_PROJECT-tfstate"
   terraform apply -target=module.tech_trends.google_secret_manager_secret.github_token
   gcloud secrets versions add github-token --data-file=-
   ```
6. Read the plan, apply it, then check that a second plan shows no changes.
   ```
   terraform plan -out plan.tfplan
   terraform apply plan.tfplan
   terraform plan
   ```

## Switch on deployment

1. In the GitHub repository's settings, create the environments `staging` and `production`.
   Add yourself as a required reviewer for `production`.
2. Add these variables to each environment. None of them are secret.

   | Variable | Value |
   |---|---|
   | `PROJECT_ID` | The environment's project ID |
   | `IMAGE_PROJECT` | Staging's project ID, in both environments |
   | `DEPLOYER` | `deployer_email` from `terraform output` |
   | `WORKLOAD_IDENTITY_PROVIDER` | `workload_identity_provider` from `terraform output` |

3. Add the repository variable `DEPLOY_ENABLED` with the value `true`.
4. Merge a change to `main`. After approving production, load a year of history once:
   `gcloud run jobs execute pipeline --region us-central1 --wait --args=run,backfill`
