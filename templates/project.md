<!--
Paste this block into your project's CLAUDE.md (or AGENTS.md, or GEMINI.md) after installing the feature-dev-workflow plugin. It gives every session the orchestration overview and the operational rules. No placeholders to fill in; the skills discover your repo and your test/lint/typecheck commands from context. Delete this comment after pasting.
-->

## Feature-development workflow

This project uses the `feature-dev-workflow` plugin. Invoke `feature-dev-workflow:planning-a-feature` at feature conception and let the cross-references fan out from there.

```mermaid
flowchart TD
    Start([Feature idea]) --> BS[Brainstorm<br/>intent · scope · design choices]
    BS --> Spec[Write the spec<br/>+ an ADR if the decision is cross-cutting]
    Spec --> Approve{User approves<br/>the spec?}
    Approve -->|revise| BS
    Approve -->|yes| Shape{One PR<br/>or many?}

    Shape -->|single PR| IssueOne[File one issue<br/>feature or bug]
    IssueOne --> PlanS[Write the plan<br/>ordered tasks · dependencies]
    PlanS --> Build[Implement directly<br/>test-first · one commit per task]
    Build --> VerifyS[Verify green<br/>tests · lint · typecheck<br/>each through the memory queue]
    VerifyS --> LocalS[Local review loop<br/>fresh reviewer each round<br/>until no real high or medium finding]
    LocalS --> PR1[Open PR → main<br/>Fixes / Closes the issue]

    Shape -->|many PRs| Epic[File an epic<br/>+ one sub-issue per PR, linked]
    Epic --> PlanM[Write the plan<br/>+ contracts between parallel PRs]
    PlanM --> Branch[Open the feature branch<br/>+ a worktree to orchestrate from]
    Branch --> Wave[Fan out a wave<br/>one worktree + subagent per sub-PR]
    Wave --> Merge[Orchestrator reviews each sub-PR,<br/>merges it, closes its sub-issue]
    Merge --> Done{All sub-PRs<br/>merged?}
    Done -->|next wave| Wave
    Done -->|yes| VerifyM[Verify the integrated branch<br/>green end to end, through the memory queue]
    VerifyM --> LocalM[Local review loop<br/>over the whole feature]
    LocalM --> PR2[Open the integration PR<br/>feature → main · Closes the epic]

    PR1 --> Ship([External review → act on the feedback,<br/>comments checked for growth → merge<br/>plan + state torn down in the same diff])
    PR2 --> Ship
```

Invoke `feature-dev-workflow:planning-a-feature` at conception. It and the `**REQUIRED SUB-SKILL:**` markers inside each skill body drive every box above. Which skill owns which part of the flow:

| Part of the flow | Skill |
| --- | --- |
| Brainstorm → spec → issues → plan → state file | `feature-dev-workflow:planning-a-feature` (calls `superpowers:brainstorming`, `feature-dev-workflow:writing-github-issues`, `superpowers:writing-plans`) |
| Implement (single or multi-PR) | `feature-dev-workflow:developing-a-feature` (with `superpowers:test-driven-development` + `feature-dev-workflow:testing-a-feature`) |
| The worktree fan-out loop + wave merges | `feature-dev-workflow:fanning-out-with-worktrees` |
| Linear stacks of dependent PRs (a PR based on another open PR's branch) | `feature-dev-workflow:stacking-dependent-prs` |
| Cold-session resume of in-flight work (state file → verify → route by phase) | `feature-dev-workflow:resuming-a-feature` |
| Checkpoints between waves & before the integration PR | `feature-dev-workflow:reviewing-feature-progress` |
| End-to-end tests for a new user/consumer-visible flow (once structurally complete) | `feature-dev-workflow:testing-end-to-end` |
| Code comments and doc comments (whether one exists, and what it holds) | `feature-dev-workflow:writing-code-comments` |
| Public-facing docs for what the feature changed (once structurally complete) | `feature-dev-workflow:writing-docs` |
| Verify-before-done | `superpowers:verification-before-completion` |
| Run tests, lint, builds, and other heavy commands without exhausting the machine | `feature-dev-workflow:bounding-heavy-commands` |
| Review the change locally until clean, before a PR opens ready or flips ready | `feature-dev-workflow:local-review-loop` |
| Open / flip pull requests | `feature-dev-workflow:opening-a-pull-request` |
| Loop a PR through automated (Copilot) review until clean (opt-in) | `feature-dev-workflow:copilot-review-loop` |
| Act on review feedback without growing comments into a second account of the code (every round of a review) | `feature-dev-workflow:addressing-review-feedback` |

`superpowers:*` skills come from the [superpowers](https://github.com/obra/superpowers) plugin (a prerequisite, see below).

`simple-english:simple-english` comes from the optional [simple-english](https://github.com/AminBlg/SimpleEnglish) plugin. When it is installed, the skills write PR, issue, doc, release-note, commit-body, and code-comment prose under it. Without it they suggest the install once and continue.

### Project commands (optional)

The skills run your project's checks before claiming work done, discovering the commands from this file, the build config (Makefile, package.json, …), or `gh` (for the repo). If your test / lint / typecheck commands aren't obvious from the build config, name them here so sessions don't have to guess:

- **Test:** `<your test command>`
- **Lint:** `<your lint command>`
- **Typecheck:** `<your typecheck command, or remove this line>`

### Operational rules

The skills teach the workflow discipline when invoked — TDD, verify-before-done, the issue/PR conventions, PR-title hygiene, and the spec/plan/state lifecycle. Don't restate those here; a rule duplicated between this file and a skill drifts. This block carries only what a skill must read from here or can't enforce on its own:

- **Commit conventions:** `feat(<area>): ...`, `fix(<area>): ...`, `refactor(<area>): ...`, `test(<area>): ...`, `chore(<area>): ...`, `docs(<area>): ...`. Area mirrors the module path. (`feature-dev-workflow:opening-a-pull-request` reads this convention from here.)
- **Never `--no-verify`, never `git add -A` / `git add .`.** Stage by name; pre-commit hooks exist for a reason.
- **No GitHub mutation without a fresh confirmation against the specific body about to land, unless the user has already granted that kind of mutation.** Paste the body inline, name the target, wait for an explicit yes. A standing grant (in the conversation, this file, memory, or the state file) replaces the prompt for the action it names only; show the body after it lands. No grant covers the feature's final merge to main (the single-PR feature PR or the integration PR); sub-PR merges follow the state file's recorded `sub_pr_approval` / `sub_pr_target` answers.
