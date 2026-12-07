# Initialize GitHub delivery data

Use this recipe for GitHub Issues, GitHub PRs and GitHub Actions. For an Edda repo check its current conventions against the table and reuse them if they pass. For a GitLab or external tracker, write a source-specific mapping and prove equivalent joins before adopting this recipe's analysis contract.

## Agree the source rules

| Signal | Rule |
| --- | --- |
| Issue opened | Create the issue before implementation. Use exactly one of `feature`, `bug`, `chore`. Keep other product and status labels as needed. `enhancement` is a legacy feature alias used in analysis. Add `feature` to an older issue that only has `enhancement` before linking it to a new PR. |
| Issue to PR | Same-repo issues. One `Closes #123` line per issue finished by the PR. For earlier PRs, use `Refs #123` on its own line. |
| Integrated change | Protect the default branch and use squash merge. Use `type(scope): subject` or `type: subject`. Set squash commit title to the PR title and keep that title when merging. |
| Test, Sec and Ops | Give the workflows you actually use stable distinct names, including a dedicated scan or deploy workflow if you want its run duration. Record the meaning and environment of each name. Use a version tag on shipped commits if the project publishes versions. |

Copy these files from the **lake starter** into the **project repo**. When there is an existing template, incorporate the instruction into it.

| From `templates/project-source/` | To in the project |
| --- | --- |
| `issue_template.yml` | `.github/ISSUE_TEMPLATE/work-item.yml` |
| `pull_request_template.md` | `.github/pull_request_template.md` |
| `delivery-data.yml` | `.github/workflows/delivery-data.yml` |

From the project checkout, run `gh label create feature`, `gh label create bug`, and `gh label create chore` if the corresponding labels are missing. In GitHub **Settings → General → Pull Requests**, allow squash as the project's merge strategy and set **Default commit message → Pull request title**. In **Settings → Rules → Rulesets** (or **Branches → Branch protection**), require PRs and the **Issue link and commit subject** check on the default branch once it has run in a test PR. If the GitHub plan cannot enforce it, name the merge reviewer who will verify the same inputs manually before each merge.

Record in the project repo at `docs/delivery-data.md`: repository slug, default branch, UTC cutover timestamp, issue labels and legacy mappings, link syntax, merge strategy, relevant CI workflow names and environment, version-tag convention, and the owner of the rules. Set cutover after the rules are active. Record any overlapping open issue as an ordinary source issue by its existing repository and number.

## Prove the source contract

1. Open one feature issue and one test PR that implements it. First use an invalid title or missing link and confirm the check fails. Fix it with `feat(example): prove delivery capture` and `Closes #N` using the actual issue number. Confirm pass, then squash merge an intended harmless test change with the PR title. Verify the issue closed and `git log -1 --format=%s` after pulling shows the chosen subject.
2. In the lake repo, scope the project and enable the normal GitHub webhook for Issues, Pull requests, Pushes and Workflow runs. If the lake is not provisioned yet, finish the source check now and record the Athena check as pending for the normal pipeline verification. Once running, open Athena in the contract workgroup and prove the same issue number, merged PR and commit SHA in `github_issues`, `github_pull_requests`, `github_commits`. The JSON shape is `$.payload.*` for both live and historical events. Record the three query IDs or missing evidence in `docs/delivery-data.md`. Use the normal workflow-run feed for CI.
3. The report may call an absent source, workflow or timestamp unknown. A version tag is release membership evidence. A publish or deployment time requires a recorded event. The default lake does not ingest release or deployment APIs.
