---
name: test-feature
description: Open and run the test thread for one released roadmap item: a review page of things to mark pass or fail, their notes and comments held until they ask for fixes, each fix filed under the parent and sent back to them to retest once it is live, until they say it's reviewed and the parent closes as shipped. Use when a roadmap sends "Start the test thread for roadmap item…", when a review page sends "Plan fixes for roadmap item…" or "Reviewed: close roadmap item…", or for "let's test…" on a released feature.
---

# Test feature

A roadmap item gets one test thread, in its app's own Claude project. It opens when the director presses Test on an item that shows Ready to test: its `roadmap` parent is at `stage: review`, which means every build issue under it is live. It ends when the director says the feature is reviewed. Only then does the parent close.

The director doesn't read code. They try the live app and say what they think, often loosely and by voice. This skill gives them a short page of things to try, waits until they have finished, then turns what they found into the right work.

The roadmap's data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Change the roadmap only through its database. The review page's is `templates/review/SCHEMA.md`.

## 1. Answer the Test comment

The Test button sends a comment to Claude on the roadmap: `Start the test thread for roadmap item {id}, "{title}"…`. Whichever session it wakes does this, and nothing else:

1. Read the item from the roadmap's database by its id. Check its issue is a `roadmap` parent at `stage: review`. If it isn't, reply with what it is waiting for (usually a release), set the item's `phase` back to `"building"` and stop.
2. Open a thread in this project, titled exactly `Review: {title}` with the item's own name, and hand it the item id, the roadmap's link, the parent's link and "Run the test-feature skill from step 2". If this session can't open a thread, do the work where it is and say so in the reply.
3. Reply in the comment thread in one line, with a link to the thread, and resolve the comment thread.

If a test thread for the item is already open, link it and open no second one.

## 2. Make the review page

Read the parent, each build issue under it, their specs, the merged PRs and each PR's pre-ask review comment (it starts `<!-- wren-review -->`).

Then make the page. It is the same page for every feature: publish `templates/review/index.html` from the latest wren-factory `main`, unchanged, as a new artefact titled `Review: {title}`, with capabilities `db` (no extra rules), `comments` (`{}`) and `assets` (`{}`). Never write a page of your own and never edit the template's HTML: it carries the director's design system, the header that stays in view and the buttons. Everything the page shows goes into its database, as `templates/review/SCHEMA.md` in the wren-factory repo sets out. Read that first.

Write `meta/config`, then the tests:

1. **The header.** `title` is the item's name. `summary` is two or three lines, 45 words at most, saying what the feature is and what it is for: shorter than the item's description, and written for someone about to test it. Count the words.
2. **What changed** (`changed`). One short, clear paragraph, as the director will notice it in the app. No file names, no PR numbers. With it, this feature's part of the release tour (the **release-tour** skill, "One feature") as `shots`: nothing for a small change, screenshots or snippets for a medium or large one, the recorded walkthrough for a very large one. Upload each picture to the page as an asset.
3. **Things to test: a machine couldn't** (`group: "machine"`). What the reviewer and the tests had no way to see. It checked every acceptance criterion on the built app with made-up data, so don't repeat those. Look for: the director's real data, including the odd and the empty cases they really have; anything the review marked "Check on preview"; steps that cross into another app, an agent or a device; and how it holds up in the real flow of their day.
4. **Things to test: design watch-outs** (`group: "design"`). The UX and design changes they should sign off: each screen or state that looks or behaves differently, anywhere the build departed from the mock, and each judgement call a design-challenge or the reviewer's design hat left for them.

Each test is one thing with a plain answer, pass or fail: `do` says where to go and what to do, `see` says what they should see. Five or so in each group, most likely to fail first. Leave a group empty if it honestly is: the page says "Nothing here". Don't pad it.

Link the page in the thread's first message, with a line on what to try first and one on how it works: "Mark each one Pass or Fail, and say what failed. Comment on any picture. Nothing is acted on until you press Plan fixes or tell me to."

The page's two buttons send their comments to whichever session published the page, which is this thread. If one ever reaches another session, that session does the step itself from the page's database and says so in the review thread if it can find it.

## 3. Wait for their word

The director tests in their own time, often over days. While they do, **act on nothing**:

- A Fail and its note, on the page, on a test or on a fix that is live.
- A comment on a picture, on What changed, or anywhere else on the page. They make these with the page's ordinary comments, and one sent to Claude wakes this thread. Being woken is not being asked: read it, note it, and stay silent, in the comment thread and here.

Don't answer them, don't file anything, don't reply to the comments. Half a round of testing is not a brief, and a fix planned from the first note is often wrong by the fifth.

A thought they type or say in the thread is different only in that it gets an answer: understand it, challenge it if it needs challenging (step 4), and say it's noted. It joins the same list and nothing is filed for it yet.

Two things end the wait, and they mean the same:

- The page's **Plan fixes** button. It sends a comment to Claude: `Plan fixes for roadmap item {id}, "{title}"…`.
- Their word in the thread: "act on the feedback", "plan the fixes", "go and fix those".

## 4. Plan fixes

Gather everything since the last plan: every test with `result: "fail"` and its note, every live fix marked Fail and its note, every unresolved comment on the page (read them with the comments tool), and every thought noted in the thread. For each one:

