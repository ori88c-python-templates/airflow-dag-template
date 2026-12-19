# github_issues runners

The DAG runs these three tasks one after another. `aggregator` does not start until `fetcher`
has returned, and `fetcher` does not start until `create_buckets` has returned. A retry of
one task does not rerun the tasks before it.

Inside a task, `run()` is the same shape: it awaits one step only after the previous step
has returned. Nothing in these runners runs side by side.

## Table of Contents

- [create_buckets](#create_buckets)
- [fetcher](#fetcher)
- [aggregator](#aggregator)

## create_buckets

Creates each bucket when it is missing, raw first and processed second. Returns nothing.

```
ensure raw bucket
        |
        v
ensure processed bucket
```

`github-raw` receives the issues CSV. `github-processed` receives the daily statistics.
A bucket this account already owns is left as it is.

## fetcher

Clears the shared temp directory, then fetches, writes, and uploads. Returns the raw
object's bucket and key.

```
clear temp directory
        |
        v
fetch issues
        |
        v
write issues.csv
        |
        v
upload to raw bucket
        |
        v
return {bucket, key}
```

The CSV columns are `issue_number`, `created_at`, `state`, `comments`, and `labels`.
The object key is `issues/{owner-repo}/{sanitized_run_id}.csv`. A failed upload leaves
`issues.csv` for the next run's clear.

## aggregator

Clears that same temp directory, then downloads the raw object, aggregates it, and uploads
the result. Returns the processed object's bucket and key.

```
clear temp directory
        |
        v
download raw_issues.csv
        |
        v
write daily_stats.csv
        |
        v
upload to processed bucket
        |
        v
return {bucket, key}
```

`daily_stats.csv` has one row per UTC creation date and state. The columns are
`created_date`, `state`, `issue_count`, `total_comments`, and `avg_comments`. The object
key is `issue-daily-stats/{owner-repo}/{sanitized_run_id}.csv`, taken from the raw key.
A header-only raw file produces a header-only output.
