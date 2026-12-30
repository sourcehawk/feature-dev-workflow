# feature-dev-workflow

A plugin for Claude Code, Codex CLI, Antigravity CLI and Gemini CLI that turns feature development into a visible, reviewable process. It packages an end-to-end workflow as a set of composable skills that an agent follows from a feature's conception through to merge.

You invoke one skill at feature conception (`feature-dev-workflow:planning-a-feature`), and the `REQUIRED SUB-SKILL` markers inside each skill body walk the agent to the next step. The [How it works](#how-it-works) diagram below shows the full flow.

## Why this exists

An AI agent can build a whole feature in one session. What you often get is one large diff with no plan behind it. A reviewer cannot tell which decisions were deliberate, and a design mistake shows up only after all the code exists. It is also slow, because one session builds every part in sequence. If that session ends early, its knowledge of the work is lost.

This plugin changes two things: the agent splits the work before it builds, and it keeps the state of the work outside the session.

### Parallel work in reviewable parts

The plan divides the feature into pull requests and defines the interfaces between them. Subagents then build the independent parts at the same time, each in its own Git worktree.

- **Faster implementation.** Independent parts do not wait for each other, so a large feature takes less time from plan to merge.
- **Easier review.** Each pull request covers one part of the feature and is small enough to review on its own.
- **Focused agents.** Each subagent works with the context of its own part, not with the whole feature.

### Resume at any point, from anywhere

Planning ends with a state file that the agent commits to the feature branch and pushes. The file records the phase, the pull requests, the worktrees, the decisions and the next actions. From then on, you can stop at any point and ask a new session to resume the feature, on another machine too, or hand it to a teammate. The new session compares the file with Git and GitHub before it continues, so it starts from what is true now. You do not have to explain the work again.

Before you change machines, push your branches. On the other machine, check out the feature branch before you ask to resume. If your project ignores planning files in Git, the state file stays on the machine that made it.

### Control over the result

- You approve a spec before the agent writes code, so a wrong direction costs a conversation and not a rewrite.
- The plan sets shared conventions, and a checkpoint after each wave of parallel work makes sure that the merged parts still match.
- GitHub issues hold the work, so your team can follow it without access to the agent session.
- Tests and a local review run before a pull request is ready, so reviewers see fewer defects that the agent can find itself.

A small feature stays one pull request and skips the parallel steps. For a one-off fix, skip the planning flow.

## Skills

| Skill | Use when |
| --- | --- |
| `planning-a-feature` | At feature conception, before any code, issue, or plan. Sequences brainstorm, spec, issues, and plan. |
| `writing-github-issues` | About to `gh issue create`/`edit`, or right after a brainstorm that needs an issue. Templates for bug, feature, and epic. |
| `developing-a-feature` | Starting implementation against a committed plan. Routes single-PR vs multi-PR. |
| `resuming-a-feature` | A fresh session picking up in-flight feature work recorded in an orchestration state file — at any phase. Verifies the file against live git/GitHub, then routes to the skill that owns each remaining action. |
| `fanning-out-with-worktrees` | An orchestrator dispatching parallel subagents into per-PR worktrees off a feature branch. |
| `stacking-dependent-prs` | A PR's branch is based on another open PR's branch (a linear stack). Creates, adopts, propagates through, syncs, and merges the stack with `gh stack`, in one dedicated worktree per stack. |
| `reviewing-feature-progress` | Orchestration checkpoints: between fan-out waves, and before the integration PR. |
| `bounding-heavy-commands` | About to run a test suite, linter, build, or type check, or to dispatch subagents that will. Runs every heavy command through a memory queue that all sessions and projects on the machine share, so parallel work queues instead of freezing the machine. |
| `testing-a-feature` | Writing tests for any non-trivial change. Decides the assertion shape (black-box against the contract). |
| `testing-end-to-end` | A structurally-complete feature introduces a new user- or consumer-visible flow. Decides which flows earn an end-to-end test and what each asserts (golden path, not edge cases). |
| `writing-code-comments` | About to write, edit, or delete a comment in source code. Decides whether the comment exists and what it holds: the contract for a doc comment, and the fact that the code cannot show for an inline comment. |
| `addressing-review-feedback` | About to act on review feedback, and before each push of a review fix. Keeps a review round from growing comments into a second account of the code: a script flags each comment that grew, and a fresh agent that does not see the finding judges it. |
| `writing-docs` | A structurally-complete feature changed public-facing docs (README, usage guide, tutorial, API/reference). Writes them to an OSS-grade bar and verifies a reader can use them via a fresh-reader test; defers docstrings, release notes, and specs to their owning skills. |
| `local-review-loop` | A change is about to go up for review in a PR: before it opens ready, or before a draft flips to ready. A fresh reviewer agent reviews the branch each round, until no high or medium finding remains that is real, in scope, and possible in the setting of the code. |
| `opening-a-pull-request` | About to `gh pr create`/`edit`. Draft and ready body templates, issue-linking keywords. |
| `maintaining-architectural-coherence` | Work split across PRs/agents/waves must read as one author. Invoked when agreeing conventions before parallel work, and when reviewing the merged union for structural, interface, naming, and vocabulary drift. |
| `product-epic` | Standalone, upstream of the flow. A product manager has a rough epic — an idea, a few bullets, a draft — that must be scoped and clarified before an engineer can design against it. Surfaces the gaps with a fresh-reader test, refines them with the PM (challenging scope and feasibility), and files the result. |
| `drafting-a-release` | Standalone (not part of the feature flow). About to cut a release: drafts curated release notes that explain the why, proposes the version, and gates `gh release create` on the user. |
| `reporting-a-skill-gap` | Standalone (not part of the feature flow). A skill in this plugin let the work down: the user had to add an instruction by hand, a skill gave wrong or missing guidance, or it did not trigger. Files the gap as an issue on this plugin's repository, with a reproduction a maintainer can replay as a test, and with the user's project details removed. |

## How it works

The flow forks once, on whether the work ships as **one PR** or **many**, and rejoins at the merge. A single PR runs straight through. A multi-PR feature opens a long-lived feature branch and fans the sub-PRs out across isolated worktrees, one wave at a time, with an alignment checkpoint between waves. Two variations sit off this path: sub-PRs that build on each other form a stack, which shares one worktree and is kept in sync with `gh stack`, and a feature can send its sub-PRs straight to `main` instead of ending in an integration PR. The diagram shows the default feature-branch path.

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

You invoke `feature-dev-workflow:planning-a-feature` at conception. It, and the `REQUIRED SUB-SKILL` markers inside each skill body, walk the agent through the rest. The [`templates/project.md`](templates/project.md) paste-in maps each part of the flow to the skill that owns it.

## Prerequisites

This plugin depends on the [superpowers](https://github.com/obra/superpowers) plugin and references its skills directly: `superpowers:brainstorming`, `superpowers:writing-plans`, `superpowers:test-driven-development`, `superpowers:verification-before-completion`, and `superpowers:dispatching-parallel-agents`. It also uses superpowers' `docs/superpowers/{specs,plans}/` path convention, adding a sibling `docs/superpowers/states/` directory for orchestration state files. Install superpowers first.

[Simple English](https://github.com/AminBlg/SimpleEnglish) is optional. When installed, it guides sentence style for prose. The workflow still controls sections, formatting and length. Without it, the skills suggest installation once per session and continue.

Install [GitHub CLI](https://cli.github.com/) and run `gh auth login` if you have not signed in.

The skills that ship a script need Python 3.9 or later as `python3`, with no extra packages. macOS provides it with the Xcode Command Line Tools. A skill whose script cannot run says so once per session and continues with a weaker fallback.

The workflow reviews each sub-PR, and each task of a single PR that has two or more independent tasks, with a skill named `review`. This plugin does not include it. If your host does not have one, add one.

Stacked PRs (a linear chain where each PR builds on the one before it) also need GitHub's official [`gh stack`](https://github.com/github/gh-stack) extension. The skills check for it before any stacked work and ask you to install it if it is missing:

```
gh extension install github/gh-stack
```

For the optional companion skill, run `gh skill install github/gh-stack gh-stack --agent codex --scope user`. For Claude Code, use `--agent claude-code`. For Antigravity CLI, use `--agent antigravity-cli`. For Gemini CLI, use `--agent gemini-cli`.

## Install

### Codex CLI

Open `/plugins` in Codex, search for Superpowers and install it. Then run these commands in a terminal to install the workflow for your user account.

```sh
codex plugin marketplace add sourcehawk/feature-dev-workflow
codex plugin add feature-dev-workflow@feature-dev-workflow
```

For local development, replace the first command with `codex plugin marketplace add /path/to/feature-dev-workflow`. Codex caches the installed files. Reinstall after changing the checkout.

### Claude Code

Install Superpowers from the official plugin marketplace. Then run these commands in Claude Code at user scope.

```
/plugin marketplace add sourcehawk/feature-dev-workflow
/plugin install feature-dev-workflow@feature-dev-workflow
```

For local development, use `/plugin marketplace add /path/to/feature-dev-workflow` as the first command.

### Antigravity CLI

Run these commands in a terminal to install Superpowers and the workflow for your user account.

```sh
agy plugin install https://github.com/obra/superpowers
agy plugin install https://github.com/sourcehawk/feature-dev-workflow
```

To update, run the same commands again. For local development, run `agy plugin install /path/to/feature-dev-workflow`. Antigravity copies the files. Reinstall after changing the checkout.

### Gemini CLI

Run these commands in a terminal to install Superpowers and the workflow for your user account.

```sh
gemini extensions install https://github.com/obra/superpowers
gemini extensions install https://github.com/sourcehawk/feature-dev-workflow
```

To update, run `gemini extensions update feature-dev-workflow`. For local development, run `gemini extensions link /path/to/feature-dev-workflow`, which uses the checkout in place.

### Use the workflow in every project

Append the body of [the user template](templates/user.md) to your user instructions. Keep existing preferences and replace an older workflow block if present. To include the workflow diagram and project rules, add [the project template](templates/project.md) to the project file.

| Host | User instructions | Optional project instructions |
| --- | --- | --- |
| Codex CLI | `~/.codex/AGENTS.md` or `$CODEX_HOME/AGENTS.md` | `AGENTS.md` |
| Claude Code | `~/.claude/CLAUDE.md` | `CLAUDE.md` |
| Antigravity CLI | `~/.gemini/GEMINI.md` | `AGENTS.md` or `GEMINI.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` | `GEMINI.md` |

Start a fresh session in another project and ask which skill to load before planning a feature. Expect `feature-dev-workflow:planning-a-feature` unless the project specifies another skill. Antigravity CLI and Gemini CLI list the skill as `planning-a-feature`, without the prefix. All hosts use the same templates. Update pasted blocks when the templates change.

Keep project memory on to get the most from `bounding-heavy-commands`. In Claude Code that is auto memory, which is on by default. The skill saves the measured memory budget, the memory limit, and the bounded command line of each heavy command there, so a later session starts with them. With memory off, each session measures the commands again, and each first measurement holds the default budget, or runs alone in the queue where there is no hard cap, so the sessions wait for each other more often. A command that a session did not measure starts with a budget of 2 GiB and a limit of 4 GiB. When the limit stops it, the session runs it again with two times the memory.

## Notes

- Intra-plugin skill references are namespaced as `feature-dev-workflow:<name>`.
- Resolve bundled templates and scripts relative to the directory containing the installed `SKILL.md`. Use quoted absolute paths in shell commands so the project stays the working directory.

## License

MIT. See [LICENSE](LICENSE).
