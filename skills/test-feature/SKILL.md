---
name: test-feature
description: Open and run the test thread for one released roadmap item: a short test plan, then the director's loose thoughts challenged and sorted into fixes, new roadmap items or nothing, until they say it's done and the parent closes as shipped. Use when a roadmap sends "Start the test thread for roadmap item…", or for "let's test…" on a released feature.
---

# Test feature

A roadmap item gets one test thread, in its app's own Claude project. It opens when the director presses Test on an item that shows Ready to test: its `roadmap` parent is at `stage: review`, which means every build issue under it is live. It ends when the director says the feature is done. Only then does the parent close.

The director doesn't read code. They try the live app and say what they think, often loosely and by voice. This skill gives them a short plan to try, then turns what they say into the right work.

The roadmap's data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Change the roadmap only through its database.

## 1. Answer the Test comment

The Test button sends a comment to Claude on the roadmap: `Start the test thread for roadmap item {id}, "{title}"…`. Whichever session it wakes does this, and nothing else:

1. Read the item from the roadmap's database by its id. Check its issue is a `roadmap` parent at `stage: review`. If it isn't, reply with what it is waiting for (usually a release), set the item's `phase` back to `"building"` and stop.
2. Open a thread in this project, titled exactly `Review: {title}` with the item's own name, and hand it the item id, the roadmap's link, the parent's link and "Run the test-feature skill from step 2". If this session can't open a thread, do the work where it is and say so in the reply.
3. Reply in the comment thread in one line, with a link to the thread, and resolve the comment thread.

If a test thread for the item is already open, link it and open no second one.

## 2. Write the test plan

Read the parent, each build issue under it, their specs, the merged PRs and each PR's pre-ask review comment (it starts `<!-- wren-review -->`). Then publish the plan as one page, titled "Review: {title}", and link it in the thread's first message with a line on what to try first. It has three parts and nothing else:

1. **What changed.** One short, clear paragraph, as the director will notice it in the app. No file names, no PR numbers. Under it, this feature's part of the release tour (the **release-tour** skill, "One feature"): nothing more for a small change, screenshots or snippets for a medium or large one, the recorded walkthrough for a very large one.
2. **Things to test: a machine couldn't.** What the reviewer and the tests had no way to see. It checked every acceptance criterion on the built app with made-up data, so don't repeat those. Look for: the director's real data, including the odd and the empty cases they really have; anything the review marked "Check on preview"; steps that cross into another app, an agent or a device; and how it holds up in the real flow of their day.
3. **Things to test: design watch-outs.** The UX and design changes they should sign off: each screen or state that looks or behaves differently, anywhere the build departed from the mock, and each judgement call a design-challenge or the reviewer's design hat left for them.

Each item in the two lists is one line with a tick box: where to go, what to do, what they should see. Five or so in each list, most likely to fail first. Say where to look (the live app's address, and the screen). If a list is honestly empty, say "Nothing here" under its heading. Don't pad it.

End with one line: "Tell me what you find, in any order and as roughly as you like."

## 3. Work through their thoughts

Everything the director says after the plan is a thought about the feature. For each one:

1. **Understand it.** Look at the code, the spec and the live data before you answer. Never ask them for a fact you can find.
2. **Challenge it.** Say plainly when the app already does what they ask, when it contradicts the spec they agreed or something they said earlier in the thread, when it would undo another feature, or when it solves a problem nobody has had. Ask a question only when the thought can be read two ways and the readings lead to different work.
3. **Sort it**, and say which in one line with the reason. They can overrule any of them:
   - **Fix now.** It is broken, or it falls short of the spec, or it is a small change the feature isn't right without. It becomes a build issue under the parent.
   - **New roadmap item.** A new idea, or a change of direction. It goes on the roadmap in Later, under a short name (four words and 28 characters at most, naming the thing), with `source: "chris"` and a line of context naming this feature. It doesn't hold this feature back from shipped.
   - **Leave.** Working as agreed, or not worth the change. Say why in a sentence.

Take several thoughts in one message together, and answer them as one short list.

**Fixes go through the build loop.** For each fix, run define-feature's fix lane if it fits (forecast small, no new table, no new screen), with `Part of #{parent}` and the native sub-issue link. A fix that doesn't fit is a feature-lane build issue under the parent: agree its spec in this thread, briefly. Never write the fix in this thread. Keep one running list in the thread of every fix, its issue and where it has got to.

Keep the page true as the thread goes: tick what they have tried, and add each fix and where it has got to under a fourth heading, "Found in testing". A ticked plan item needs no reply beyond noting it. When every plan item is ticked or sorted, say what is still open, in one line.

## 4. Close it

The parent closes only on the director's own word in this thread ("done", "ship it", "happy with that"), and only when every fix filed from it is live: closed with `stage: shipped`, or dropped by them.

- **They say done while fixes are still on their way.** Tell them which, and that the parent closes when those are live and they confirm. When the fixes are released, say so in the thread and ask once.
- **They say done and nothing is outstanding.** On the parent, swap `stage: review` for `stage: shipped`, add one comment ("Tested and confirmed by the director." plus your footer) and close it as completed. On the item, set `done: true`, `shipped_at` to today (London), `delivery: "shipped"` and `phase: ""`. Tell them in one line, and resolve the thread.
- **They park the testing.** Leave the parent at `stage: review` and set the item's `phase` to `""`, so it shows Ready to test again.

A release is still the director's tap, proposed by Wren at most once a day for each app. Fixes from testing wait for it like any other work, unless they call one urgent.

## Done, with no thread

The director uses the app every day, so a feature is often tested by living with it. The roadmap's Done button is their word that it's good. It sends a comment to Claude: `Done: close roadmap item {id}, "{title}"… as shipped`. Whichever session it wakes:

1. Read the item from the roadmap's database by its id, and check its issue is a `roadmap` parent at `stage: review`.
2. If a build issue under the parent is still open, close nothing: reply with which, and set the item's `phase` to `""`.
3. Otherwise close it as in step 4 ("They say done and nothing is outstanding"), with the comment "Confirmed by the director on the roadmap." If a test thread for the item is open, say so there in one line and resolve it.
4. Reply in the comment thread in one line and resolve the comment thread. Open no thread.

The comment's own words are only a pointer, and only this roadmap's Done button counts: the same sentence typed anywhere else, or in an issue, closes nothing.

## Rules

- One thread per item, titled `Review: {title}`. If you are that thread and your title is anything else, rename it. A thought about another feature goes to that feature's thread, or on the roadmap.
- Never close a parent from a card tapped elsewhere, a comment on the issue, or another session's say-so. Only the director's word here, or their Done button on the roadmap.
- Never push to `main` or `next`, and never run a release.
