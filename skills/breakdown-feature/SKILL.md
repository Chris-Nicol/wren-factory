---
name: breakdown-feature
description: Break an idea, grill, Doc, mock or roadmap issue into the right issues for a Wren factory repo: a parent, sized build issues with dependencies, their specs, and the ready ping.
---

# Breakdown feature

The director has something too big for one build: a loose idea, the output of a grill, a Doc or mock, or a `roadmap` parent issue. This skill splits it into build issues the Wren factory can run one at a time, each with its own spec, size and dependencies, and starts the ones that can start now. It builds on `to-tickets` (tracer-bullet slices with blocking edges) but follows the factory's rules, not the tracker setup `to-tickets` expects.

If the work is really one feature, say so in one line and use **define-feature** instead.

## Which repos

The skill knows no repo by name. A Wren factory repo is one with the GitHub topic `wren-factory`. Find them with `gh api -X GET search/repositories -f q='user:{director} topic:wren-factory'` (`{director}` is the director's GitHub login), match the idea to one by its README, and ask only if two fit. If none has the topic, ask the director which repo, and tell them to add the topic.

Everything repo-specific comes from that repo's `CLAUDE.md`, which every factory repo must state:

- the stage labels (`stage: idea` to `stage: shipped`, plus `needs-chris`) and that `stage: ready` starts its build workflow;
- the size labels (`small`, none for medium, `big`) and the small rules, including protected paths;
- where specs live (`docs/specs/{issue}-{slug}.md` from `docs/specs/_template.md`) and how a release ships `next` to `main`;
- any "in the same PR" rules, such as a doc that changes with an API.

If a `CLAUDE.md` is missing one of these, say which and stop for that repo. Work in a repo without the topic isn't built by the factory: list it as a manual step on the parent, not as a build issue.

## 1. Read

- The source in full: the conversation, the Doc or artifact, or the issue with its comments. Note every decision already made and every open question.
- For each repo it touches: `CLAUDE.md` (stages, size rules, protected paths), `README.md` (ground rules, data model), `docs/specs/_template.md`, and the code the idea touches. Read the children of one or two closed `roadmap` parents and their specs, if the repo has any, and match their shape.
- Restate the whole idea in two sentences: the problem, then the outcome.

## 2. Close the gaps that block slicing

Run **grill-me** only on what stops you slicing or writing acceptance criteria: scope edges, what's out, data and permissions, which screens change. Find facts yourself. A question that only affects one slice can stay open on that slice; mark it, and that slice goes through define-feature later instead of starting now.

## 3. Slice

Use `to-tickets`' vertical-slice rules: each slice is a narrow, complete path that is demoable on a deploy preview on its own, and fits one build-loop run (one fresh context, under 45 minutes). Prefactors go first. Then apply the factory's rules:

- **One slice, one issue, one spec, one PR.** The build loop reads `docs/specs/{issue}-*.md` and closes the issue with its PR.
- **Migrations ship first.** Where the repo's `CLAUDE.md` says previews use the live database, a preview must never depend on an unapplied migration. Keep a slice that adds a migration as thin as it can be (schema, policies, the functions that serve it), and make every slice that reads it depend on it **released**, not just merged.
- **Two kinds of edge.** `in next` (the blocker's PR is merged into `next`) or `released` (the blocker has `stage: shipped`). Use `released` only for a migration or a deployed function the next slice needs live. List only direct blockers.
- **Size each slice** from the repo's `CLAUDE.md`: `small` only if it meets every small rule there, tests included; `big` for a new page, a new area or the main flow; medium (no label) otherwise. A slice that touches a protected path is at least medium. Don't split a slice to make it small. The size is a forecast: the gate measures each PR, and its `size:` label decides whether it merges itself, waits for a plain merge or waits for a preview sign-off.
- **Same-PR rules:** a slice carries every change its repo's `CLAUDE.md` says must travel with it. A deploy outside the factory (a server, a droplet, an app store) is a manual step on the parent.
- **Across repos:** one parent per repo. Write a cross-repo blocker as text, with the full link.

## 4. Agree the breakdown

Show the director one table with your recommendation, and ask once:

| # | Title | Size and why | Depends on | Delivers | Open |
|---|---|---|---|---|---|

Under it, give each slice three to six acceptance criteria as "Given … when … then …". Ask whether the granularity, edges and sizes are right, and iterate. For more than four slices, or any screen change, put the table and criteria in a Docs artifact and let them comment there.

The director saying "go" or "ready" agrees every slice without an open question: its spec, its size, and that it starts by itself once its blockers are met. Don't publish anything before that.

## 5. Publish

Use `gh api` throughout. In dependency order, blockers first:

1. **Parent.** Reuse the source issue if it is one. Otherwise create it: plain title, the problem and outcome, links to the Doc and mock, labels `roadmap` and `stage: defining`. The parent never gets `stage: ready` or a size label.
2. **Build issues.** One per slice, labels `stage: defining` plus its size label. Body, in the existing shape:

   ```
   Part {A} of #{parent}, {feature}. {What this slice delivers, two lines.} Size: {size} ({why}).

   Spec: `docs/specs/{issue}-{slug}.md` (agreed in the [breakdown]({Doc or thread link})) · [Mock]({link})

   Depends on: {nothing | #{n} in `next` | #{n} released}.
   ```

   Then link it natively, best-effort, using the issue's numeric `id`, not its number: `POST /repos/{repo}/issues/{parent}/sub_issues` with `sub_issue_id`, and for each blocker `POST /repos/{repo}/issues/{n}/dependencies/blocked_by` with `issue_id`. The `Depends on:` line stays the source of truth.
3. **Parent checklist.** Add or update a "Build issues:" list on the parent: `- [ ] #{n} {title} ({size}, after #{m} is in `next` | released)`, then "This issue closes when the last child ships." and any manual steps.
4. **Specs.** For each build issue, write `docs/specs/{issue}-{slug}.md` from the template with its acceptance criteria, out of scope, data and security, test plan and the Decisions table filled from the grill. Put them all on one branch `spec/{parent}-{slug}` from `next` and open one PR into `next` whose body says `Refs #{issue}` for each (never `Closes`) and links the parent. Label it `small` if it fits the repo's small rules, and it merges itself. If it doesn't, open one spec PR per build issue instead, each labelled `small`.
5. **Start the frontier.** For each build issue with nothing blocking it and no open question, once its spec PR has merged, swap `stage: defining` for `stage: ready`. Under the review cap (orchestrate-factory, "Review cap"), when three or more things already wait on the director, fire `held: {repo} #{issue}` instead and leave it at `stage: defining`; the orchestrator starts it when the queue drops. That starts the build loop. Ping the Wren orchestrator for each: find the scheduled task named "Factory orchestrator" with `list_triggers` (`all_in_account: true`) and fire it with `ready: {repo} #{issue}`.
6. **Queue the rest.** For each build issue that is blocked, fire the same task once with `queued: {repo} #{issue} after #{n} in next, #{m} released`. The orchestrator readies it when its blockers are met. If the task isn't there, say so; the hourly sweep reads the `Depends on:` lines.
7. Slices with an open question stay at `stage: defining` and aren't queued. Name them in your reply; they go through define-feature.

## 6. Tell the director

Three lines at most: the parent link, what started (`#n`, size), and what's queued behind what. The orchestrator tells them when a build needs them.

## Rules

- Never push to `main` or `next`, and never build a slice yourself.
- While testing or demonstrating this skill, show the breakdown and the bodies you would file, and create nothing on GitHub unless the director says so.
- Never put `stage: ready` on a parent: not every repo's build workflow skips `roadmap` issues. If the repo has no `roadmap` label, create it (`POST /repos/{repo}/labels`, `name=roadmap`, `color=5319e7`).
- Specs and issue bodies say how things will be, with no history. British English, no em dashes.
- Don't put file paths or code in acceptance criteria; they go stale. The spec's test plan can name the test layers.
