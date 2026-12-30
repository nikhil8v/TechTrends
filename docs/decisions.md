# Main decisions

## GitHub's star history instead of GH Archive

**Choice:** use GitHub's own star history endpoint.
**Reason:** GH Archive lost a large share of its 2026 events, so its counts can't be
trusted. In our test, full histories from GitHub matched its own counts.
**Trade-off:** we need about one request for each repository every day, and we depend on
GitHub keeping the endpoint open.

## A Cloud Run job instead of Airflow

**Choice:** one job with four steps, started by a simple schedule.
**Reason:** the steps always run in the same order, once a day. Airflow needs a server
that is always running, which costs more and takes more work.
**Trade-off:** there is no screen showing each step, and we can't rerun a single step.

## Plain SQL instead of dbt

**Choice:** keep the SQL in a few files that the pipeline runs directly.
**Reason:** there is only one transformation, so dbt would add more than it saves.
**Trade-off:** we have to write our own tests. With many more tables, dbt would be better.

## DuckDB for local use

**Choice:** use DuckDB on a computer and BigQuery in the cloud.
**Reason:** anyone can run the whole project without an account, and tests are fast.
**Trade-off:** the two databases differ slightly, so passing locally does not prove that
BigQuery works. Staging exists to test that.

## Two Google Cloud projects, but one image store

**Choice:** staging and production are separate projects that share staging's images.
**Reason:** production runs exactly the image that staging tested, and one store fits the
free 0.5 GB.
**Trade-off:** production depends on staging's project for its images.

## Ask GitHub for repositories by ID

**Choice:** use `/repositories/{repo_id}/...` instead of the repository's name.
**Reason:** names change, and following a rename costs an extra request.
**Trade-off:** GitHub documents only the name version. Its own redirects lead to the ID
version, but it could change without notice.

## Reload 30 weeks on every run

**Choice:** update every day in the newest 30 weeks, not just the newest day.
**Reason:** when someone removes a star, past days can change.
**Trade-off:** more rows are processed each day, and older days are no longer corrected.

## `MERGE` instead of appending

**Choice:** update a repository's day if we have it and add it if we don't.
**Reason:** a run can be repeated safely after a failure.
**Trade-off:** the database must look for matching rows, which is slower than adding rows.

## Check before publishing

**Choice:** replace the trends only when every check passes.
**Reason:** slightly old results are better than wrong ones.
**Trade-off:** one bad check delays every language and tool.

Up to 2% of repositories can be missing from a published run. Their newest days count as
zero until the next successful run, so a tool that failed to load can look slightly slower.

## One cutoff for each run

**Choice:** decide which days are complete from the time the run started.
**Reason:** a run that crosses midnight would otherwise include the newest day for only
some repositories, and that day's total would look too low.
**Trade-off:** a long run can leave out a day that became complete while it was running.

## A fixed, numbered repository list

**Choice:** save the list as a numbered file and use the same one every day.
**Reason:** if the list changed daily, a trend could move without any change in interest.
**Trade-off:** new projects are missed until we build a new version. Run `make backfill`
after changing the version, so that added repositories have a full history.
