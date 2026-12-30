# Runbook

What to do when something goes wrong. The local steps have been tested. The cloud steps
have not, because the project has not been deployed.

In the cloud commands, set `PROJECT` to the project's ID first.

## A run failed

The dashboard still shows the previous results, so there is no need to rush.

1. Find the reason. Locally, it is the last line printed. In the cloud:
   ```
   gcloud run jobs executions list --job pipeline --region us-central1 --project $PROJECT
   gcloud logging read 'resource.type="cloud_run_job"' --limit 50 --project $PROJECT
   ```
2. Use this table to decide what to do.

| Message | What to do |
|---|---|
| `GitHub rejected the token` | Replace the token, as described below |
| `only … repos loaded` | Look for earlier warnings, wait for GitHub to recover, then rerun |
| `rows were repeated or negative` | Rerun. If it happens again, inspect the raw file |
| `the newest complete day is … days old` | GitHub's data is late. Try again tomorrow |
| `the newest day has … stars, against …` | Compare a few repositories with GitHub's website before rerunning |

## Rerun the pipeline

Running it twice is safe.

- **Local:** `make run`
- **Cloud:** `gcloud run jobs execute pipeline --region us-central1 --wait --project $PROJECT`

## Reload from a raw file

Use this when the download worked but loading or publishing failed. It avoids asking GitHub
for everything again. The checks refuse a file whose newest day is over 3 days old.

- **Local:** `make reload RUN_ID=20261230T191115Z`, using a file name from `data/raw/`
- **Cloud:**
  ```
  gcloud storage ls gs://$PROJECT-raw
  gcloud run jobs execute pipeline --region us-central1 --wait --project $PROJECT \
    --args=reload,20261230T191115Z
  ```

## Return to the previous version

1. Find the previous image, which is the second one listed. `STAGING` is staging's project.
   ```
   gcloud artifacts docker images list us-central1-docker.pkg.dev/$STAGING/tech-trends/app \
     --sort-by=~UPDATE_TIME
   ```
2. Deploy it, using its digest.
   ```
   IMAGE=us-central1-docker.pkg.dev/$STAGING/tech-trends/app@sha256:...
   gcloud run jobs update pipeline --image $IMAGE --region us-central1 --project $PROJECT
   gcloud run services update dashboard --image $IMAGE --region us-central1 --project $PROJECT
   ```
3. Undo the change in Git too. Otherwise the next deployment brings the problem back.

Only two images are kept. If the one you need is gone, revert the change in Git and let the
workflow build it again.

## Replace the GitHub token

1. Create a new token on GitHub that can only read public repositories.
2. Save it.
   - **Local:** replace the value in `.env`.
   - **Cloud:** run this, paste the token, then press Enter and Ctrl+D. Typing it here
     keeps it out of your command history.
     ```
     gcloud secrets versions add github-token --data-file=- --project $PROJECT
     ```
3. Rerun the pipeline.
4. Once it succeeds, delete the old token on GitHub. In the cloud, also run
   `gcloud secrets versions destroy OLD_VERSION --secret github-token --project $PROJECT`.
