# Source notes: GitHub star history

Checked on 2026-12-30 at about 18:29 UTC, without a token. The raw responses are in
`tests/fixtures/phase0/`. Header files keep only the headers discussed here.

## Result

All daily stars for the small repository add up to its current count: **150 = 150**
(43 weeks over 2 pages). The new repository also matches: **34,533 = 34,533**.

## Repositories tested

| Case | Requested | Result |
|---|---|---|
| Very large | `facebook/react` | 301, then 200. Now `react/react`, 251,737 stars, 24 pages |
| Small | `roots/wp-packages` | 200, 150 stars, 2 pages |
| New | `anthropics/rattle` | 200, created 2026-12-17, 3 weeks returned |
| Renamed | `facebook/jest` | 301, then 200. Now `jestjs/jest` |
| Missing | `octocat/this-repo-does-not-exist-000` | 404 with a JSON `message` |

The full history of the very large repository was not added up; only its two newest
pages were read.

## What the responses look like

- **Endpoint:** `GET /repos/{owner}/{repo}/stargazers/history`
- **Page size:** 30 weeks, which is also the documented maximum.
- **Order:** newest week first, with no gaps between weeks or pages in the samples.
- **Weeks:** `week` is Unix time for Sunday 00:00 UTC. `days` has seven counts, Sunday
  first, and they add up to `total` in every sampled week.
- **Quiet weeks** are returned with zeros, not left out.
- **Paging:** the `Link` header gives `next` and `last`. A page past the end is a 200 with
  an empty list, not an error.
- **History length:** a repository's history starts in the week it was created, so new
  repositories return fewer than 30 weeks.
- **Count:** `GET /repos/{owner}/{repo}/stargazers/count` returns `{"count": 150}`.

## Unfinished days

On Wednesday 30 December, the newest week already contained Thursday, Friday and Saturday
as zeros. A zero there means "not happened yet", so these days must be dropped.

GitHub's documentation says week and day boundaries "are not guaranteed to align with UTC".
We treat a day as complete only 24 hours after it ended in UTC.

## Renames and errors

- A renamed repository returns 301 with a `Location` of `/repositories/{id}/...`. That
  address uses the permanent numeric ID, so it keeps working after a rename.
- Each redirect uses one extra request from the rate limit.
- A missing repository returns 404.
- The documentation also lists 422 for the history endpoint. We did not see one.

## Rate limits

- Without a token: 60 requests an hour, shown by `X-RateLimit-Limit`.
- With a token: 5,000 requests an hour and 30 searches a minute (checked on 2026-12-31).
- `X-RateLimit-Remaining`, `X-RateLimit-Used` and `X-RateLimit-Reset` (Unix time) came
  with every response checked.
- Responses can be cached for 60 seconds (`Cache-Control: max-age=60`).

## Access

GitHub announced limits on starring data on 2026-06-30. They cover the endpoints that list
*who* starred or watches a repository. The announcement does not name the history or count
endpoints, and both worked here without a token. It does not promise they will stay open,
so this remains a risk.

## Repository search

Checked on 2026-12-31, without a token.

- **Incomplete results can be badly wrong.** A plain search for the top 100 Python
  repositories returned `incomplete_results: true` and a 100th place of 2,978 stars.
  Adding `stars:>=5000` returned a complete result with a 100th place of 62,585 stars.
  The list builder must use a minimum star count and reject incomplete results.
- **There is a second rate limit.** Searches 6.5 seconds apart still got a 403 saying
  "You have exceeded a secondary rate limit". Later searches 15 seconds apart worked.
- `language:"C++"` and `language:"C#"` work when the value is quoted and URL-encoded.

## Not verified yet

- What happens when the 5,000 requests an hour limit is used up.
- What a rate-limit response from the star history endpoint looks like. We have only seen one
  from search.
- That a removed star disappears from past days. The matching totals are consistent with
  this, but we have not watched it happen.
- Which time zone GitHub uses for day boundaries.

## Sources

- https://docs.github.com/en/rest/activity/starring?apiVersion=2026-03-10
- https://blog.github.com/changelog/2026-06-30-upcoming-access-restrictions-to-public-api-endpoints-and-ui-views/
