---
name: clear-desk
description: Put everything that waits on the director, across every factory app, in front of them in one sitting, quickest first, each with a recommendation they can take in a word. Use for "clear my desk", "what's waiting on me", "what do you need from me", in any project.
---

# Clear desk

The director's time is the factory's bottleneck, and what waits on them is spread across threads, issues and roadmaps. This skill gathers all of it into one sitting. It gathers and acts on their answers. It never decides for them.

## 1. Gather

Read GitHub, not thread history. The factory is every repo with the topic `wren-factory` (`gh api -X GET search/repositories -f q='user:{director} topic:wren-factory'`). Each repo's `CLAUDE.md` names its labels. Across all of them, list:

- **Questions.** Open issues and PRs with the repo's question label. Take the latest question comment, with its proposed defaults.
- **PRs the kit held.** Open, green, not a draft, and not one that merges itself: labelled `tests changed`, `settings changed` or `size: big`, or with a review that asks.
- **Releases.** A repo whose `next` is ahead of `main` with nothing of it still in review. Check the once-a-day rule where the director has one.
- **Features to test.** `roadmap` parents at `stage: review`, oldest first. Leave out the kit's own repo: those close on proof.
- **Ideas waiting on them.** Roadmap items with `phase: "shaping"` whose thread last asked them something, where this session can read the roadmap.

If a repo can't be read, say which. Never report a clear desk from a partial read.

## 2. Order

Quickest first, so the list shrinks fast: one-word answers (a question whose default is plainly right, a Done on a feature they've been using), then merges, then releases, then anything that needs them to go and look (a big preview, a feature to test). Within a kind, oldest first.

## 3. One sitting

Open with the count and a guess at the time: "9 things, about 10 minutes." Then take them in order, up to three at a time through the question tool, each with:

- what it is, in one plain line, with its link;
- your recommendation first, and why in a line;
- "skip" as an option on every one.

Never ask them to read code. For a held PR say what it does for them and why it stopped. For a feature to test, offer Done (they've lived with it), Test (open its test thread from the roadmap) or skip.

## 4. Act

Carry out each answer at once, with the authority the orchestrator has and no more (orchestrate-factory, "Authority"): post their answers on the issue and restart the build, merge a held PR on their yes, dispatch a Release on their yes, close a parent on their Done. What this session can't do from where it is (open a thread in another project, press a roadmap button), say in one line, with the link that does it.

End with one line: what was cleared, what was skipped, and what is left that only time can clear, such as builds running.

## Rules

- A skip is an answer. Don't ask twice in one sitting.
- Nothing here merges with CI red, pushes to `main` or `next`, or answers a build's question with a guess.
- If nothing waits on them, say so in one line and stop.
