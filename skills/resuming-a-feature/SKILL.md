---
name: resuming-a-feature
description:
  Use when a session starts with a request to resume, continue, or
  pick up in-flight feature work recorded in an orchestration state
  file (docs/superpowers/states/), or when handed a state-file path.
---

# resuming-a-feature

## When to invoke

First action of a fresh session when the user asks to resume, continue, or pick up a planned feature — at any phase: mid-development, mid-review, merge staging, or wrap-up. Skip when no state file exists; there is nothing to resume, so ask what the work is or enter `feature-dev-workflow:planning-a-feature`.

## Why this exists

The state file is the resume contract, but a cold session that only knows "read the state file" still has to derive the rest: which recorded facts to trust versus re-verify, which skill owns each remaining action, and how to re-enter at a phase the development skills' triggers don't name (a feature past active development matches no skill description). Left underivable, the user compensates with a hand-written resume prompt reconstructing what the state file already records. This skill is the protocol; the state file's `## Pending snapshot` section is its input.

## Workflow

### 1. Locate the state file

A user-provided path wins. Otherwise search every checkout: `ls docs/superpowers/states/` in the current directory, then in each worktree listed by `git worktree list`. A committed state file lives on its feature branch, so the main checkout usually has none; a state file that the project does not commit lives in the main checkout. Multiple candidates → ask which feature.

**A planning file that the project does not commit must not stay in a linked worktree.** A session exit can delete it, because git sees a worktree that holds only such files as clean. Check the state file, the spec, and the plan one by one: the project's instructions say that the file is not committed, or they say nothing about it, `git check-ignore <path>` prints its path, and `git ls-files <its directory>` prints nothing. Before anything else, move each such file to the same path in the main checkout, update its path in the state file's frontmatter to the absolute one, and work from there. When the state file moves and the spec or the plan stays, record the branch that they are on as `feature_branch`. A file that git tracks, or that waits for its first commit, stays where it is. When the main checkout already has a copy, compare the two and ask which one is current. In a bare repository, the main checkout is the worktree that the user keeps (`feature-dev-workflow:planning-a-feature` step 2): if the frontmatter does not name it, ask.

### 2. Read it in full, then the plan and spec

Everything: frontmatter (`status`, the `sub_pr_*` configuration, branch/worktree/artifact paths), `## Phases`, the `## PRs / worktrees` table, `## Contracts`, `## Bubble-up log`, `## Pending snapshot`, the resume checklist. Then the plan and spec at the recorded paths. A relative plan or spec path in a state file that the project does not commit is a path on its `feature_branch`, not in the checkout that holds the state file: read it in the worktree that `git worktree list` shows on that branch, or with `git show <feature_branch>:<path>` when there is none (`origin/<feature_branch>` when the branch is not local). They may already be torn down late in the lifecycle; that is normal, not drift.

### 3. Verify before trusting

Resolve relative worktree paths from the main checkout, the first entry in `git worktree list`. Match each branch or stack to its live worktree before using any recorded path, including an absolute path from another machine. If no worktree matches, report the missing checkout. Keep worktree paths relative to the main checkout when updating shared state.

The state file is authoritative for intent, decisions, pointers, and recorded user configuration; live git/GitHub/filesystem are authoritative for every mutable fact. On disagreement, reality wins — reconcile the state file first (commit and push it, or save it in place when the project does not commit it) before proposing any mutation.

