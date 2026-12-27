---
name: tidy-roadmap
description: Review an app's roadmap once a week and propose merges, drops and the next three items to start, each with its reason, for the director to accept or refuse. Use for the app's weekly roadmap tidy task, "tidy the roadmap", "what should I start next", and "set up the roadmap tidy for…".
---

# Tidy roadmap

A roadmap that only grows stops being a plan. Once a week this skill reads an app's whole roadmap and proposes a tidier one. It proposes. Only the director's answer changes an item.

It runs in the app's own Claude project, like read-signals. The roadmap's data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Write only through the roadmap's database.

## 1. Read

- Every item: open, Suggested, shipped and dismissed, with its context and evidence.
- The app's `README.md` and, where it has them, `docs/principles.md` and its latest signal and critic runs (`runs/`, `critic/`).
- What shipped in the last four weeks, and what is shaping, building and waiting to be tested now.

## 2. Propose

At most seven proposals in all, strongest first. Fewer is better. Each is one line with its reason:

- **Merge.** Two or more items that are one idea. Name the item that survives and what it gains.
- **Drop.** An item overtaken by something shipped, against the app's principles, or untouched for eight weeks with no evidence behind it.
- **Split.** An item that is plainly two.
- **Rename.** An item whose name breaks the short-name rule (four words and 28 characters at most, naming the thing). Give the new name. The old one goes in `was`.
- **Wrong column.** An item that isn't where its work is: being built or tested belongs in Now, being shaped or drafted in Next, everything else in Later. Fix these without asking and list them in one line, since the column is a fact and not a choice.
- **Start next.** Up to three unstarted items, in order. For each: why now (evidence from use, something it unblocks, or a small build with a clear gain), a rough size, and the way in you'd suggest (start-idea, "Choose the way in").

Don't propose reordering for its own sake, and never propose more than three starts: untested and unfinished work is listed first, in one line, so the director sees what already waits.

## 3. Ask, then apply

Post the proposals as one short message, then ask through the question tool: accept all, or go through them. Going through them is one question each, yes or no, with your recommendation first.

- **Merge:** fold the context and sources into the survivor, and move the others to `Dismissed` with a line of context saying where they went. If a merged item has an open issue, close it as not planned with a comment naming the survivor.
- **Drop:** move it to `Dismissed`.
- **Split:** add the new item beside the old one.
- **Rename:** write the new `title` and keep the old one in `was`.
- **Start next:** move the items to the top of Later in that order, so they are the first the director sees to press Start on. Never press Start for them, and never move one to Next: an item reaches Next when its idea thread opens.

Record the run as `tidy/{YYYY-MM-DD}` in the roadmap's database: `ran_at`, `proposed`, `accepted`, and a one-line `note`. A proposal they refused is never made again: keep its key in the run record and check earlier runs first.

## Set-up

"Set up the roadmap tidy for {app}": create a weekly scheduled task in the app's own project that runs this skill, on the day and time the director names (suggest Sunday afternoon, before the programme note). Say that its proposals wait for them and nothing changes until they answer.

## Rules

- Never dismiss, merge or move an item without their yes.
- Never touch an item that is shaping, building or being tested.
- If the roadmap is already tidy, say so in one line and record the run.
