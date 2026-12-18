---
name: copilot-review-loop
description:
  Use when asked to run a review loop on a PR, drive a PR's automated
  (Copilot) review to clean, or repeatedly request-and-address review
  until nothing new comes back.
---

# copilot-review-loop

For `${CLAUDE_PLUGIN_ROOT}`, substitute the absolute directory above `skills/` in this installed skill's path before reading files or running commands. Do not rely on a shell variable.

## When to invoke

When the user asks to loop a PR through automated review until it is clean — "run a review loop on #N", "get Copilot to review this and address everything", "keep requesting review until it's resolved". Also invoked from the two opt-in gates in `feature-dev-workflow:developing-a-feature` (sub-PRs, and the PR to main).

Not for a single one-off review pass — that is the `review` skill (local diff review) or a single `gh pr edit --add-reviewer`. This skill is the *loop*: request, wait, triage, address, re-request, until clean.

## The mechanism (verified — do not improvise the commands)

Copilot review is requested **only** through `gh pr edit`. The REST `requested_reviewers` endpoint rejects Copilot (it accepts human logins and team slugs only), so `gh api .../requested_reviewers -f "reviewers[]=copilot-..."` returns 422. Use:

```
gh pr edit <pr> --add-reviewer "@copilot"
```

Requires `gh` ≥ 2.88.0 (`gh --version`). Not available on GitHub Enterprise Server.

| Need | Command / identity |
| --- | --- |
| Request the review (first round) | `gh pr edit <pr> --add-reviewer "@copilot"` |
| Re-request after Copilot already reviewed | `gh pr edit <pr> --remove-reviewer "@copilot"` then `--add-reviewer "@copilot"`. Re-requesting is **unreliable** — it sometimes produces a fresh review (even on the same commit) and sometimes silently does nothing. Never assume it fired; confirm by watermark (next row). |
| Confirm a *new* review actually arrived | a Copilot review in `/pulls/<pr>/reviews` with `submitted_at` newer than the watermark you captured before re-requesting. This is the only reliable signal — not the exit code of `gh pr edit`. |
| Confirm it attached (gh can exit 0 without attaching) | `gh pr view <pr> --json reviewRequests` → expect a reviewer with login `Copilot` |
| Copilot's author login in `/pulls/<pr>/reviews` | `copilot-pull-request-reviewer[bot]` (this is the watermark filter) |
| List open review threads | `gh api graphql` on `PullRequest.reviewThreads` → `id`, `isResolved`, `viewerCanResolve` |
| Resolve a thread | `gh api graphql` mutation `resolveReviewThread(input:{threadId:"<id>"})` (GraphQL only; no REST) |
| Reply in a comment thread | `gh api repos/{owner}/{repo}/pulls/{pr}/comments/{id}/replies -f body=...` |
| Read a review's **suppressed comments** | They live in the review's own `body`, not in `/pulls/<pr>/comments`. Each finding sits in a collapsed `<details><summary>Suppressed comments (N)</summary>` block under a `**<path>:<line>**` heading. They carry no comment id and no thread, so they can be neither replied to nor resolved — their disposition goes in the round's PR-level comment instead (Step 5), never nowhere. Command in Step 4. |
| Post the round's suppressed-finding dispositions | `gh pr comment <pr> --body-file <file>` — one per round (Step 5), the substitute for a threaded reply when there is no thread. |
| Choose the review **effort level** (lite / balanced) | No command does this. See §Review effort level is a precondition. |

## Review effort level is a precondition

Copilot code review runs at one of two effort levels. **Lite** is the default: fast, targeted feedback on common issues. **Balanced** buys deeper analysis of complex logic, security-sensitive code, and cross-cutting changes from a higher-reasoning model, for more AI credits. A substantive change is worth balanced; a one-line correction is not.

