---
name: clear-desk
description: Tell the director where things stand and clear what waits on them, at the scale they asked about: one feature, one app, or everything. Use for "update", "status", "catch me up", "where was I", "how's X going", "what's happening with the planner", "clear my desk", "what's waiting on me", "what do you need from me", in any project.
---

# Clear desk

The director leaves and comes back. Sometimes they want to know where things stand without opening GitHub. Sometimes they want everything that waits on them put in front of them and dealt with. Both start from the same read, so this is one skill with two ways of answering. It answers from the truth: GitHub and the roadmaps, never a thread's memory of them.

## 1. Which way

Go by their words. Don't ask.

| They said | Do |
| --- | --- |
| "update", "status", "catch me up", "where was I", "how's X going", "what's happening with…" | **Catch up** (steps 2 and 3): say where things stand, change nothing, then offer the sitting in one line if anything waits on them. |
| "clear my desk", "what's waiting on me", "what do you need from me" | **The sitting** (steps 4 to 7), at once, with no status first. |
| "yes" to the offer after a catch-up | **The sitting**, from the read you already have if it is minutes old. |

## 2. What scale

Where it was asked sets the scale, for a catch-up and for the sitting alike. Don't ask.

| Asked in | Scale |
| --- | --- |
| A feature's own thread (`Idea:`, `Build:` or `Review:` and its name) | **Feature**: that feature only. Say where it stands and what to do next in this thread. |
| An app's own project, outside a feature thread | **App**: that app's repo and roadmap only. |
| The orchestrator's project, or the director's assistant | **Everything**: every repo in the factory. |

Never read wider than the place allows. In an app's project nothing from another app appears, even when something there waits on them, and in a feature's thread nothing from another feature does. The director can only widen it in words ("across everything"), and can always narrow it by naming a feature or an app.

## 3. Catch up

**Feature.** Find the `roadmap` parent by title or number, and its roadmap item. Then at most six lines:

- where it is (shaping, building, ready to test, shipped), and since when;
- each build issue under it in one line: its stage, its PR, its checks;
- what waits on the director, with the link that clears it;
- what happens next, and when (the next sweep, the next release).

**App.** One line per feature that is in flight, grouped and in this order, each with the director's next move if they have one:

1. **Waiting on you:** questions, held PRs, a release that is due, features ready to test.
2. **Building:** what the crew is on, and anything stuck.
3. **Shaping:** ideas with an open thread, and how long each has been open.
4. **Up next:** the top three unstarted items in Next.

Then one line on the last release: when, and what it shipped. Leave out what is shipped and closed, and everything in Later.

**Everything.** Open with the score: "{n} building, {n} waiting on you, {n} stuck." Then one short block per app, as in App but only its "Waiting on you" lines and one line for the rest ("3 building, 2 shaping"). Then the factory's own repo the same way. End with the single most useful thing they could do now, as one line with its link.

A catch-up reads and never acts: no sweep, no state file writes, no pings to other threads. If anything waits on them, end with one line: "{n} things wait on you, about {m} minutes. Clear them now?" Asked twice with nothing changed, say "No change since {time}" and the one line that matters.

In the director's assistant, or any session that can't read the repos, say what you can't see and name the project to ask in. Never fill the gap from memory.

## 4. Gather

Read GitHub, not thread history. At the scale of everything, the factory is every repo with the topic `wren-factory` (`gh api -X GET search/repositories -f q='user:{director} topic:wren-factory'`). At the scale of an app it is that app's repo and no other, and at the scale of a feature it is that feature's parent and the issues under it. Each repo's `CLAUDE.md` names its labels. Within the scale, list:

- **Questions.** Open issues and PRs with the repo's question label. Take the latest question comment, with its proposed defaults.
- **PRs the kit held.** Open, green, not a draft, and not one that merges itself: labelled `tests changed`, `settings changed` or `size: big`, or with a review that asks.
- **Releases.** A repo whose `next` is ahead of `main` with nothing of it still in review. Check the once-a-day rule where the director has one.
- **Features to test.** `roadmap` parents at `stage: review`, oldest first. Leave out the kit's own repo: those close on proof.
- **Ideas waiting on them.** Roadmap items with `phase: "shaping"` whose thread last asked them something, where this session can read the roadmap.

If a repo can't be read, say which. Never report a clear desk from a partial read.

## 5. Order

Quickest first, so the list shrinks fast: one-word answers (a question whose default is plainly right, a Done on a feature they've been using), then merges, then releases, then anything that needs them to go and look (a big preview, a feature to test). Within a kind, oldest first.

## 6. One sitting

Open with the count and a guess at the time: "9 things, about 10 minutes." Then take them in order, up to three at a time through the question tool, each with:

- what it is, in one plain line, with its link;
- your recommendation first, and why in a line;
- "skip" as an option on every one.

Never ask them to read code. For a held PR say what it does for them and why it stopped. For a feature to test, offer Done (they've lived with it), Test (open its test thread from the roadmap) or skip.

## 7. Act

Carry out each answer at once, with the authority the orchestrator has and no more (orchestrate-factory, "Authority"): post their answers on the issue and restart the build, merge a held PR on their yes, dispatch a Release on their yes, close a parent on their Done. What this session can't do from where it is (open a thread in another project, press a roadmap button), say in one line, with the link that does it.

End with one line: what was cleared, what was skipped, and what is left that only time can clear, such as builds running.

## Rules

- A catch-up changes nothing. Only the sitting acts, and only on their answers. It never decides for them.
- A skip is an answer. Don't ask twice in one sitting.
- Nothing here merges with CI red, pushes to `main` or `next`, or answers a build's question with a guess.
- If nothing waits on them, say so in one line and stop.
- Stay inside the scale of where it was asked: a thread, an app, or everything.
- Plain words and links. Stage labels and PR numbers only inside links.
