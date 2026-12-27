# One thread per step, from roadmap to shipped (#102)

A feature has no single home. Its idea, its build questions and its testing are spread across whichever chat the director happened to open, the orchestrator's weekly thread and its sweeps. A finished parent waits at `stage: review` with nowhere to test it. Each step of a roadmap item gets one thread, in the project where that step belongs, and the roadmap page starts them.

## Shape

| Step | Where | Starts when | Ends when |
| --- | --- | --- | --- |
| Idea | A thread in the app's project (`start-idea`) | The director presses Start on the item | The first build issue is readied or held. The item moves to Now |
| Build | The Wren project. Silent, with a thread named after the feature only if it needs the director | The orchestrator picks up the ready issue | The parent reaches `stage: review` |
| Release | The orchestrator's thread, as before | `next` is ahead of `main` | The director taps Release |
| Test | A thread in the app's project (`test-feature`), or no thread at all | The director presses Test on an item that shows Ready to test, or Done if they have already lived with it | The director says done. The parent closes and the item joins Shipped |

- The page can't open a thread, and a session in the Wren project can't open one in an app's project. Start and Test send a comment to Claude on the roadmap, which wakes the app's project. The session that answers opens the thread.
- An item carries a `phase` (`shaping`, `building`, `testing`) beside the issue's mirrored stage. The page, the two skills and the sweep each set it at their own step (`templates/roadmap/SCHEMA.md`).
- Every roadmap item is built under a `roadmap` parent, even with one build issue, because the parent is what comes back to be tested.
- The test plan has three parts: what changed in one paragraph, things a machine couldn't test, and design watch-outs to sign off.
- In the test thread, each thing the director says is challenged, then sorted: fix now (a build issue under the parent), new roadmap item, or leave. The build loop builds every fix.

- Nothing limits how many ideas are started or how many features wait untested. The process reminds: the release message names what it makes Ready to test, the morning call lists what still waits, and the Sunday note lists ideas that have stalled for a week, with a card from the second week.
- The factory's own items have no screen to try. The orchestrator closes one once it has run for real and worked, and says so in the Sunday note.

## Decisions

| Question | Answer | From |
| --- | --- | --- |
| What starts an idea thread | A Start button on the item. Dragging only orders the roadmap | Agreed 27 Dec |
| How a build shows in the Wren project | Silent. A thread opens only when it needs the director | Agreed 27 Dec |
| When the director tests | After release, on the live app | Agreed 27 Dec |
| What starts the test thread | A Test button on the item | Agreed 27 Dec |
| Which work gets the threads | Roadmap items only. Fixes skip both and close on release | Agreed 27 Dec |
| What happens to thoughts raised in testing | Sorted in the thread. Fixes go to the build loop under the parent | Agreed 27 Dec |
| What the test plan holds | What changed, things a machine couldn't test, design watch-outs | Agreed 27 Dec |
| Where the thoughts skill works | Inside test threads only | Agreed 27 Dec |
| Whether the item moves itself | Yes: Shaping in Next, Now when the build starts, Ready to test after release, Shipped on the director's word | Agreed 27 Dec |

| New starts while features wait untested | No limit. Remind only | Agreed 27 Dec |
| Closing a feature already in use | A Done button beside Test, one tap, no thread | Agreed 27 Dec |
| When testing reaches the director | With each release | Agreed 27 Dec |
| The factory's own items | The orchestrator closes them on proof and reports on Sunday | Agreed 27 Dec |
| A stalled idea | Stays open. Reminded weekly, escalated from the second week | Agreed 27 Dec |
| Measuring the process | A chart on the health page, built under #80 | Agreed 27 Dec |

| How an idea thread opens | Draft first, brainstorm or grill. The director's word decides; otherwise the skill suggests, and doesn't ask when it's obvious. It learns their preference | Agreed 27 Dec |
| Skills around the process | `jot`, `tidy-roadmap`, `clear-desk` (which also answers "update" and "catch me up") and `release-tour` | Agreed 27 Dec |
| How much a release tour shows | Words for small, screenshots or snippets for medium and large, a recorded walkthrough for very large | Agreed 27 Dec |

