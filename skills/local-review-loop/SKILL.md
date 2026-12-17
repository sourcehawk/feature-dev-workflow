---
name: local-review-loop
description: Use when a change is about to go up for review in a pull request, such as before `gh pr create` for a PR that is ready for review or before flipping a draft PR to ready, or when asked to review a branch locally until it is clean.
---

# local-review-loop

## Overview

A review round on a pull request costs a push, a CI run, and a wait for the reviewer, often many minutes and sometimes hours. A local round costs a few minutes. So the defects that a reviewer will find get found and fixed before the PR opens, and the review on the PR finds little.

**The loop:** a fresh reviewer agent reviews the whole diff. You sort its findings with four questions and fix each finding that passes all four. Then a new fresh reviewer reviews again. The loop ends on the first round in which no high or medium finding passes the four questions.

## When to run it

- Before `gh pr create` for a PR that opens ready for review.
- Before you flip a draft PR to ready.
- When the user asks for a local review of a branch until it is clean.

A draft PR that opens early for direction feedback does not need the loop yet. The loop runs before that draft flips to ready.

If the PR is a sub-PR in a fan-out, the orchestrator's two-stage review in `feature-dev-workflow:fanning-out-with-worktrees` (Step 5, item 2) is its local review. Do not run this loop on it as well.

## One round

1. **Commit the change.** The reviewer reads committed history. Stage the files of the change by name. Leave edits that are not part of the change uncommitted. If you cannot tell whether an edit belongs to the change, ask the user, or the agent that dispatched you. Run the project's tests before the commit: a round on code that does not pass its tests reviews the wrong thing. **REQUIRED SUB-SKILL:** `feature-dev-workflow:bounding-heavy-commands` before you run them, here and in step 6.
2. **Find the range.** Run `git fetch <remote>`, then `git merge-base <remote>/<target> HEAD` and `git rev-parse HEAD`, where `<target>` is the branch that the PR targets and `<remote>` is the remote that holds it: `origin` in most clones, the upstream remote in a fork. Write the two commits that they print into the range, as `<base>..<head>`. A shell variable does not last until the next command, and an empty base gives an empty diff that looks clean. Each round reviews the whole range, not only the last fix: a fix can break code that an earlier round passed.
3. **Get a fresh review.** A new reviewer each round, never the agent that wrote the code and never the reviewer of the round before: each one sees the diff with no memory of why it looks the way it does. Give the reviewer this context:
    - The scope: the tracking issue and its acceptance criteria, or the user's request, and what is out of scope.
    - The setting: the facts about how the code runs that decide which failures can happen. Who calls it, how often, at what scale, with which concurrency, and across which trust boundary.
    - The range.
    - The declined list: each finding that earlier rounds declined, with its reason.

    Choose the reviewer in this order. The reviewer only reads. A skill whose purpose is to commit, push, post to GitHub, request a review on a PR, or open a PR is never the reviewer, whatever its name. A review skill that does one of these only behind an option is a reviewer: run it without that option.
    1. If the project's or the user's instructions name a skill or command for a local review of a diff, use it.
    2. If the user has a skill installed for a general review of a diff for defects, use it. Look for it in your list of available skills. A skill that covers one area only (such as security), only simplifies code, or only checks style is not a general review.
    3. Otherwise, fill `${CLAUDE_PLUGIN_ROOT}/skills/local-review-loop/templates/reviewer-prompt.md` and dispatch it to a new subagent with read access.

    When you use the user's skill, dispatch a new subagent that runs it on the range, with the context above in its prompt. Running it in your own session makes you the reviewer. Tell the subagent not to use options that post to GitHub or change files. Use the skill's default depth unless the user's instructions name another. If it cannot take the context, run it anyway: step 4 still sorts its findings. If its severity labels differ from high, medium, and low, map each finding with the definitions in the template. A finding that the skill itself marks as not caused by this change fails the second question of step 4.

    If you cannot dispatch an agent, review the range yourself with the template. Say in your report that the review was not independent.
4. **Sort each high and medium finding with the four questions.** **REQUIRED SUB-SKILL:** `superpowers:receiving-code-review` for the first question. When every answer is yes, the finding is a must-fix:

    | Question | A "no" looks like |
    | --- | --- |
    | Is it true about the code as it is now? | The code already handles the case, or the reviewer misread it. |
    | Does this change cause it or make it worse? | The defect is in code that the diff does not touch, and the diff does not make it more likely. |
    | Can it happen in this setting? | A race in a program with one thread, a hostile input on a path that only trusted code calls, a load the system never sees. |
    | Does it need a fix, and not a new feature or a preference? | A new option, a new output format, a style that the project's conventions do not ask for. |

    Each finding that fails a question goes on the declined list with the question and a one-line reason. The reviewer's severity does not change the answers: a high finding that this change neither causes nor makes worse is still declined. A defect in code that the diff does not touch can still be one that this change makes worse, for example when a new caller now reaches it. A low finding never makes a round a must-fix round. In a round that commits must-fix fixes, also fix each low finding that passes the four questions, is in code that this change wrote, and has a small fix. In a round without one, leave the low findings: a fix after the last round is a change that no round reviewed.
