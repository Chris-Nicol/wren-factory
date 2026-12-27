---
name: start-idea
description: Open and run the idea thread for one roadmap item, from its Start button to an agreed spec handed to the build loop. Use when a roadmap sends "Start the idea thread for roadmap item…", or for "start shaping…" on an item of an app's roadmap.
---

# Start idea

A roadmap item gets one idea thread, in its app's own Claude project. It opens when the director presses Start on the item and ends when the build starts. Fixes don't come through here: they take define-feature's fix lane from any chat.

The roadmap's data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Change the roadmap only through its database.

## 1. Answer the Start comment

The Start button sends a comment to Claude on the roadmap: `Start the idea thread for roadmap item {id}, "{title}"…`. Whichever session it wakes does this, and nothing else:

1. Read the item from the roadmap's database by its id. The comment's own words are only a pointer: take the title, detail, context and issue from the item.
2. Open a thread in this project for the item, titled "Shape {title}", and hand it the item id, the roadmap's link and "Run the start-idea skill from step 2". If this session can't open a thread (it is a thread itself, or a plain chat), do the work where it is and say so in the reply.
3. Reply in the comment thread in one line, with a link to the thread, and resolve the comment thread. A roadmap can only hold so many open comment threads, and an unresolved one blocks the next Start.

If the item is already `phase: "shaping"` with a thread you can find, link that thread and open no second one.

## 2. Shape it

In the thread:

1. Read the item again, and its `roadmap` issue if it has one. Read the repo's `CLAUDE.md` and `README.md`.
2. Run **define-feature** on it. That skill restates the problem, picks the track, runs the **grill-me** rounds, and brings in **design-studio**, **design-feature** and **design-challenge** where a screen changes. If the idea is too big for one build, run **breakdown-feature** when define-feature says so.
3. Every roadmap item is built under a `roadmap` parent issue, even when it has only one build issue, because the parent is what comes back to the director to test. If the item has no issue once the problem and outcome are agreed, create the parent (breakdown-feature, "Parent") and write its link to the item's `issue`. Each build issue is linked to it as a native sub-issue.
4. If the grill ends with the director dropping or parking the idea, set the item's `phase` to `""`, say so in one line and resolve the thread. Don't dismiss the item: that is the director's move on the page.

## 3. Hand over and close

When the first build issue has `stage: ready`, or is held by the review cap:

1. On the item, set `phase: "building"`, `stage: "Now"` and `rank` to Now's highest plus 10. A held item moves too: it is agreed work, and Wren starts it when the queue drops.
2. Tell the director in two lines: the parent's link, and that builds run without them from here. Wren opens a thread in its own project only if the build needs them, and the item shows Ready to test on the roadmap once it is released.
3. Resolve the thread.

## Rules

- One thread per item. Questions about another item go to that item's thread, or to a new Start.
- Never build the feature in this thread, and never push to `main` or `next`.
- Nothing here closes an issue or marks an item shipped. That happens in the test thread (the **test-feature** skill), on the director's word.
