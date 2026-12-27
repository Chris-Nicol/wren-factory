---
name: define-feature
description: Define a new feature for one of the director's factory apps and hand the spec to the build loop. Use for 'I have a new idea for…', 'let's build a feature for…', or any new app feature idea.
---

# Define feature

The director describes an idea, usually by voice and loosely. This skill turns it into an agreed spec in the app's repo and starts the build loop. They never write the GitHub issue; you create it at the end.

## Which repo

The Wren factory is every repo with the GitHub topic `wren-factory`. Find them with `gh api -X GET search/repositories -f q='user:{director} topic:wren-factory'` (`{director}` is the director's GitHub login) and match the idea to one by its README. Ask only if two fit or none does.

The repo's `CLAUDE.md` holds everything specific to it: stage labels, size rules and the spec path. Its "Design system" section names the design system to mock from. If it has none, ask the director which, if any.

## 1. Understand

- Attach and read the repo first: its `CLAUDE.md` (the workflow, labels and size rules) and `README.md` (what exists today, the ground rules). Look at the code the idea touches. Read the live data if a connector allows, to see what's really there.
- Restate the idea in two sentences: the problem and the outcome. Problem first, never the solution. If the problem isn't clear, that's the first question.

## 2. Pick a lane and a track

Say the lane and the track in one line each, with the reason. The director can override either.

**Lane.** Every idea gets a lane label on its issue: `lane: fix` or `lane: feature`. Create the label in the repo if it's missing.

- **Fix**: the size forecast is `small` and the change adds no table and no screen. It takes the fix lane below and readies itself.
- **Feature**: anything else. It takes the rest of this skill, as now.

If the director relabels the issue, follow the new lane from that point. A fix relabelled `lane: feature` before it ships stops and goes through the grill. A feature relabelled `lane: fix` skips what is left of the grill and the Doc.

**Track** (feature lane only):

- **Quick**: no screen changes, and at most two open decisions. Settle it in the chat.
- **Full**: a screen changes, new data, or more than two open decisions. Build a Doc, and a mock if a screen changes.

## Fix lane

A fix needs no Doc, mock or sign-off from the director. Settle the problem and the outcome in the chat, and ask a question only if the fix can't be specified without one. Then do Ready (step 5) straight away, without waiting for "ready": create the issue with the `small` and `lane: fix` labels, write a short spec (problem, outcome, acceptance criteria, test plan, out of scope), and add `stage: ready` once the spec has merged. The build only starts for a label the director's own account added, which is what this session's GitHub connection uses; if no build starts within a few minutes, say so and ask the director to add the label. Tell the director in one line that it's started and how to stop it: relabel it `lane: feature`, or remove `stage: ready`. The gate still measures the PR, so a fix that turns out bigger is handled by its measured size like any other PR.

## 3. Grill

Run the **grill-me** skill. Cover, as they apply: who it's for and when it bites, the edge cases (empty, missing data, other statuses), what's out of scope, data and permissions, and how it's tested. Ask one pre-mortem question: a month after it ships, what's the most likely reason it failed or went unused? Find facts yourself.

## 4. Full track: the Doc and the mock

- Create a **Docs** artifact named after the feature, laid out like the repo's spec template (`docs/specs/_template.md`): problem, outcome, mock or intent, acceptance criteria, out of scope, data and security, test plan, decisions, open questions. Put open questions as comments where they apply.
- **Studio first, for a new screen or a changed layout.** Run the **design-studio** skill to agree a direction in wireframes. A tweak that keeps the layout skips it. The director can ask for it, or skip it, either way.
- If a screen changes, run the **design-feature** skill, from the studio's agreed wireframe if there is one, and link the mock at the top of the Doc. It runs **design-challenge** before asking for sign-off.
- **Mock cap.** Count each round of the director's changes to the mock (studio rounds have their own cap). If a third round ends without sign-off, say so plainly and suggest rethinking the scope (a smaller first slice, or a split), with your recommendation. It's a flag, not a stop: carry on if the director says so.
- The director comments on the Doc and mentions Claude. Answer in the thread, update the Doc, and record every decision in its Decisions table. Keep the Doc to about a page; don't specify how to build it.
- An @Claude comment may reach a session without GitHub access. Then answer in the Doc, and do the hand-off when the director says "ready" in a chat.

## 5. Ready

When the director says "ready" (in the chat or as a Doc comment), and not before. A fix doesn't wait (see Fix lane).

1. Choose the size from the repo's `CLAUDE.md` rules: `small`, none for medium, or `big`. Say which and why in one line. The size is a forecast: the gate measures every PR and its `size:` label decides how the PR is handled.
2. Create the GitHub issue: a plain title, a two-line summary, links to the Doc and mock, the size label and the lane label. If it is part of a `roadmap` issue, start a body line with `Part of #{parent}` (the full `owner/repo#n` across repos) and link it natively: `POST /repos/{repo}/issues/{parent}/sub_issues` with the new issue's numeric `id` as `sub_issue_id`. That link is what brings the parent to the director's review when its last child ships.
3. Write the spec to `docs/specs/{issue}-{slug}.md` from the template, on a branch `spec/{issue}-{slug}` from `next`. If there's a mock, add its mock file `docs/specs/{issue}-{slug}.mock.html` (design-feature, "Save the mock file") in the same commit, list any "New data" in the spec, and add the mock's must-match points (design-feature, "Iterate") to its acceptance criteria, each marked "(mock)". Five to eight, agreed with the director. In the test plan, name the highest place the feature can be tested from (an existing page, function or query test before a new one), so the build loop writes its tests there. Before opening the PR, check the spec in a fresh context (below). Open a PR into `next` labelled `small` (a spec-only PR is always small). It merges itself.
4. Once it has merged, check the review cap: count what is waiting on the director across the factory (orchestrate-factory, "Review cap"). At three or more, a feature stays at `stage: defining`: comment `Held: the review cap is full. Wren starts this when the queue drops.` on the issue, and tell the director it starts when the queue drops, or now if they say "start anyway". A fix doesn't wait. Otherwise add `stage: ready` to the issue. That starts the build loop. Don't try to fire the orchestrator's scheduled task: it belongs to the Wren project, and an app's project can't start it. The labels and the comment are the hand-off; the orchestrator's sweep reads them.
5. Full track: add a line at the top of the Doc: "Frozen. The spec is in the repo: {link}. Changes go on issue #{n}."
6. Tell the director in two lines: the issue link, and "Wren picks it up at its next hourly sweep (08:00 to 22:00 London; after 22:00 it waits for the 08:00 call), and tells you when the build needs you." Nothing about scheduled tasks or pings.

## Fresh-context check

The session that wrote the spec shares its blind spots. Before the spec PR, give the draft and repo access to a fresh sub-agent (or, with none, reread it cold as an outsider) with this brief: "Report, quoting the spec line for each: (a) places where the spec contradicts itself or its out of scope; (b) things the current code can't support as written, citing the file; (c) acceptance criteria no test in the test plan covers; (d) anything that contradicts the agreed Decisions table; (e) acceptance criteria the pre-ask reviewer couldn't see on the screen or in a request the app sends, with how to reword each. Under 300 words." Fix findings with one clear fix. A finding that needs a decision goes to the director before the PR, as one question.

## Rules

- Never push to `main` or `next`, and never build the feature yourself. The build loop does that.
- One feature per spec. If the idea is really two, say so and split it.
- The spec describes how things will be, with no history.
