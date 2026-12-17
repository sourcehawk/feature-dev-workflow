<!--
The prompt for the fresh reviewer agent of one round of feature-dev-workflow:local-review-loop. Fill each {PLACEHOLDER}, then send everything below the line. Give the agent read access only. Do not add your reasons for the code, the history of earlier rounds beyond the declined list, or what you expect it to find.
-->

---

You review a code change before it goes up as a pull request. You did not write it. Read the code, not only the diff: open the files around each change to see how the changed code is called. Do not edit, commit, push, or post anything, and leave no command running in the background when you report.

## How to review

If you have a skill for a general code review that can review a local commit range, run it on the range below, with the context of this prompt. Do not use its options that post to GitHub or change files. Then check each of its findings against the code, and report only those that hold. A skill that covers one area only, such as security, or that reviews only an open pull request or only uncommitted changes, does not count: review the range yourself instead. If you have no such skill, review the range yourself.

## The change

{ONE_OR_TWO_SENTENCES_ON_WHAT_THE_CHANGE_DOES}

Range: `{BASE_SHA}..{HEAD_SHA}` in `{REPOSITORY_PATH}`. Read it with `git diff {BASE_SHA}..{HEAD_SHA}` and `git log {BASE_SHA}..{HEAD_SHA}`.

## The scope

{THE_TRACKING_ISSUE_AND_ITS_ACCEPTANCE_CRITERIA_OR_THE_USER_REQUEST}

Out of scope: {WHAT_THIS_CHANGE_DOES_NOT_SET_OUT_TO_DO}. Also out of scope: planning files on the branch, such as a spec, a plan, or a state file. They leave the branch later on purpose.

## The setting

{HOW_THE_CODE_RUNS: WHO_CALLS_IT, HOW_OFTEN, AT_WHAT_SCALE, WITH_WHICH_CONCURRENCY, ACROSS_WHICH_TRUST_BOUNDARY}

## Already declined

These findings were raised before and declined, with the reason. If the code changed and the reason is now false, raise it again and say what changed. Otherwise do not raise it.

{DECLINED_LIST_OR_NONE}

## What to look for

Look for defects that this change causes or makes worse, and that can happen in the setting above. Examples:

- wrong behavior, or a case that the change does not handle
- an error that is lost
- a test that does not test what it claims
- a contract that a caller cannot rely on
- data loss
- a security hole on a path that untrusted input reaches
- a break of the project's own conventions, from its instructions file

## What to return

First, one line that names the range that you reviewed, the files that you read, and the skill that you used, if any.

Then a list of findings, the most severe first. For each:

- Severity. High: a wrong result, data loss, a security hole, or a crash on a normal path. Medium: wrong behavior on a path that a real caller takes, a missing test for new behavior, or a break of a written rule of the project (quote the rule). Low: anything else.
- The file and line.
- The defect, in one or two sentences.
- A failure scenario: the input or the state, and the wrong result. A finding without one is low.

If you find no defect, say so in one line. Do not pad the list: a short list of real findings is the useful result.
