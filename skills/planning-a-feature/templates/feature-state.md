<!--
Orchestration state file for a planned feature. See ${CLAUDE_PLUGIN_ROOT}/skills/planning-a-feature/SKILL.md for when this is created and ${CLAUDE_PLUGIN_ROOT}/skills/developing-a-feature/SKILL.md for how it's updated during implementation.

This file is scratch — same lifecycle as the plan. Tracked in git so it survives sessions, worktrees, and machines; deleted by the orchestrator's last commit when the feature ships (every sub-issue closed). When the project does not commit this file, the spec, or the plan, that file lives in the main checkout instead, never in a worktree that a session made: use its absolute path, save it in place wherever a skill says to commit or push it, and delete it from disk where a skill says to delete it in a commit (see step 2 of the skill). A relative spec or plan path in a local state file is a path on `feature_branch`, not in the checkout that holds this file.

Record worktree paths relative to the main checkout (the first entry in `git worktree list`). Replace `<worktrees>` with that relative directory.

The `status:` field is one of: planning | foundational-wave | consumer-wave | review | merged.
-->

---
feature: <slug>
spec: docs/superpowers/specs/YYYY-MM-DD-<slug>-design.md
plan: docs/superpowers/plans/YYYY-MM-DD-<slug>-plan.md
tracking_issue: #<epic-num>
feature_branch: <type>/<slug>                # omit for single-PR features, unless this file is local and the spec or plan is committed
feature_worktree: <worktrees>/<slug>          # the main integration worktree; omit for single-PR
sub_pr_approval: autonomous                   # autonomous | manual; omit for single-PR (see developing-a-feature Step 2)
sub_pr_review_loop: off                       # on | off; omit for single-PR (see developing-a-feature Step 2)
sub_pr_target: feature-branch                 # feature-branch | main; omit for single-PR (see developing-a-feature Step 2)
integration_pr: #<pr>      # filled in once the <type>/<slug> → main PR opens; omit when sub_pr_target: main
status: planning
---

# <Feature title> — orchestration state

## Phases

<!--
Implementation phases as the plan defines them. Each phase names the sub-issues whose work runs in that phase; foundational phases (contract producers) come before consumer phases. Single-PR features collapse to one phase with one issue.
-->

- **Phase 1 (foundational)** — `#<n1>`, `#<n2>`
- **Phase 2 (consumers)** — `#<n3>`, `#<n4>`

## PRs / worktrees

<!--
One row per sub-issue. With `sub_pr_target: feature-branch` (the default), each sub-PR targets the feature branch (NOT main) and the orchestrator self-merges it after a self-review; sub-issues close manually because Fixes/Closes only auto-fires on merge to the default branch. The integration PR (`<type>/<slug>` → main, tracked via the `integration_pr` frontmatter field) is the one that uses `Closes #<epic>` to auto-close the epic. With `sub_pr_target: main`, each sub-PR targets main, its closing keyword closes its sub-issue on merge, and there is no integration PR. A stacked sub-PR above the bottom layer targets its parent layer's branch until the parent merges.

Branch and worktree are filled in when the work starts; PR and status are filled in as the work progresses. Keep this in sync with reality — a stale row is worse than no row.

Status values: not-started | in-progress | draft | ready | self-merged (multi-PR sub-PR the orchestrator merged into its target: the feature branch, or `main` when `sub_pr_target: main`) | merged (single-PR or integration PR into main).
-->

| Issue                       | Branch                        | Worktree path                            | PR (→ base)                          | Status        |
| --------------------------- | ----------------------------- | ---------------------------------------- | ------------------------------------ | ------------- |
| #<n1>                       | <sub-type>/<slug>--<sub-name> | <worktrees>/<slug>--<sub-name>           | #<pr> → <type>/<slug>                | not-started   |

## Stacks

<!--
One entry per linear stack of PRs driven by `gh stack` (see the stacking-dependent-prs skill). Delete this section when the feature has no stack. List the layers bottom to top; that order is the stack's order. Each layer records whether it is built in parallel or sequentially, and why. Every layer's row in the PR table carries the stack's worktree path once the layer has joined the stack. A stack that exists only as a `gh stack link` link and is not adopted yet uses the link-only form below: it has no stack worktree, and each layer's row keeps the worktree path it already has until the adoption moves the layer into the stack's worktree.
-->

- **Stack `<name>`**: worktree `<worktrees>/<slug>--stack`, trunk `<type>/<slug>` (or `main`)
  1. `#<n1>` `<sub-type>/<slug>--<sub-name>`: sequential, <reason>
  2. `#<n2>` `<sub-type>/<slug>--<sub-name>`: parallel, <reason>
- **Stack `<name>`**: link-only, not adopted (no stack worktree), trunk `<type>/<slug>` (or `main`)
  1. `#<n1>` `<sub-type>/<slug>--<sub-name>`
  2. `#<n2>` `<sub-type>/<slug>--<sub-name>`

## Contracts

<!--
Mirror of the plan's `## Contracts` table with a Realized-in pointer and a Status. Status flips to `locked` once the stub PR merges, the data-only row is documented, or the producer-branch stub is ready.
-->

| Name              | Realization                                              | Realized in                          | Status            |
| ----------------- | -------------------------------------------------------- | ------------------------------------ | ----------------- |
| `<contract-name>` | pre-merge stub PR / stub-on-producer-branch / data-only  | #<pr> or "n/a"    | pending / locked  |

## Bubble-up log

<!--
Concerns raised by any subagent during fan-out, the resolution, and how it was propagated. One entry per concern; newest at the top. The orchestrator owns appending here. Subagents surface concerns; they don't write to this log directly.
-->

- _No concerns yet._

## Local review

<!--
Written by feature-dev-workflow:local-review-loop when a loop on the feature branch hands its must-fix findings to a follow-up sub-PR. The next loop on the branch starts from this section, so its round count and its declined list carry over.
-->

Rounds so far: 0

Declined findings (the finding, the question it failed, the reason):

- _None yet._

## Pending snapshot

<!--
The ordered next actions, refreshed at the end of every work burst and always when the user signals a pause or session end. This is what a cold session executes from: each item names what, where, which skill owns it, and what gates it. `feature-dev-workflow:resuming-a-feature` reads this section after verifying the PR table against GitHub. A snapshot the user has to supplement with a hand-written resume prompt has failed its job.
-->

- _Nothing pending._

## Resume checklist

For a fresh session resuming this work: invoke `feature-dev-workflow:resuming-a-feature` — it executes the steps below, routes by the `status:` frontmatter, and works the `## Pending snapshot`. Fallback if that skill is unavailable:

1. Read this state file in full.
2. Read the plan at the path in the `plan:` frontmatter. If this file is local, a relative path is a path on `feature_branch`: read it in the worktree that `git worktree list` shows on that branch, or with `git show <feature_branch>:<path>` when there is none. The same holds for the spec.
3. Read the spec at the path in the `spec:` frontmatter.
4. Verify each open PR's actual state via `gh pr view <num>`.
5. For each `in-progress` or `draft` row, find the branch or stack in `git worktree list`, `cd` to its live worktree and check `git status -sb` — an `ahead` count in the header means unpushed commits, and no upstream in the header means the branch was never pushed at all.
6. Re-dispatch subagents as needed per `feature-dev-workflow:developing-a-feature` (parallel waves still in flight; the orchestrator watch loop continues), or work the `## Pending snapshot` when development is past.