| Trust from the file | Verify against live sources |
| ------------------- | --------------------------- |
| Plan/spec paths, slug, issue and PR numbers, branch names, worktree paths | Each PR's actual state: `gh pr view <num> --json state,isDraft,baseRefName,headRefOid,mergedAt` vs the recorded row |
| `sub_pr_approval` / `sub_pr_review_loop` / `sub_pr_target` — explicit user answers; don't re-ask | Each issue's open/closed state (`gh issue view <num> --json state`) |
| Bubble-up resolutions and their propagation records | Each worktree: exists, clean, no unpushed commits (`git -C <path> status --porcelain --branch` — an `ahead` count in the header means unpushed commits; no upstream in the header means the branch was never pushed, so everything on it is unpushed) |
| The `## Pending snapshot`'s intent and ordering | Branch existence (`git rev-parse --verify <branch>`), CI state (`gh pr checks <num>`) |
| Which rows form a stack, and its recorded layer order (the `## Stacks` section) | The stack itself, from its one dedicated worktree (never the main checkout): `gh stack view --json` (order, PR numbers, `needsRebase`); no layer branch checked out in any other worktree, the main checkout included (`git worktree list`), except a parallel layer that has not joined yet, which stays in the temporary worktree its row records; `gh stack --version` works, or stop and ask the user to install it. If the stack exists only as a link on GitHub, with no dedicated worktree, do not adopt it here: adoption rebases and force-pushes the layers. Verify it only from its PRs for now (the PR check above), and propose the adoption as the first mutation in the Step 6 report (`feature-dev-workflow:stacking-dependent-prs` §Adopting a stack that was built by hand). Verify it from its worktree once it is adopted |

### 4. Treat the bubble-up log as settled

Its entries record adjudicated decisions with their why. A fresh session's fresh eyes are not new evidence — don't reopen or silently redo them. If one looks genuinely wrong, raise it with the user; never relitigate it unprompted.

### 5. Route by recorded phase

| `status:` | Re-enter |
| --------- | -------- |
| `planning` | `feature-dev-workflow:planning-a-feature`, at the step the snapshot names |
| `foundational-wave` / `consumer-wave` | `feature-dev-workflow:developing-a-feature` Step 4 → `feature-dev-workflow:fanning-out-with-worktrees`, continuing the recorded wave |
| `review` | The `## Pending snapshot`'s actions, each through the skill that owns it: retargets, body reconciliation, and ready-flips via `feature-dev-workflow:opening-a-pull-request`; pre-flip checkpoints via `feature-dev-workflow:reviewing-feature-progress`; issue closure and reconciliation via `feature-dev-workflow:writing-github-issues`; teardown via `feature-dev-workflow:developing-a-feature` Step 7 |
| `merged` | Remaining wrap-up items from the snapshot only (worktree deletion after the unpushed-commit check, teardown). Do not close the epic; that is the user's decision |

Resuming changes who is at the keyboard, not who holds the merge button: `feature-dev-workflow:developing-a-feature`'s merge guard still governs, and no `gh pr merge` runs beyond what `sub_pr_approval` / `sub_pr_target` already configured.

### 6. Report before mutating

One reconciled summary to the user: the feature, the phase, per-PR reality against the recorded rows, every divergence found and fixed, and the next actions from the snapshot. Then confirm the first mutation — resuming is not standing consent for the backlog.

## The Pending snapshot contract (producing side)

Resume quality is determined before a session ends, not after the next one starts. At the end of every work burst — and always when the user signals a pause or a session end — refresh the state file's `## Pending snapshot`: the ordered next actions, each carrying what, where, which skill owns it, and what gates it, with enough context that a cold session could execute from the file alone. If the user has to hand-write a resume prompt reconstructing the state, the snapshot failed its job.

A snapshot also fails when the file does not survive the session. Commit and push it; when the project does not commit it, refresh it in the main checkout, and move it there first if it is still in a linked worktree (Step 1).

## Red flags

| Thought | Reality |
| ------- | ------- |
| "The row says draft, so it's a draft" | Rows record the past; `gh pr view` is the present. Verify every mutable fact before acting on it. |
| "The user's resume prompt describes the state, that's enough" | Prompts go stale exactly like rows. Read the file, verify live, reconcile — then act. |
| "This bubble-up decision looks wrong, I'll redo it properly" | It records an adjudication with its why. Raise it with the user if genuinely suspect; don't silently reopen it. |
| "Development is done, so developing-a-feature doesn't apply anymore" | Its merge guard, state-file contract, and Step 7 teardown still govern. Route each remaining atom through the skill that owns it. |
| "I'll work through the snapshot, no need to check GitHub first" | The snapshot was true when written. A human may have merged, retargeted, or commented since. Verify, reconcile, then execute. |