5. **Fix each must-fix finding.** If the branch is the feature branch of a multi-PR feature, do not commit the fix on it: route each must-fix finding as `feature-dev-workflow:developing-a-feature` Step 5 says, and end the loop here without steps 6 and 7. A loop that ends here is not clean, and §After the loop does not apply: go back to that step, which runs the loop again after the follow-up sub-PRs merge. **REQUIRED SUB-SKILL:** `feature-dev-workflow:addressing-review-feedback` before the first edit of the round. Its review base is the head before the first fix of round 1, the same in every round: comments that the change wrote before the loop are text from before the review. A local round has no thread to reply to and no push, so its step 10 does not apply, and in its step 11 you commit only the files of the fix, staged by name. A finding of wrong behavior gets a test that fails without the fix (`superpowers:test-driven-development`).
6. **Verify and commit.** Run the project's tests, lint, and type check. Commit the fixes with the project's commit convention.
7. **Go to the next round**, or stop.

## When to stop

Stop on the first round in which no high or medium finding is a must-fix. Before you call it clean, run the last check of `feature-dev-workflow:addressing-review-feedback` ("After the last round") if any round made an edit. An edit that this check causes is one more round. The rounds before it do not count toward anything: the findings decide, not a number. When the user set a limit on rounds, stop at that limit and report what remains. When the user tells you to stop the loop, that is a limit too: finish the commit of the fix in progress, then stop, and tell the user each must-fix finding that is not fixed. When the user tells you to open the PR now, do the same, then go on with §After the loop.

A finding can repeat one on the declined list, in any wording. Decline it again with the earlier reason. If a change since then makes it valid, sort it again. A finding that asks to undo the fix of an earlier round is a contradiction: do not change the code again. If you are in an interactive session, show the user both positions and let them decide. If you are an autonomous subagent, report both positions to the agent that dispatched you. Either way, wait for the decision: the round is not clean until it comes.

If a round after the third still holds a must-fix finding, tell the user what each round found, and go on. If you are an autonomous subagent, report it to the agent that dispatched you, and wait for its decision. Findings that keep coming in new places often point at a design problem that a patch does not reach. The user can decide to stop and rethink.

## After the loop

- If the loop ran before a PR opens or flips ready, go on with `feature-dev-workflow:opening-a-pull-request`. That skill does not run the loop again for the same head. If the user only asked for a review, report the result and stop. Do not open or change a PR.
- Your sorting table stays in your own notes. It does not go in the PR body, a commit message, or a PR comment. When an orchestrator dispatched you, it goes in your report to the orchestrator.
- Give the user, in your report, each declined finding that is real but out of scope, as a possible follow-up. Do not file an issue for it without the user's confirmation.
- A clean local loop does not replace the review on the PR. It makes that review short. When the user asked for `feature-dev-workflow:copilot-review-loop`, run it after the PR opens, as before.

## Red flags

| Thought | Reality |
| --- | --- |
| "The tests pass, so the PR is ready to open" | Tests check what you thought of. A fresh reviewer finds what you did not, in minutes instead of a PR round. Run the loop. |
| "I wrote it carefully, so I can review it myself" | The author reads the code as it was meant to be. A fresh agent reads it as it is. Dispatch one. |
| "The plugin has its own reviewer prompt, so I use that" | The user installed a review skill for a reason. Use it, with the scope, the setting, and the declined list. The template is the fallback. |
| "The reviewer marked it high, so I fix it" | Severity is the reviewer's guess about impact. The four questions decide. A high finding that this change neither causes nor makes worse is declined. |
| "It is a good idea, so I add it while I am here" | A good idea that the scope does not ask for is a new feature. Decline it and give it to the user as a follow-up. |
| "It can happen in theory" | The question is whether it can happen in this setting. Name the caller or the input that causes it. If you cannot, decline it. |
| "The fix was small, so I only review the fix" | A fix can break code that an earlier round passed. Each round reviews the whole range. |
| "The same reviewer knows the context, so I ask it again" | It also knows its own earlier findings and your answers, and it stops looking. A new reviewer each round. |
| "This is round four, so I stop and open the PR" | The count is not evidence. A must-fix finding gets its fix and another round, unless the user set a limit. |
| "The user said to stop, or to open the PR now, but the skill says the findings decide" | The user's instruction is a limit. Stop, and name each must-fix finding that is not fixed. Open the PR only when the user asked for that. |
| "The reviewer will raise the declined points again, so I just fix them" | Give it the declined list. A repeat gets the earlier reason, not a change. |
