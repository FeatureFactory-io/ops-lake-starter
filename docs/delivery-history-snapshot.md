# Reconstruct delivery history before cutover

Inputs are the GitHub repository, its clone with historical refs, the UTC cutover from the project's `docs/delivery-data.md`, and the lake repository. A greenfield project with no pre-cutover delivery records skips this recipe. This recipe covers GitHub Issues/PRs, Git commits and version tags.

## Capture existing evidence

From the project checkout, use an authenticated GitHub CLI account with read access. Choose a local directory outside the project for evidence.

```sh
mkdir -p /tmp/delivery-evidence
project=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
git fetch origin --tags
git log origin/HEAD --format='%H %cI %s' > /tmp/delivery-evidence/commits.txt
git tag --list > /tmp/delivery-evidence/tags.txt
gh api --paginate --slurp "repos/$project/issues?state=all&per_page=100" > /tmp/delivery-evidence/issues.json
gh api --paginate --slurp "repos/$project/pulls?state=all&per_page=100" > /tmp/delivery-evidence/pulls.json
gh api --paginate --slurp "repos/$project/releases?per_page=100" > /tmp/delivery-evidence/releases.json
```

If `origin/HEAD` is missing, use `origin/<default-branch>` from the project rules. API files are arrays of pages. In the issues extract, skip records with `pull_request`. Use `gh pr diff NUMBER --repo "$project"`, `git show FULL_SHA` and existing issue/PR references to understand changes. Use observed merge timestamps for the PR cohort and commit evidence for direct commits. Keep issue/PR/commit identities and dates exactly as observed. A PR that was open at cutover keeps its native number and can finish through the regular feed. Fetch facts through the lake repo's **Populate the Lake** workflow. This supplement adds evidence-derived records that native events cannot supply.

## Review candidates

Use the exact starter input shape below. Replace the examples with reviewed records. Write one complete file per repository and cutover. Keep it with the analysis evidence in a location appropriate for the repository's source data.

```json
{
  "repository": "example-org/example-app",
  "cutover_at": "2026-12-01T00:00:00Z",
  "records": [
    {"kind":"story","anchor":"pr:42","title":"Export invoices as CSV","work_type":"feature","first_observed_at":"2026-11-10T13:00:00Z","evidence":["https://github.com/example-org/example-app/pull/42"]},
    {"kind":"commit_type","commit_sha":"0123456789abcdef0123456789abcdef01234567","commit_type":"feat","evidence":["git:0123456789abcdef0123456789abcdef01234567"]},
    {"kind":"release_commit","tag":"v1.2.0","commit_sha":"0123456789abcdef0123456789abcdef01234567","published_at":null,"evidence":["git:refs/tags/v1.2.0"]}
  ]
}
```

- **Story.** Reuse genuine issues through the native ingest. Only add a placeholder when a merged PR without a linked issue, or a coherent set of direct commits, supports one deliverable. Pick its primary PR (`pr:42`) or earliest evidenced commit (`sha:<full SHA>`) as the stable anchor. Retain all supporting URLs or Git references. Record the earliest observed evidence timestamp when available. No issue creation date is supplied for a placeholder. Keep unassigned candidates and reasons in the review notes.
- **Commit type.** Add this row when the subject needs a type derived from the diff. Leave ambiguous types absent. Use the original SHA. Explicit conventional types are already available through the native commits view.
- **Release membership.** Choose version tags on the same release line and verify the predecessor with `git merge-base --is-ancestor PREV_TAG^{commit} TAG^{commit}`. If it succeeds, use `git rev-list PREV_TAG^{commit}..TAG^{commit}` for newly reachable SHAs. For the first known tag, record its target with `git rev-parse TAG^{commit}` and note unknown earlier scope unless a baseline is evidenced. Store one row per known tag/SHA pair. Keep different maintenance lines distinct. Copy `published_at` only from a matching pre-cutover published GitHub Release (exclude drafts). Tag names and commit dates alone carry no publishing time.

## Load and prove

1. In the lake repo, run `python3 scripts/prepare_delivery_snapshot.py /path/to/reviewed.json /tmp/delivery-history.jsonl`. A validation error must be fixed before uploading. Keep the fully reviewed file and record counts by kind. Before publishing, verify story anchors against the captured PRs/commits and confirm each SHA is on the selected historical ref or tag.
2. Once the lake is provisioned, complete native backfill first. In the lake repo, run **Actions → populate-lake → Run workflow** using [the starter workflow](../.github/workflows/populate-lake.yml). This requires permission to run Actions, the `AWS_DEPLOY_ROLE_ARN` and `OPSLAKE_GITHUB_PAT` repo secrets, and the updated starter version that limits reset to CDK-managed views. Wait for the native Athena proof. If backfill already finished during normal pipeline setup, reuse its proof.
3. In the lake AWS account, use a role with write access to the curated bucket prefix and permission to create/query a Glue table via Athena. Confirm `aws sts get-caller-identity` against the lake contract. Upload with `aws s3 cp /tmp/delivery-history.jsonl s3://CURATED_BUCKET/delivery-history/v1/owner/repo.jsonl` using the lowercase GitHub slug. The fixed per-repo object replaces the previous complete snapshot atomically on rerun. Keep one input of record per repo.
4. In the configured Athena workgroup, fill `{database}` and `{curated_bucket}` in `sql/delivery_snapshot.sql`. Run CREATE and SELECT separately. Verify counts for the repository against the reviewed package and save the SELECT query ID. Spot-check a genuine issue number, PR number, and SHA against their native lake rows wherever those source artifacts exist. Record the native IDs or why each one is unavailable. Use the Glue table as a supplemental input alongside the scope contract's CDK-managed views.
5. In **Map the BizDevTestSecOps Value Stream** (CAS-01 in Delivery Constraint & Opportunity Analysis), use the native rows for measured issue timing and workflow durations. Use snapshot rows for historical work-item context, derived commit type and tag membership. Join commit records to native `github_commits` by scoped repo and `$.payload.sha`; verify a PR anchor against the scoped PR number. Prefer a native issue over its inferred placeholder if a link is recovered later. Count historical stories separately and report unknowns. Time between a placeholder's first observed change and merge may be reported as its own cohort. Keep it out of issue-open and queue-time percentiles.

Add to `docs/delivery-data.md` in the project repo: secure reviewed JSON location, counts and coverage by kind, lake object URI, Athena query ID, and the native ID spot-check. An initial history gap is valid if it is documented with the affected metric and time window.
