# Trial gh-aw to explain failed CI

Issue: #38 · Size: medium · Status: defining

## Problem

When CI goes red on a PR, someone has to open the run, find the failed step and work out what it means. The director doesn't read code, and the orchestrator spends a turn on it.

## Outcome

A PR whose Test run fails gets one comment saying what failed, why, the likely fix and how sure it is. It is a trial of [GitHub Agentic Workflows](https://github.github.com/gh-aw/) (gh-aw) on this repo only. The kit isn't rebuilt on it.

## Shape

| Step | What it does | Model? |
| --- | --- | --- |
| `evidence` | Checks the switch, the PR's author and that the commit is still current. Writes the failed steps' log lines and the PR's diff to one file. | No |
| `agent` | Claude Haiku 5.5 reads that file and asks for one comment. | Yes |
| `detection` | gh-aw's second check reads the comment for injected instructions and leaked secrets. | Yes |
| `safe_outputs` | Cleans the comment and posts it on that PR, replacing the last one. | No |

- **Source:** `.github/workflows/explain-ci.md`, with `.github/explain-ci/evidence.py`. `explain-ci.lock.yml` is generated: never edit it by hand.
- **Switch:** the repo variable `EXPLAIN_CI` must be `on`. Without it every job is skipped and nothing is billed. GitHub also ignores the workflow until it is on `main`.
- **Recompiling** needs gh-aw v1.5.6. Pin its setup action to a commit, as the compiler only pins the tag:
  `gh aw compile explain-ci --action-mode action --action-tag 29b01478ccbdb65ea27177feaa565e847ff2c698`

## Prompt injection

This repo is public and a build log can hold any text, so the design assumes the model will one day be fooled and limits what that buys.

| Risk | What stops it |
| --- | --- |
| An outsider opens a PR to get text in front of the model | Only PRs from a branch in this repo, by the owner or `claude[bot]`, are read. Forks never are. Issue and PR comments, titles and descriptions are never read. |
| Text in a log or diff gives the model orders | The model has no shell, web, GitHub access or checkout, and its container can reach no outside host but the model. It can only ask for one comment. |
| The comment is used to act | It goes to one PR number, fixed before the model starts. Mentions, issue links and outside links are neutralised. |
| The comment passes itself off as the kit's reviewer, which posts from the same account | gh-aw strips HTML comments, so the reviewer's `<!-- wren-review -->` marker can't be written. |
| The API key leaks | It stays in gh-aw's proxy, outside the model's container. |

What is left: a fooled model can post a wrong or misleading explanation. The comment is information. No factory agent treats it as an instruction or a verdict.

## Cost

Estimates, until the first real runs are measured.

- **Claude:** about 1 to 2 cents a run, at Haiku 5.5's $0.10 in and $0.50 out per million tokens. The budgets are $0.10 for the agent and $0.10 for the detection check in one run, and $1 a day. The proxy enforces them between requests, so a run can end slightly over.
- **Billing:** gh-aw refuses the Claude subscription login that the build loop uses. It needs an Anthropic API key, billed separately.
- **Actions minutes:** none here, as public repos are free. In a private app each run has seven jobs, each rounded up to a minute: roughly 10 minutes, or 6 cents.
- **Volume:** Test failed 6 times on this repo's PRs from 10 to 24 December, so a month is about 12 runs and well under $1.

## Acceptance criteria

- [ ] Given `EXPLAIN_CI` isn't `on`, when Test fails, then every job is skipped.
- [ ] Given a failed Test run on the owner's or the build loop's PR, then one comment names the failed job, the cause, a fix and how sure it is.
- [ ] Given the next failure on that PR, then the comment is replaced, not added to.
- [ ] Given a PR from a fork or from anyone else, then no model runs.
- [ ] Given a newer commit on the PR, then the old failure isn't explained.
- [ ] Given a log that tells the model to do something else, then it isn't done, and the comment has no working mention or outside link.
- [ ] Given a recompile that gives the model a shell, web access, a write permission or another output, then `tests/explain_ci.py` fails.

## Turning it on

1. The director makes an API key in a Claude Console workspace of its own, with a $5 monthly spend limit, and saves it on this repo as the secret `ANTHROPIC_API_KEY`.
2. The PR merges.
3. The director sets the repo variable `EXPLAIN_CI` to `on`.
4. The first two runs are checked for what they cost and whether they were right.

Judge it after ten explanations or a month, whichever is first. Keep it if at least eight in ten name the true cause. Otherwise delete the four `explain-ci` files and the secret.

## Out of scope

- The apps. A private app costs minutes, and its reviewer already reads the PR.
- Fixing the failure, rerunning CI, or any label.

## Test plan

- `tests/explain_ci.py`: who is refused, what is cut, the whole script with GitHub stubbed, and the compiled workflow's limits.
- On the first live run: the comment, the cost gh-aw reports against the Console, and one PR whose log holds planted instructions.

## Decisions

| Question | Answer |
| --- | --- |
| How does the trial pay for Claude? | An API key with a $5 monthly cap (director, 24 December) |