**No command sets it — do not improvise one.** `gh pr edit --add-reviewer "@copilot"` takes no effort argument, the `copilot_code_review` ruleset rule carries only `review_on_push` and `review_draft_pull_requests`, and no REST or GraphQL field exposes the setting. It is a human choice in the GitHub UI, and where that choice lives depends on how the review is triggered:

| How the review is triggered | Where a human sets the level | What the choice covers |
| --- | --- | --- |
| The loop requests it explicitly | the effort selector beside Copilot in the PR's **Reviewers** section | that one review only |
| Auto-review on push produces it | **Settings → Copilot → Code review → Review effort level** on the repository, or on the organization, which the repository overrides | every automatic review in that repository |

**Raise it before the first request, never after the review lands.** The level applies to reviews requested after it is set, so discovering mid-loop that a substantive change drew a lite review costs a whole round to correct. Judge it at entry, alongside the take-stock checks below, and route it by the same context split as pushback:

- **Interactive (standalone, or the PR-to-main gate):** when the change is substantive, say so before requesting and ask the user to select balanced — in the Reviewers selector for a one-off, or in repository settings if the repo auto-reviews on push. Then request.
- **Autonomous multi-PR fan-out (sub-PR gate):** do not pause for it. The repository default governs; if a sub-PR is substantive enough that a lite review is a real gap, log it as a bubble-up concern in the state file's `## Bubble-up log` and continue.

**The review body is the only record of the level, and not every review carries it.** A review can state its level in a labelled line of its body, `**Review effort:** <level>`, sometimes after an emoji and not always as the last line. Step 4 reads the body each round: when that line is present, report the level it states and name the line as your source. When it is absent, say that this review does not state its level, and report none. A missing line does not mean lite, a mention of effort elsewhere in the body is not the line, and how thorough the review looks is evidence of nothing.

## When the host forwards review comments, only request the review

Some hosts watch the PR and send each new review comment into the session as a message, and say in their instructions how to answer it. When your instructions say that review feedback arrives this way, or such a message already arrived, the host runs the loop's waiting and delivery, and the loop's own GitHub work shrinks to requesting the review. Run the loop below with these changes:

- **Take stock once on entry, then let the forwarded messages bring the rest.** A host forwards new comments, so a comment that was already on the PR when the loop started may never arrive. Run the entry check of the loop once, and skip each comment that the host already forwarded. After that, do not launch the wait script, do not poll `/pulls/<pr>/reviews`, and do not list review threads to find new comments. When a forwarded comment arrives, go to Step 4 with it.
- **Answer each comment the way the host's instructions say, and only that way.** Its reply channel replaces the threaded `gh api .../replies` reply of Step 5 (b). Do not post both: the second reply duplicates the first on the PR. Resolve the thread with `resolveReviewThread` only when the host's instructions do not say that the host resolves it. If the forwarded message carries no thread id, look up the id of that comment's thread to resolve it. When a comment needs the user's decision and the host names a way to ask the user, use that way for the pushback.
- **A round is one review, not one comment.** When the first comment of a new review arrives, read that review once: its body with the Step 4 command, unless the forwarded messages carry it, and its list of comments with `gh api --paginate repos/{owner}/{repo}/pulls/<pr>/reviews/<review-id>/comments`. The body holds the suppressed findings and the effort line, and their dispositions still go in the round's PR-level comment. The list tells you which comments belong to the round. A comment that was on the PR before the loop started is never forwarded: handle it from the list, and answer it with the threaded reply of Step 5. When a comment posted after the loop started is not forwarded yet, end your turn and handle it when it arrives. Push, request the review, and apply the termination rules only after every comment of the round is answered. This is one read per review, not a poll.
- **After you push the round's fixes, request the review, then end your turn.** On a repo that auto-reviews on push, the push is the request, so do nothing more. On a repo that does not, re-request with remove-then-re-add and confirm that Copilot attached (Steps 1 and 2). Do not wait: the host wakes the session with the next review's comments.
- **A review with no posted comments sends you nothing, so do not claim clean from silence.** Report that you pushed the fixes and requested a review, and that the host will forward any new findings. The first forwarded comment of a newer review starts the next round. The termination rules below still decide each round's findings: a repeat, a contradiction, and the user's round limit stop the loop the same way.
- **When the user asks whether the PR is clean, or resumes the loop, read the reviews once with the Step 4 command.** A Copilot review newer than your last push with no posted and no suppressed findings is clean. A review newer than the push that only suppressed findings starts a round from its body. No review newer than the push means the request has not produced one yet. Note the time of each request: a request fails only when 15 minutes pass after it with no newer review, the same timeout the wait script uses. Before that, report that the review is pending and do not request again. On a repo that auto-reviews on push, a missing review is latent, not failed, so never request again, as Step 6 says. On a repo that does not, re-request once after the first request failed. When that request also fails, stop and recommend the on-push ruleset as Step 6 does.