| Thread names | `Idea: {name}`, `Build: {name}`, `Review: {name}`, with the roadmap item's own name | Agreed 27 Dec |
| Item names | Short: four words and 28 characters at most, naming the thing. A longer one is challenged when the item is made | Agreed 27 Dec |
| What the columns mean | Now is being built or tested, Next is being shaped or drafted, Later is everything else | Agreed 27 Dec |
| The review page | One standard page (`templates/review/`): each thing to test is marked pass or fail, a fail takes a note, and the header stays in view with a short summary | Agreed 27 Dec |
| When feedback is acted on | Fail notes and comments wait for Plan fixes on the page or the director's word in the thread | Agreed 27 Dec |
| Fixes from a review | Build issues under the item's original parent. Once one is live its tests reopen and its comments resolve | Agreed 27 Dec |
| Closing from the page | A Reviewed button, or the director's word, closes the parent and the roadmap item and resolves the thread | Agreed 27 Dec |
| Fixes on the review page | Every fix shows a pill with its issue number and stage, following the issue (`#85 · Review`), and gets Pass and Fail once it is live, whether it came from a test, a comment or the thread | Agreed 27 Dec |
| The header tally | One ring with the total in the middle, sliced into passed, failed and fixing | Agreed 27 Dec |

## Acceptance criteria

1. An item nobody has started shows a Start button. Pressing it sends one comment to Claude naming the item's id, marks the item Shaping, and moves an item in Later to Next.
2. An item whose issue is at `stage: review` shows Ready to test and a Test button. Pressing it sends one comment to Claude naming the item's id and marks the item Testing.
3. If the comment can't be sent, the item is left as it was and the page says why.
4. `start-idea` opens one thread for an item, runs define-feature in it, files the `roadmap` parent if the item has none, and at hand-off moves the item to Now and resolves the thread.
5. `test-feature` opens one thread for an item, posts the three-part plan, sorts each thought, files fixes under the parent through the build loop, and closes the parent only on the director's word once every fix is live.
6. The orchestrator opens a feature thread the first time work under a parent needs the director, sends later asks about that parent to it, and answers "status of X" from GitHub.
7. The sweep moves an item to Now, as Building, when a build issue under its parent is under way.

8. An item that shows Ready to test also shows Done. Pressing it sends one comment to Claude naming the item's id and marks the item Closing. The session that answers closes the parent only if no build issue under it is open.
9. The release message names each feature the release makes Ready to test.
10. The orchestrator closes a parent in the kit's own repo only with proof from real work, linked in its closing comment, and lists it in the Sunday note.
11. The Sunday note lists each idea stalled for a week, and puts a card on one listed two Sundays running.

12. `start-idea` opens with the way the director named. With none named it uses the obvious way without asking, or suggests one, and records the way used.
13. `jot` adds an idea to Later or to an existing item, replies in one line, and offers clarifying questions at most once.
14. `tidy-roadmap` makes at most seven proposals and changes nothing without the director's yes.
15. `clear-desk`, asked for an update, answers for a feature, an app or everything, and changes nothing.
16. `clear-desk`, asked to clear the desk, lists what waits on the director across every factory repo, quickest first, and acts only on their answers.
17. `release-tour` picks its scale per feature and says its pictures use made-up data.

18. The idea thread is titled `Idea: {name}`, the feature thread `Build: {name}` and the test thread `Review: {name}`.
19. An item made by `jot`, the sweep, the stamping skill or the test thread gets a short name, and the edit panel warns when a name runs long.
20. The sweep puts every open item in the column its work is in.
21. A review page shows Pass and Fail on every test, and Fail opens a note that saves.
22. Nothing is filed from a fail or a comment until Plan fixes is pressed or the director says so.
23. A fix found in review is a sub-issue of the item's parent, and its tests reopen once it is released.
24. Reviewed closes the parent as shipped when no fix is outstanding.
25. Every fix on a review page shows a pill with its issue number and stage, and gets Pass and Fail once it is live, wherever it was raised.
26. The review page's header shows one ring with the total in the middle, sliced into passed, failed and fixing.

## Out of scope

- Waking an app's project from the Wren project with no tap from the director.
- Test threads for fixes.
- Using the thoughts skill outside a test thread.
- The health page chart of how the process is doing (#80).

## Test plan

- The page: load it with stand-in data and a stand-in for comments, press Start and Test, and read what was sent and what was saved (criteria 1 to 3).
- The first real Start and the first real Test on an app's roadmap show whether the comment wakes a session that can open a thread. If it can't, the skills do the work in the session that was woken.
- None of the new skills has eval cases yet. Each is proved by its first real use.
