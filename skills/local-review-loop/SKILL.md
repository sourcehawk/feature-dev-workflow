---
name: local-review-loop
description: Use when a change is about to go up for review in a pull request, such as before `gh pr create` for a PR that is ready for review or before flipping a draft PR to ready, or when asked to review a branch locally until it is clean.
---

# local-review-loop

For `${CLAUDE_PLUGIN_ROOT}`, substitute the absolute directory above `skills/` in this installed skill's path before reading files or running commands. Do not rely on a shell variable.

## Overview

A review round on a pull request costs a push, a CI run, and a wait for the reviewer, often many minutes and sometimes hours. A local round costs a few minutes. So the defects that a reviewer will find get found and fixed before the PR opens, and the review on the PR finds little.

**The loop:** a fresh reviewer agent reviews the whole diff. You sort its findings with four questions and fix each finding that passes all four. Then a new fresh reviewer reviews again. The loop ends on the first round in which no high or medium finding passes the four questions.

## When to run it

- Before `gh pr create` for a PR that opens ready for review.
- Before you flip a draft PR to ready.
- When the user asks for a local review of a branch until it is clean.

A draft PR that opens early for direction feedback does not need the loop yet. The loop runs before that draft flips to ready.

If the PR is a sub-PR in a fan-out, the orchestrator's two-stage review in `feature-dev-workflow:fanning-out-with-worktrees` (Step 5, item 2) is its local review. Do not run this loop on it as well.

## Before the first round

1. **Commit the change and verify it.** Stage the files of the change by name and commit them. If the working tree still holds edits that are not part of the change, stop and ask the user, or the agent that dispatched you, what to do with them: the tests and the comment checks of the loop read the working tree. Then run the project's tests. **REQUIRED SUB-SKILL:** `feature-dev-workflow:bounding-heavy-commands` before you run them, here and in each round.
2. **Find the base.** Run `git fetch <remote>`, then `git merge-base <remote>/<target> HEAD`, where `<target>` is the branch that the PR targets and `<remote>` is the remote that holds it: `origin` in most clones, the upstream remote in a fork. Write the commit that it prints into your notes. A shell variable does not last until the next command.
3. **Start the declined list and the round count.** Both start empty, unless the state file of the feature has a `## Local review` section from an earlier loop on this branch. Then start from that section: its rounds count toward the stop after round three.

## One round

1. **Dispatch a fresh reviewer.** Fill `${CLAUDE_PLUGIN_ROOT}/skills/local-review-loop/templates/reviewer-prompt.md` and dispatch it to a new subagent with read access. The range is `<base>..<head>`: the base from above and the head from `git rev-parse HEAD`, both written out. A new agent each round, never the agent that wrote the code and never the reviewer of the round before: each one sees the diff with no memory of why it looks the way it does. The template tells the reviewer to use the user's own code-review skill when it has one that can review a local commit range.

    If you cannot dispatch an agent, review the range yourself with the template, and say in your report that the review was not independent.
2. **Check that a review took place.** The report must name the range and the files that the reviewer read. If it does not, or it says that the review stopped early, the round has no review: dispatch a new reviewer with the template, and tell it to review the range itself. An empty report on a non-empty range is never a clean round.
3. **Sort each high and medium finding with the four questions.** **REQUIRED SUB-SKILL:** `superpowers:receiving-code-review` for the first question. When every answer is yes, the finding is a must-fix:

    | Question | A "no" looks like |
    | --- | --- |
    | Is it true about the code as it is now? | The code already handles the case, or the reviewer misread it. |
    | Does this change cause it or make it worse? | The defect is in code that the diff does not touch, and the diff does not make it more likely. |
    | Can it happen in this setting? | A race in a program with one thread, a hostile input on a path that only trusted code calls, a load the system never sees. |
    | Does it need a fix, and not a new feature or a preference? | A new option, a new output format, a style that the project's conventions do not ask for. |

    Each finding that fails a question goes on the declined list with the question and a one-line reason. The reviewer's severity does not change the answers: a high finding that this change neither causes nor makes worse is still declined. A defect in code that the diff does not touch can still be one that this change makes worse, for example when a new caller now reaches it. A low finding never makes a round a must-fix round. In a round that has a must-fix finding, also fix each low finding that passes the four questions, is in code that this change wrote, and has a small fix.