When nothing says that the host forwards review comments, run the loop below as written.

## The loop

```dot
digraph review_loop {
    "Un-triaged review on\ncurrent head?" [shape=diamond];
    "Repo auto-reviews on push?\n(review arrives without a request)" [shape=diamond];
    "Capture watermark, request Copilot" [shape=box];
    "Attached?" [shape=diamond];
    "Copilot unavailable:\ntriage existing human comments, exit" [shape=box];
    "Wait in BACKGROUND for new review" [shape=box];
    "Triage every finding: posted\n+ suppressed (receiving-code-review)" [shape=box];
    "Address: apply correct, push back on wrong" [shape=box];
    "New actionable findings\nOR unresolved threads?" [shape=diamond];
    "Findings only repeat or contradict\nearlier ones, or the user's\nround limit is reached?" [shape=diamond];
    "Done: clean" [shape=doublecircle];
    "Stop, report what remains" [shape=box];

    "Un-triaged review on\ncurrent head?" -> "Triage every finding: posted\n+ suppressed (receiving-code-review)" [label="yes"];
    "Un-triaged review on\ncurrent head?" -> "Repo auto-reviews on push?\n(review arrives without a request)" [label="no"];
    "Repo auto-reviews on push?\n(review arrives without a request)" -> "Wait in BACKGROUND for new review" [label="yes: wait for it"];
    "Repo auto-reviews on push?\n(review arrives without a request)" -> "Capture watermark, request Copilot" [label="no: request"];
    "Capture watermark, request Copilot" -> "Attached?";
    "Attached?" -> "Copilot unavailable:\ntriage existing human comments, exit" [label="no"];
    "Attached?" -> "Wait in BACKGROUND for new review" [label="yes"];
    "Wait in BACKGROUND for new review" -> "Triage every finding: posted\n+ suppressed (receiving-code-review)";
    "Triage every finding: posted\n+ suppressed (receiving-code-review)" -> "Address: apply correct, push back on wrong";
    "Address: apply correct, push back on wrong" -> "New actionable findings\nOR unresolved threads?";
    "New actionable findings\nOR unresolved threads?" -> "Findings only repeat or contradict\nearlier ones, or the user's\nround limit is reached?" [label="yes"];
    "Findings only repeat or contradict\nearlier ones, or the user's\nround limit is reached?" -> "Capture watermark, request Copilot" [label="no"];
    "Findings only repeat or contradict\nearlier ones, or the user's\nround limit is reached?" -> "Stop, report what remains" [label="yes"];
    "New actionable findings\nOR unresolved threads?" -> "Done: clean" [label="no"];
}
```

**On entry, before the first request — take stock.** Before you touch the reviewer, look at what is already on the PR:

- **An un-triaged review on the current head is this round's review — triage it, do not request another.** List Copilot reviews (`gh api .../pulls/<pr>/reviews`, author `copilot-pull-request-reviewer[bot]`) with their bodies, plus the open threads — the entry check is the one path where nothing hands you the review body, so a projection that drops `body` hides that round's suppressed findings. If a Copilot review already covers the current head commit and its findings are unaddressed, go straight to triage (Step 4). Firing `--add-reviewer` on top of an un-triaged review just duplicates the request and re-surfaces the same comments.
- **If the repo auto-reviews on push, pushing is the trigger — never stack an explicit request on it.** Check the PR timeline for "review requested due to automatic review settings", or a ruleset that runs Copilot review on push. When that is on, a push produces the review by itself, so an explicit `--add-reviewer` on top double-fires. This is the same rule Step 6 relies on for re-requests, applied to the first request too.

Fall through to Step 1's explicit request only when there is nothing current to triage **and** a push will not produce the review for you — the PR has never been reviewed and the repo does not auto-review, or the only existing review predates the latest push (its comments are on stale code).

One cycle, in order:

1. **Capture the watermark, then request — only when the entry check says you need to.** `SINCE=$(date -u +%Y-%m-%dT%H:%M:%SZ)` *before* `gh pr edit <pr> --add-reviewer "@copilot"`. The watermark is what distinguishes the new review from a stale one left by an earlier round. Skip this step and go straight to triage (Step 4) when a current un-triaged review already exists, or when a push you are about to make will auto-trigger the review.
2. **Confirm Copilot attached.** `gh pr view <pr> --json reviewRequests`. If Copilot is **not** in the list, it is unavailable for this repo/plan (or `gh` is too old / this is GHES). Do **not** start waiting — there is no reviewer to produce a review. Instead do one triage pass over any human comments already on the PR (Step 4), state that Copilot review is unavailable, and exit. There is no loop without an automated reviewer to re-request.
3. **Wait for the review.** If the host wakes you on background exit, use its background command tool. Otherwise use the foreground fallback below. Run the wait script once.

   ```
   "${CLAUDE_PLUGIN_ROOT}/skills/copilot-review-loop/templates/await-copilot-review.sh" <pr> "$SINCE"
   ```

   It polls `gh api .../pulls/<pr>/reviews` for a Copilot review newer than `$SINCE` and exits 0 (printing the review) when one lands, or 124 on timeout. Do **not** write a foreground `sleep`/`until` loop — foreground sleep is blocked and it freezes the session.

   **For a background wait, use one shell.** Its exit is the signal, and its output file holds the result. A subagent waits the same way as a top-level session:

   - **End your turn after the launch.** The harness re-invokes the session when the script exits.
   - **On every wake, read the task's status and exit code from the harness, then its output file.** Exit 0: go on to Step 4 with the review it printed. Exit 124: go to Step 6's timeout rule. Any other exit: the script failed before it could wait, so report the exit code and its output, and do not wait again. Still running: end your turn again. An empty output file alone does not show that the script still runs, because a failed script can exit without output.
   - **If your harness gives no wake on a background exit, or you cannot tell that it does, run the same script in the foreground instead,** with an interval and a timeout below your tool's command limit, for example `await-copilot-review.sh <pr> "$SINCE" 30 540`. It ends by itself, so nothing is left running.

   Never start a second command to learn when the wait script has ended. A watcher such as `until ! pgrep -f "await-copilot-review.sh <pr>"` never exits: `pgrep -f` matches whole command lines, and the watcher's own `bash -c` line holds the pattern, so it always finds itself. The same holds for `ps | grep` on that name.

   **Before you report back or hand off, no background shell you started may still run.** List your background tasks and stop any that is still live, such as a wait script that you left behind when you stopped early. A finished subagent with a live background shell stays alive, and the user sees it as still running.
