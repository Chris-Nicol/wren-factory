---
name: release-tour
description: Show the director what a release changed, scaled to its size: a few lines for something small, screenshots or snippets for a medium or large change, a recorded walkthrough for a very large one. Use after a release ships, or for "show me what changed", "give me the tour", "what's new in…".
---

# Release tour

The director doesn't read code or diffs. After a release they need to see what is new and where it lives, quickly enough that they can press Done or Test on the roadmap with confidence. The tour is scaled: never a video for a fix, never one line for a new screen.

## 1. What shipped

Take the release (the latest, unless they name one): the PRs between the last two positions of `main`, the issues they close, their specs, each PR's measured `size:` label and its pre-ask review comment. Group the PRs by `roadmap` parent. Fixes with no parent go in one group at the end.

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

## One feature

The test thread shows the same material inside the feature's test plan (the **test-feature** skill), so the director sees what changed on the page they test from. Asked for one feature, return only that feature's part, at its scale, for the test plan to hold: reuse it from the release's tour if that exists, and make it if not. Don't publish a second page for it.

## Rules

- Describe changes as the director will notice them. No file names, no PR numbers in the body; link them at the foot.
- Show only what shipped. Nothing from `next` that isn't live.
- One tour per release. Asked again, link the one that exists.