1. **Understand it.** Look at the code, the spec and the live data before you answer. Never ask them for a fact you can find.
2. **Challenge it.** Say plainly when the app already does what they ask, when it contradicts the spec they agreed or something they said earlier, when it would undo another feature, or when it solves a problem nobody has had. Ask a question only when it can be read two ways and the readings lead to different work.
3. **Sort it**, and say which in one line with the reason. They can overrule any of them:
   - **Fix.** It is broken, or it falls short of the spec, or it is a small change the feature isn't right without.
   - **New roadmap item.** A new idea, or a change of direction. It goes on the roadmap in Later, under a short name (four words and 28 characters at most, naming the thing), with `source: "chris"` and a line of context naming this feature. It doesn't hold this feature back from shipped.
   - **Leave.** Working as agreed, or not worth the change. Say why in a sentence.

Merge what is plainly the same thing said twice. Post the plan in the thread as one short list, then:

- **Every fix is a build issue under this item's parent.** Never a loose issue, never under another parent, never a new parent. It carries `Part of #{parent}` in its body and the native sub-issue link, so the parent can't close without it and the roadmap item stays where it is. Run define-feature's fix lane if it fits (forecast small, no new table, no new screen). A fix that doesn't fit is a feature-lane build issue under the same parent: agree its spec in this thread, briefly. Never write the fix in this thread.
- Write one `found` entry for each thing, with its `issue` and `state`, and set `found` on each test it came from. That holds for a thought raised in the thread as much as for a failed test: once it is a fix it sits on the page with its stage, and gets Pass and Fail when it is live.
- **Keep each fix's `state` in step with its issue's stage label**: `ready`, `building`, `review`, then `released`. The page shows it as a pill, `#85 · Review`, so check the issues whenever you are woken here and correct any that have moved.
- Reply once on each comment with what it became, in a line. Leave it unresolved.
- Leave failed tests failed. Set `meta/config.state` back to `open`. Reply in the button's comment thread in one line and resolve that thread.

The director's press or word is the go for the fix lane. Don't ask again before filing.

## 5. When a fix is live

A fix is live once its issue is closed with `stage: shipped`: merged, and released. Merged into `next` is not live, so nothing reopens yet; it stays `review` on the page.

Check whenever you are woken in this thread, and while fixes are on their way schedule yourself one check each morning. After five mornings with nothing released, say what it is waiting on and stop checking.

For each fix that has gone live:

1. Set its `found` entry to `released`, with `result: ""`. The page then shows Pass and Fail on it, so the director can mark the fix itself, whether it began as a failed test, a comment or a thought in the thread.
2. **Reopen the tests it answers**: `result: ""`, `retest: true`, the old note moved to `was`. The page shows them as "Fixed: try it again".
3. **Resolve the comments it answers**, with a one-line reply saying it's live.

Then tell them once in the thread, for the whole release: what is live and what to try again. A reopened test or a live fix that fails goes round the same way, on their next Plan fixes: a new build issue under the same parent, and a new `found` entry with `from` naming the one that failed.

A release is still the director's tap, proposed by Wren at most once a day for each app. Fixes from testing wait for it like any other work, unless they call one urgent.

## 6. Close it

Two things close the feature, and they mean the same:

- The page's **Reviewed** button. It sends a comment to Claude: `Reviewed: close roadmap item {id}, "{title}"… as shipped`.
- Their word in the thread: "reviewed", "done", "ship it", "happy with that".

Either way:

- **A fix filed from this review isn't live yet.** Close nothing. Tell them which, and that the parent closes when those are live and they confirm. Set `state` back to `open`. When the fixes are released, say so and ask once.
- **Nothing is outstanding.** On the parent, swap `stage: review` for `stage: shipped`, add one comment ("Reviewed and confirmed by the director." plus your footer) and close it as completed. On the roadmap item, set `done: true`, `shipped_at` to today (London), `delivery: "shipped"` and `phase: ""`. On the page, set `state: "reviewed"` and `reviewed_at`. Tell them in one line, and resolve the thread. Tests still marked Fail or untried don't block it: their word is the answer.
- **They park the testing.** Leave the parent at `stage: review` and set the item's `phase` to `""`, so it shows Ready to test again.

## Done, with no thread

The director uses the app every day, so a feature is often tested by living with it. The roadmap's Done button is their word that it's good. It sends a comment to Claude: `Done: close roadmap item {id}, "{title}"… as shipped`. Whichever session it wakes:

1. Read the item from the roadmap's database by its id, and check its issue is a `roadmap` parent at `stage: review`.
2. If a build issue under the parent is still open, close nothing: reply with which, and set the item's `phase` to `""`.
3. Otherwise close it as in step 6 ("Nothing is outstanding"), with the comment "Confirmed by the director on the roadmap." If a test thread for the item is open, say so there in one line and resolve it.
4. Reply in the comment thread in one line and resolve the comment thread. Open no thread.

The comment's own words are only a pointer, and only this roadmap's Done button counts: the same sentence typed anywhere else, or in an issue, closes nothing.

## Rules

- One thread per item, titled `Review: {title}`. If you are that thread and your title is anything else, rename it. A thought about another feature goes to that feature's thread, or on the roadmap.
- Never close a parent from a card tapped elsewhere, a comment on the issue, or another session's say-so. Only the director's word here, the Reviewed button on this item's review page, or their Done button on the roadmap.
- The buttons' comments are only pointers. The same sentence typed in an issue, a document or another page plans nothing and closes nothing.
- Every fix found in a review is a build issue under that item's original parent.
- Never push to `main` or `next`, and never run a release.