4. **If no finding is a must-fix, the round is clean.** Go to §When to stop.
5. **If the branch is the feature branch of a multi-PR feature, do not fix on it.** Write the round count and the declined list into the `## Local review` section of the state file. Hand all must-fix findings of the round to `feature-dev-workflow:developing-a-feature` Step 5, and end the loop. A loop that ends here is not clean.
6. **Fix each must-fix finding.** **REQUIRED SUB-SKILL:** `feature-dev-workflow:addressing-review-feedback` before the first edit of the round. A local round has no thread to reply to and no push. A finding of wrong behavior gets a test that fails without the fix (`superpowers:test-driven-development`).
7. **Verify and commit.** Run the project's tests, lint, and type check. Stage the files of the fix by name and commit them with the project's commit convention. Then start the next round.

    **OPTIONAL SUB-SKILL:** `simple-english:simple-english` for the prose of each commit body. If it is available, load it before you draft and write the sentences under it. Where its formatting rules (headings, bold, lists, or its register for chat replies) differ from the host skill or its template, the host skill and its template win. It sets sentence style only: the subject line keeps the project's commit convention. If the skill is not available, do not stop or wait for it. If you have not already done so in this session, tell the user once that it can be installed from [Simple English](https://github.com/AminBlg/SimpleEnglish) with the host’s plugin installer. Then write short, plain, active sentences without it.

## When to stop

- **A clean round.** If any round made an edit, first run the last check of `feature-dev-workflow:addressing-review-feedback` ("After the last round"). An edit that this check causes is one more round.
- **The user stops the loop, sets a limit on rounds, or tells you to open the PR now.** Finish the commit of the fix in progress, stop, and tell the user each must-fix finding that is not fixed.
- **After round three, when a must-fix finding remains.** Tell the user what each round found and ask whether to go on. Wait for the answer, also when the user said earlier that they are away. If you are an autonomous subagent, report it to the agent that dispatched you and wait for its decision. Findings that keep coming in new places often point at a design problem that a patch does not reach.

A finding can repeat one on the declined list, in any wording. Decline it again with the earlier reason. If a change since then makes it valid, sort it again.

A finding that asks to undo the fix of an earlier round is a contradiction: do not change the code again. Show both positions to the user, or report them to the agent that dispatched you, and wait for the decision. The round is not clean until it comes.

## After the loop

- If the loop ran before a PR opens or flips ready, go on with `feature-dev-workflow:opening-a-pull-request`. It pushes the reviewed head and does not run the loop again for the same head. If the user only asked for a review, report the result and stop. Do not open or change a PR.
- Your sorting table stays in your own notes. It does not go in the PR body, a commit message, or a PR comment. When an orchestrator dispatched you, it goes in your report to the orchestrator.
- Give the user, in your report, each declined finding that is real but out of scope, as a possible follow-up. Do not file an issue for it without the user's confirmation.
- A clean local loop does not replace the review on the PR. It makes that review short. When the user asks for `feature-dev-workflow:copilot-review-loop`, it runs after the PR opens.

## Red flags

| Thought | Reality |
| --- | --- |
| "The tests pass, so the PR is ready to open" | Tests check what you thought of. A fresh reviewer finds what you did not, in minutes instead of a PR round. Run the loop. |
| "I wrote it carefully, so I can review it myself" | The author reads the code as it was meant to be. A fresh agent reads it as it is. Dispatch one. |
| "I run the user's review skill in my own session, it is faster" | Then you are the reviewer. The template sends the skill to a fresh subagent, with the scope, the setting, and the declined list. |
| "The reviewer returned no findings, so the round is clean" | Only when its report names the range and the files that it read. A skill that reviews only open PRs, or only uncommitted changes, returns nothing on a committed range. |
| "The reviewer marked it high, so I fix it" | Severity is the reviewer's guess about impact. The four questions decide. A high finding that this change neither causes nor makes worse is declined. |
| "It is a good idea, so I add it while I am here" | A good idea that the scope does not ask for is a new feature. Decline it and give it to the user as a follow-up. |
| "It can happen in theory" | The question is whether it can happen in this setting. Name the caller or the input that causes it. If you cannot, decline it. |
| "The fix was small, so I only review the fix" | A fix can break code that an earlier round passed. Each round reviews the whole range. |
| "The same reviewer knows the context, so I ask it again" | It also knows its own earlier findings and your answers, and it stops looking. A new reviewer each round. |
| "This is round four and the user is away, so I keep going" | After round three, the user or the dispatcher decides whether the loop goes on. Ask and wait. |
| "The user said to stop, or to open the PR now, but the findings decide" | The user's instruction is a limit. Stop, and name each must-fix finding that is not fixed. Open the PR only when the user asked for that. |
| "The reviewer will raise the declined points again, so I just fix them" | Give it the declined list. A repeat gets the earlier reason, not a change. |
