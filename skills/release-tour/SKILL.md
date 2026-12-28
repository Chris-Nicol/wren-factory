---
name: release-tour
description: Show the director what a release changed, scaled to its size: a few lines for something small, screenshots or snippets for a medium or large change, a recorded walkthrough for a very large one. Use for the twice-weekly update, or for "show me what changed", "give me the tour", "what's new in…".
---

# Release tour

The director doesn't read code or diffs. Once work is live they need to see what is new and where it lives, quickly enough that they can press Done or Test on the roadmap with confidence. The tour is scaled: never a video for a fix, never one line for a new screen.

## 1. What shipped

For a named release, take the PRs between the two positions of `main` it moved. For the twice-weekly update, take everything since the last one (see Twice a week). `release-notes.py` in the **launch-notes** skill lists either. Then read the issues they close, their specs, each PR's measured `size:` label and its pre-ask review comment. Group the PRs by `roadmap` parent. Fixes with no parent go in one group at the end.

## 2. Pick the scale, per feature

| The feature | Show |
| --- | --- |
| Small: fixes, wording, a change with no new screen or state | **Words.** Two or three lines: what is different, and where to see it |
| Medium or large: a new or changed screen, state or flow | **Pictures.** Three to six screenshots, each with a one-line caption saying where it is and what is new. For a change with no screen (an agent's output, a message, a tool), a short snippet of the real output |
| Very large: a new area of the app, a redesign, or a flow across several screens | **A walkthrough.** A recorded click-through of the main path, under two minutes, with a caption for each step, plus the pictures for anything the path misses |

The measured size is the starting point, not the rule: a big refactor nobody can see is words, and a small change to a screen they use daily deserves a picture. Say which scale you chose only if they ask.

## 3. Make it

- **Pictures.** Use the reviewer's screenshots where it took them (the app repo's `wren-shots` branch, one folder per PR). For a missing one, run the app as the reviewer does (`kit/review-serve.sh` and `kit/review-shoot.cjs`, with the app's `review` settings) and take it at phone and desktop width.
- **Walkthrough.** Record the same served app with the browser's video recording, moving at reading pace. Caption each step.
- **Say what you're showing.** These come from the built app with made-up data, not the director's live data. Say so once, at the top. Never sign in to the live app, and never show real data.
- Publish it as one page, newest feature first, titled "{App}: what's new, {date}". Each feature ends with where to find it in the live app and "Done or Test on the roadmap", with the roadmap link.

If the app can't be served that way, fall back a scale (words in place of pictures), and say so in one line.

## Twice a week

Each factory app gets one page twice a week, covering everything that went live since its last page, however many releases that was. A page per release would be one a day.

- **The range.** `tours.json`, beside the orchestrator's state file, holds for each repo the `head` its last page went up to, its `date` and its `url`. Pass that commit to `release-notes.py` as `--since`. Run it for each app listed there, and add one when the director asks.
- **Nothing the director would notice.** Make no page for that app and say so in one line. Still move `head` on.
- **Publish, then save.** Once the page is up, set `head` to the one the script printed, with the page's `date` and `url`. If a page fails, leave `head` alone, so the next one covers it.
- **Hand over** with one message holding every link, and under each the one thing most worth trying.

The task that runs this belongs to a thread of its own, not the orchestrator's, so the weekly handover leaves it alone.

## One feature

The test thread shows the same material on the feature's review page (the **test-feature** skill), so the director sees what changed on the page they test from. Asked for one feature, return only that feature's part, at its scale, for the test plan to hold: reuse it from the release's tour if that exists, and make it if not. Don't publish a second page for it.

## Rules

- Describe changes as the director will notice them. No file names, no PR numbers in the body; link them at the foot.
- Show only what shipped. Nothing from `next` that isn't live.
- One page per app per update. Asked again, link the one that exists.
