#!/usr/bin/env python3
"""Validate reviewed historical delivery records and produce Athena-ready JSONL."""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

KINDS = {
    "story": ("title", "work_type", "anchor"),
    "commit_type": ("commit_sha", "commit_type"),
    "release_commit": ("tag", "commit_sha"),
}
WORK_TYPES = {"feature", "bug", "chore"}
COMMIT_TYPES = {"feat", "fix", "docs", "style", "refactor", "test", "chore", "perf",
                "ci", "build", "revert"}
SHA = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[a-z0-9_.-]+/[a-z0-9_.-]+")
ANCHOR = re.compile(r"(?:pr:[1-9][0-9]*|sha:[0-9a-f]{40})")
OPTIONAL = {"first_observed_at", "published_at"}


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("timestamps require a timezone")
    return parsed.astimezone(timezone.utc)


def prepare(document: dict) -> list[dict]:
    repo = document["repository"].lower()
    if not REPO.fullmatch(repo):
        raise ValueError("repository must be OWNER/REPO")
    cutover = timestamp(document["cutover_at"])
    output = {}
    for record in document["records"]:
        kind = record["kind"]
        required = KINDS[kind]
        timestamp_field = {"story": "first_observed_at", "release_commit": "published_at"}.get(kind)
        allowed = {*required, "kind", "evidence"}
        if timestamp_field:
            allowed.add(timestamp_field)
        if record.keys() - allowed:
            raise ValueError(f"{kind}: unexpected fields {sorted(record.keys() - allowed)}")
        if any(not isinstance(record[key], str) or not record[key].strip() for key in required):
            raise ValueError(f"{kind}: required text fields are {required}")
        evidence = record["evidence"]
        if not isinstance(evidence, list) or not evidence or any(
            not isinstance(link, str) or not link.startswith(("https://", "git:")) for link in evidence
        ):
            raise ValueError(f"{kind}: supply evidence URLs or git: references")
        if kind == "story":
            if not ANCHOR.fullmatch(record["anchor"]) or record["work_type"] not in WORK_TYPES:
                raise ValueError("story: use pr:NUMBER or sha:FULL_SHA and feature, bug or chore")
            identity = (record["anchor"],)
        else:
            if not SHA.fullmatch(record["commit_sha"]):
                raise ValueError(f"{kind}: expected full lowercase commit SHA")
            if kind == "commit_type" and record["commit_type"] not in COMMIT_TYPES:
                raise ValueError(f"unsupported commit type: {record['commit_type']}")
            identity = (record.get("tag", ""), record["commit_sha"])
        row = {**record, "evidence": sorted(set(evidence))}
        for key in record.keys() & OPTIONAL:
            if record[key] is not None:
                observed = timestamp(record[key])
                if observed >= cutover:
                    raise ValueError(f"{kind}: {key} must predate the cutover")
                row[key] = observed.isoformat()
        key = (kind, *identity)
        if key in output:
            raise ValueError(f"duplicate snapshot record: {key}")
        output[key] = {
            **row, "schema_version": 1, "repository": repo, "cutover_at": cutover.isoformat(),
            "basis": {"story": "inferred", "commit_type": "inferred", "release_commit": "git_ancestry"}[kind],
        }
    return [output[key] for key in sorted(output)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed_json", type=Path)
    parser.add_argument("output_jsonl", type=Path)
    args = parser.parse_args()
    try:
        rows = prepare(json.loads(args.reviewed_json.read_text(encoding="utf-8")))
        args.output_jsonl.write_text(
            "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8"
        )
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Prepared {len(rows)} historical delivery records")


if __name__ == "__main__":
    main()