4. **Triage every finding the review carries — the comments it posted *and* the comments it suppressed** — plus any human comments already on the PR. Copilot posts some findings as inline comments and withholds others into a `Suppressed comments (N)` block in the review body; a review can carry both, or carry suppressed findings alone with nothing posted at all. The body is also where a review states its effort level, when it states one (§Review effort level is a precondition). Read the body every round, not only the comment threads, or the loop triages a fraction of the review it was handed:

   ```
   gh api repos/{owner}/{repo}/pulls/<pr>/reviews --paginate \
     --jq '.[] | select((.user.login=="copilot-pull-request-reviewer[bot]") or (.user.login|test("[Cc]opilot"))) | {id, submitted_at, body}'
   ```

   Keeping `id` and `submitted_at` beside `body` is what proves the block you are triaging belongs to this round rather than a stale one; a bare `.[].body` dumps every review on the PR, human and stale alike, with nothing left to tell them apart. The author predicate is deliberately the same one `templates/await-copilot-review.sh` uses — exact bot login **or** a broad `[Cc]opilot` match — because a triage filter stricter than the wait filter would silently drop findings from a review the wait already accepted. Keep the two in step if either changes. **REQUIRED SUB-SKILL:** `superpowers:receiving-code-review`. Verify each against the codebase. No performative agreement, no blind implementation. Copilot is confidently wrong often enough that "apply all suggestions" is the wrong default.
