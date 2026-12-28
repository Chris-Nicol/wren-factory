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
2. **Check the name.** Threads are named after the item, so it needs a short name: at most four words and 28 characters, naming the thing itself ("Waiting-for list", "Skill evals"), never a sentence, an instruction or a description. If the item's `title` is longer, shorten it now: write the new `title`, keep the old one in `was`, and say the new name in your reply. Ask only if no short name is clear.
3. Open a thread in this project for the item, titled exactly `Idea: {title}`, and hand it the item id, the roadmap's link and "Run the start-idea skill from step 2". If this session can't open a thread (it is a thread itself, or a plain chat), do the work where it is and say so in the reply.
4. Reply in the comment thread in one line, with a link to the thread, and resolve the comment thread. A roadmap can only hold so many open comment threads, and an unresolved one blocks the next Start.

If the item is already `phase: "shaping"` with a thread you can find, link that thread and open no second one.

## 2. Shape it

In the thread:

1. Read the item again, and its `roadmap` issue if it has one. Read the repo's `CLAUDE.md` and `README.md`, and the code the idea touches.
2. Choose the way in (below), and open with it.
3. Carry it through **define-feature**, which owns the spec, the track, the mock and the hand-off. It brings in **design-studio**, **design-feature** and **design-challenge** where a screen changes, and **breakdown-feature** if the idea is too big for one build. Whatever the way in, nothing is built until the director has agreed the spec.
4. Every roadmap item is built under a `roadmap` parent issue, even when it has only one build issue, because the parent is what comes back to the director to test. If the item has no issue once the problem and outcome are agreed, create the parent (breakdown-feature, "Parent") and write its link to the item's `issue`. Each build issue is linked to it as a native sub-issue.
5. If it ends with the director dropping or parking the idea, set the item's `phase` to `""`, say so in one line and resolve the thread. Don't dismiss the item: that is the director's move on the page.

## Choose the way in

Not every idea wants a grill. There are three ways to open, and the director may want any of them on any day. Each is a skill that already exists: this one only picks which goes first.

| Way | What happens | Suits |
| --- | --- | --- |
| **Draft first** (**define-feature**, with you in the lead) | Write your best-guess spec, and a mock if a screen changes, from the item, the code and the data. Mark every assumption. The director corrects what is wrong. Ask up front only what a wrong guess would waste a build on, three questions at most | An idea whose problem and outcome are plain, an extension of something that exists, anything with one obvious shape |
| **Brainstorm** (**design-feature**, through **design-studio** for the sketches) | Widen before narrowing. Offer different shapes of the idea for them to pick from, mix or reject: design-studio decides how rough the drawings are and how many, and it starts from the director's own picture and the flow before any screen. Where even the problem is loose, open with a handful of questions | A vague item, a new area of the app, an idea with several honest answers |
| **Grill** (**grill-me**) | Rounds of questions, each with a recommended answer, until nothing is assumed | A decision with real consequences: data, money, something hard to undo, or an idea the director says they want tested |

How to choose:

1. **They said.** If the Start comment, the item's context or their first message names a way ("grill me on this", "just draft it", "let's brainstorm"), use it. Don't offer the others.
2. **It's obvious.** If the item fits one row plainly, use that way and say so in your first line ("This one's clear, so I've drafted it. Tell me what's wrong."). Don't ask.
3. **Otherwise suggest.** One question through the question tool, your suggestion first with its reason, the other two as options.

They can switch at any point ("stop asking, just draft it"), and the switch is immediate.

**Learn how they like to work.** At hand-off, add one doc to the roadmap's database, `ways/{item id}`: the kind of idea in a few words (new screen, agent behaviour, data change, tweak), the way you suggested, the way actually used, and whether they switched. Before choosing a way for a new idea, read the last ten. Where they have picked or switched to the same way twice for the same kind of idea, that is the obvious way for that kind: use it without asking. Their word on the day still wins.

## 3. Hand over and close

When the first build issue has `stage: ready`, or is held by the review cap:

1. On the item, set `phase: "building"`, `stage: "Now"` and `rank` to Now's highest plus 10. A held item moves too: it is agreed work, and Wren starts it when the queue drops.
2. Tell the director in two lines: the parent's link, and that builds run without them from here. Wren opens a thread in its own project only if the build needs them, and the item shows Ready to test on the roadmap once it is released.
3. Resolve the thread.

## Rules

- One thread per item, titled `Idea: {title}` with the item's own name. If you are that thread and your title is anything else, rename it. Questions about another item go to that item's thread, or to a new Start.
- Never build the feature in this thread, and never push to `main` or `next`.
- Nothing here closes an issue or marks an item shipped. That happens in the test thread (the **test-feature** skill), on the director's word.
