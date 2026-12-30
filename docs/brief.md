# Project brief

## Problem

GitHub shows which projects are popular, but not whether interest in them is speeding up
or fading. A student or junior developer choosing what to learn next cannot easily tell.

## What we are building

A public dashboard, updated daily, that ranks programming languages and developer tools by
how quickly they are gaining GitHub stars.

## How momentum works

Momentum = stars gained in the last 28 complete days ÷ stars gained in the 28 days before.

| Last 28 days | 28 days before | Momentum | Meaning |
|---|---|---|---|
| 300 | 200 | 1.5 | Gaining stars faster |
| 200 | 200 | 1.0 | Steady |
| 100 | 200 | 0.5 | Slowing down |
| 90 | 30 | Empty | Too few earlier stars to compare fairly |

Momentum is empty and unranked when the earlier period has fewer than 50 stars.

## Scope

- About 2,000 repositories: the top 100 by stars in each of 19 languages, plus about 100
  tools grouped by category.
- One year of daily history.

Not included: predictions, user accounts, real-time updates, AI summaries and package
download counts.

## Limits

- Stars show interest, not use.
- One very popular repository can change the result for a whole language. On 28 December
  2026, Dart's momentum was 1.31, but 0.96 without its fastest-growing repository.
- A list of today's top repositories favours projects that have already succeeded.