5. **Address, then always reply and resolve.** Work one comment at a time, and before moving to the next, close the loop on it in this order: (a) for a comment that is correct, apply the fix, test it, and commit it; for a comment that is wrong or a judgment call, first handle the pushback per the calling context (below) to decide the resolution; (b) post a threaded reply stating the resolution — what you changed (name the fix or commit) for ones you applied, or why the comment does not apply for ones you reject; (c) resolve the thread (`resolveReviewThread`). The reply is mandatory and is never gated behind a confirmation prompt (see GitHub-mutation discipline) — every comment gets one, including rejected ones. **Never resolve a thread without a reply, and never silently apply or silently ignore** — a resolved-but-unexplained thread destroys the reasoning trail.

   **REQUIRED SUB-SKILL:** `feature-dev-workflow:addressing-review-feedback` before the first edit of the round, and again before the push in Step 6. It records the head before the first edit, finds the case of each finding, and runs its script on each comment that the round added, changed, or removed. Its table of verdicts stays in your own notes, as its step 9 says: the round's PR-level comment holds the dispositions of the suppressed findings only. It adds no confirmation before a thread reply. For a finding whose fix adds, changes, or removes a comment in code, do (a) now, and do (b) and (c) after that skill applied its verdicts for the round: a verdict can change the fix, and the reply must say what the comment holds in the end. When a verdict changes the fix, commit that change too. Each other thread closes in the order above.

   **A suppressed finding has no thread, so its disposition goes in one PR-level comment for the round.** Reply-and-resolve needs a comment id and a suppressed finding has neither, but "nowhere to reply" is not "nothing to record". Post a single comment on the PR (`gh pr comment <pr> --body-file <file>`) naming each suppressed finding and what you did with it — applied (naming the fix or commit), or rejected (with the reason). One comment for the round, not one per finding. The obligation above is unchanged: no silent apply, no silent drop.

   **OPTIONAL SUB-SKILL:** `simple-english:simple-english` for the prose of each thread reply and the round's PR-level comment. If it is available, load it before you draft and write the sentences under it. Where its formatting rules (headings, bold, lists, or its register for chat replies) differ from the host skill or its template, the host skill and its template win. It sets sentence style only: each reply still states the resolution and nothing else, and it adds no confirmation or delay before the reply is posted. It also covers the body of each fix commit, whose subject line keeps the project's commit convention. If the skill is not available, do not stop or wait for it. If you have not already done so in this session, tell the user once that it can be installed from [Simple English](https://github.com/AminBlg/SimpleEnglish) with the host’s plugin installer. Then write short, plain, active sentences without it.
6. **Re-request and loop.** The fixes were committed per comment in Step 5 (commit convention from the project's instructions). Capture a fresh watermark *first*, then push them. Now **wait before re-requesting** — launch the background wait (Step 3) against that watermark:

   - **A repo that runs Copilot review on every push will produce the new review from the push alone.** Waiting first lets that auto-review land and counts it (it is newer than the pre-push watermark). Re-requesting on top of it would double the review — so do not re-request until the wait has had a chance to catch a push-triggered review.
   - **What a wait timeout means depends on whether the repo auto-reviews on push — and only one case authorizes a re-trigger.** On a repo that auto-reviews on push, the push already queued the review, so a timeout means it is *latent, not absent* (auto-review can lag the push by hours). Re-triggering then stacks a second review of the same commit — do **not** re-trigger; stop and report that the push-triggered review is still pending and will land on its own schedule, and the user can resume the loop when it appears. Re-trigger explicitly with **remove-then-re-add** (`gh pr edit <pr> --remove-reviewer "@copilot"` then `--add-reviewer "@copilot"` — a plain re-add often no-ops once Copilot has already reviewed) **only** when the repo does *not* auto-review on push, so the push genuinely will not produce a review by itself; then launch the wait once more.

   When a new review lands (from either path), return to Step 4.

   **If the second wait also times out, STOP — do not spin.** Re-requesting is inherently unreliable (GitHub exposes no dependable programmatic re-review; Copilot does not reliably auto-review on push either). Report that automated re-review could not be triggered and point the user at the robust path: enable a **repo ruleset that runs Copilot code review on every push**, which makes the loop reliable, or click the re-request (🔄) icon in the PR's Reviewers menu. Do not loop further against a reviewer that isn't responding.

## Termination

Stop and declare clean when **all** hold:

- a fresh Copilot review (newer than the latest watermark) returns **no new actionable findings — posted or suppressed**, AND
- every review thread is **resolved or replied** (a verified-and-declined comment with a stated reason counts as resolved — do not thrash re-litigating it), AND
- any artifact the loop's fixes drifted has been reconciled (§Reconcile what the loop's fixes changed) — or, in autonomous fan-out, logged as a bubble-up for the checkpoint to reconcile.

**Copilot's own headline counts only what it posted.** A review body that opens "generated no new comments" can still carry a `Suppressed comments (N)` block underneath, and a review can suppress every finding it made — so an empty comment list and an empty thread list are together no evidence the round was empty. Read past the summary line before treating a review as clean.

A loop that ends with a PR body — or tracking issue — contradicting its own diff is not clean, even with every thread resolved.

**The findings decide when to stop, not a count of rounds.** When a round held at least one new finding that you verified as correct, fix it and go another round, however many rounds came before. A loop that finds a real defect in each round still converges, also when the defect is in code that an earlier round changed, and a stop there leaves the newest fixes unreviewed. When the user set a limit on rounds, stop at that limit and report what remains.

**Stop when the loop only repeats itself.** Two kinds of finding show it, and neither is a reason for another round:

- **A repeat**: it asks again for what you already declined, in any wording, and no change since then makes it valid. Reply with a link to the earlier answer and resolve the thread. A review of the head that holds nothing else is clean.
- **A contradiction**: it asks to undo a change that an earlier finding asked for. Do not apply it and do not choose a side by editing again: handle it as pushback (§Pushback handling depends on the calling context). When a round holds nothing but contradictions and repeats, stop and report the two positions.

Only count a review as "clean" if it arrived *after* your last push; a review from before the push is stale and must not end the loop.

**Stop early if a re-request can't be triggered.** Separate from the convergence test: if a round's re-request (Step 6) produces no new review before the wait times out, stop and report rather than retrying blindly. Re-review is not reliably automatable; the durable fix is the on-push Copilot ruleset. Also expect that when a re-review *does* fire, Copilot may repeat comments you already addressed or dismissed — re-verify against the current diff rather than assuming a repeated comment is a new problem.

## Pushback handling depends on the calling context

The skill is told its context when invoked. This controls Step 5 pushback only.

- **Standalone, or the PR-to-main gate (interactive):** pause and surface the pushback to the user with technical reasoning, then act on their direction.
- **Autonomous multi-PR fan-out (sub-PR gate):** do **not** pause interactively — that breaks "autonomous fan-out has no per-sub-PR round-trips". Log the pushback as a bubble-up concern in the state file's `## Bubble-up log`, apply the rest, and let `feature-dev-workflow:reviewing-feature-progress` surface it at the wave checkpoint.

## Reconcile what the loop's fixes changed

Addressing review changes code, and a substantive fix can leave the PR body — or the tracking issue — describing something the diff no longer does. The loop does not own those artifacts and must not edit them silently, but it must not declare clean while they lie either. When a fix materially changed what the PR or its issue describes (the test: would a reader of the body be misled by what the diff now does?), reconcile before handing back, routed by the same context split as pushback above:

- **Interactive (standalone or the PR-to-main gate):** reconcile now. PR body → **REQUIRED SUB-SKILL:** `feature-dev-workflow:opening-a-pull-request` (reconcile the open PR body — body only, no comment). Tracking issue → **REQUIRED SUB-SKILL:** `feature-dev-workflow:writing-github-issues` Step 2D (decision comment + body, linking the commit). Each carries its own confirmation; you are not editing either artifact silently.
- **Autonomous multi-PR fan-out (sub-PR gate):** do **not** reconcile inline — that reintroduces the per-sub-PR round-trip the autonomous mode exists to avoid. Log the drift as a bubble-up concern in the state file's `## Bubble-up log`, and let `feature-dev-workflow:reviewing-feature-progress` reconcile it at the wave checkpoint (it already routes drift through the owning skills).

## GitHub-mutation discipline

Not every GitHub mutation in the loop is the same kind of action, and conflating them is what makes the reasoning trail disappear. Separate them:

- **Replying in a thread and resolving it are how the loop records a decision you are already making — mandatory, and never confirmation-gated.** The reply's body is dictated by the comment it answers (what you changed, or why the comment does not apply), so there is nothing separate to confirm. Do **not** pause to ask permission before leaving a reply, and do **not** skip or batch-defer it to avoid pestering. A thread addressed without a reply, or resolved silently, destroys the human-readable trace — which is the entire audit value of the loop. This holds in every context, interactive or autonomous.
- **Requesting (or re-requesting) the reviewer and pushing commits are outward, harder-to-reverse mutations.** These follow the project rule: in interactive contexts, a fresh confirmation against the specific thing about to land unless the user already granted that kind of action; in autonomous fan-out, the autonomous-mode discipline already established for sub-PRs (the user opted into the mechanical bundle up front).

## What this skill does not do

- **Does not merge the PR.** It drives the PR to review-clean and hands back.
- **Does not invent comments or run its own static analysis.** Copilot and humans are the reviewers; this skill is the loop and the judgment layer over their output.
- **Does not block on human reviewers.** It sweeps in human comments already present, but only re-requests Copilot.

## Red flags

| Thought | Reality |
| --- | --- |
| "I'll `gh api .../requested_reviewers` to add Copilot" | That endpoint rejects Copilot (422). Only `gh pr edit --add-reviewer "@copilot"` works. |
| "I'll `sleep` in a loop until the review lands" | Run the wait script once. Use the foreground fallback in Step 3 if the host cannot wake you on exit. |
| "I'm a subagent and may not be woken, so I'll background a second loop that tells me when the wait script ends" | The second loop has the same wake problem, and a `pgrep -f` loop on the script's name matches itself and never ends. On each wake, read the task's exit code and output file. With no wake at all, run the script in the foreground with a timeout below the tool's limit. |
| "The host forwards the comments, but I'll also run the wait script and list the threads to be safe" | The host's message is the round's trigger. Your own wait and fetch triage the same comments twice. Take stock once on entry. After that, request the review, end your turn, and read each review once: its body and its list of comments. |
| "I answered through the host's tool, and the skill says to reply with `gh api`, so I do both" | The host's reply channel replaces the threaded reply. Two replies duplicate on the PR. |
| "The round is done, so I can report back" | Not while a background shell you started still runs. Stop it first, or the finished agent stays alive. |
| "The command exited 0, so Copilot is reviewing" | `gh pr edit` can exit 0 without attaching. Confirm via `reviewRequests` before waiting. |
| "Copilot suggested it, so apply it" | Copilot is confidently wrong often. Triage via `receiving-code-review`; verify before applying. |
| "The finding says the doc comment is incomplete, so I extend it" | A finding is input to judge. `feature-dev-workflow:addressing-review-feedback` finds its case first: a fact that a caller needs is added, and a description of how the body works is declined. Its script runs before the push. |
| "This is the third round, or the sixth, so I stop and report the last findings" | The count is not evidence. A new finding that you verified as correct gets its fix and another round. Only a limit that the user set ends the loop by number. |
| "Copilot asks for the helper that it told me to inline, so I extract it again" | A contradiction is pushback, and a repeat gets a link to the earlier answer. A round that holds nothing else ends the loop. |
| "A Copilot review exists, so we're clean" | Only a review *after your last push* counts. An earlier-round review is stale. |
| "The review says it generated no new comments, so the round was empty" | That headline counts only what Copilot *posted*. The body's `Suppressed comments (N)` block carries findings with no thread attached, and a review can suppress every finding it made. Read the body. |
| "The suppressed findings have no thread, so there's nothing to record" | Nowhere to reply is not nothing to record. One PR-level comment per round, naming each suppressed finding and its disposition. |
| "I'll pass an effort flag to get a balanced review" | Nothing selects effort level programmatically — no flag, no endpoint, no ruleset parameter. It is a human UI choice: the Reviewers selector for one review, repository settings for auto-review on push. |
| "There's already a review on the PR, but I'll request a fresh one to be safe" | An un-triaged review on the current head IS this round's review — triage it first. A new request duplicates it and re-surfaces the same comments. Request only when there is nothing current to act on. |
| "I re-added Copilot, so a fresh review is coming" | Re-request is unreliable and a plain re-add often no-ops after Copilot already reviewed. Use remove-then-re-add, and confirm a new review by watermark — if none arrives before the wait times out, stop and recommend the on-push ruleset. |
| "I pushed the fixes, now re-request immediately" | If the repo auto-reviews on push, the push already triggers a review; an immediate re-request doubles it. Capture the watermark before pushing, wait for the push-triggered review first, and re-request explicitly only on a repo that does *not* auto-review on push. |
| "The wait timed out, so re-trigger the review" | On an auto-review-on-push repo a timeout means the review is *latent* (it can lag hours), not absent — re-triggering stacks a second review. Stop and report it is pending; only re-trigger when the repo does not auto-review on push. |
| "Copilot raised this again, so it's a new problem" | A re-review may repeat comments you already addressed or dismissed. Re-verify against the current diff before acting. |
| "I'll auto-dismiss the comment I disagree with" | Wrong/judgment-call comments get pushback (interactive) or a bubble-up concern (fan-out) — never a silent drop. |
| "Replying is a mutation, so I'll confirm first / batch it" | The reply records a decision you're already authorized to make; it's mandatory and ungated. Confirmation is for pushing and (re-)requesting review, not for the audit trail. |
| "I fixed and resolved it; the diff shows what changed" | A resolved thread with no reply destroys the trace — the diff shows what, not why. Reply, then resolve. |
| "Every thread is resolved, so the loop is clean" | If a fix changed what the PR body or its tracking issue describes, "clean" with a body that lies about the diff isn't clean. Reconcile the PR body (no comment) and the issue (Step 2D) — or log a bubble-up in fan-out — before handing back (§Reconcile what the loop's fixes changed). |
