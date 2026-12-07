"""Unit tests for Parquet event-to-table mapping."""

import json

from lambdas import parquet_transform as pt


def test_table_for_push_event() -> None:
    payload = {"commits": [{"id": "abc"}]}
    assert pt._table_for(payload, "github/2026/01/01/x.json") == "github_commits"


def test_table_for_backfill_issues() -> None:
    payload = {"backfill": True, "kind": "issues", "repo": "mimir"}
    assert pt._table_for(payload, "key") == "github_issues"


def test_table_for_backfill_pulls() -> None:
    payload = {"backfill": True, "kind": "pulls", "repo": "mimir"}
    assert pt._table_for(payload, "key") == "github_pull_requests"


def test_table_for_backfill_commits() -> None:
    payload = {"backfill": True, "kind": "commits", "repo": "mimir"}
    assert pt._table_for(payload, "key") == "github_commits"


def test_normalize_row_omits_source_partition_column() -> None:
    row = pt._normalize_row({"payload": {"id": 1, "number": 42}}, "github_issues")
    assert "source" not in row
    assert row["table"] == "github_issues"


def test_live_pull_request_matches_historical_shape() -> None:
    body = "Background " * 900 + "\nCloses #3"
    pull = {"id": 123, "number": 7, "body": body, "updated_at": "2026-10-05T12:00:00Z"}
    event = {"repository": {"name": "demo"}, "pull_request": pull}
    live = pt._normalize_row(
        pt._event_envelopes(event, "github_pull_requests")[0], "github_pull_requests"
    )
    historical = pt._normalize_row(
        {"backfill": True, "kind": "pulls", "repo": "demo", "payload": pull},
        "github_pull_requests",
    )
    assert live["event_id"] == historical["event_id"] == "123"
    assert live["repo"] == historical["repo"] == "demo"
    assert json.loads(live["raw_json"])["payload"] == json.loads(historical["raw_json"])["payload"]


def test_live_push_yields_one_commit_envelope_per_sha() -> None:
    event = {
        "repository": {"name": "demo"},
        "commits": [
            {"id": sha, "message": "feat: add filter", "timestamp": "2026-10-05T12:00:00Z",
             "author": {"name": "Contributor"}}
            for sha in ("a", "b")
        ],
    }
    rows = pt._event_envelopes(event, "github_commits")
    assert [row["payload"]["sha"] for row in rows] == ["a", "b"]
    assert rows[0]["payload"]["commit"]["message"] == "feat: add filter"
    assert rows[0]["payload"]["commit"]["author"]["date"] == "2026-10-05T12:00:00Z"
