# Review page: data contract

A review page is one Claude artefact for one released roadmap item, published from `templates/review/index.html` by the review thread (`skills/test-feature`). The page is the same for every feature. Everything it shows is in the artefact's database.

Publish it with capabilities `db` (no extra rules), `comments` (`{}`, for the header buttons) and `assets` (`{}`, for the tour's pictures). Never change the HTML to change a review: a new look goes into the template.

## `meta/config`

| Field | What |
| --- | --- |
| `title` | The roadmap item's name. The header shows it, and the page is titled `Review: {title}` |
| `summary` | The header's summary under the name: two or three lines, 45 words at most, saying what the feature is and what it is for. The page cuts it off after three lines |
| `app` | The repo name |
| `item` | The roadmap item's id |
| `parent` | The parent issue's URL |
| `live` | The live app's address (`https://…`) |
| `changed` | What changed: one short paragraph, as the director will notice it in the app |
| `shots` | The tour, in order: `[{ "src", "caption", "kind" }]`. `src` is the `/_blob/…` address of a picture or recording uploaded to this page as an asset. A page can't load one from another site, so nothing else shows. `kind` is `"img"` (the default) or `"video"` |
| `state` | `open`, `planning` (Plan fixes pressed, the thread hasn't answered yet), `closing` (Reviewed pressed) or `reviewed` |
| `planned_at`, `reviewed_at` | ISO times |
| `plan_thread`, `done_thread` | The comment threads the two buttons write to |

## `tests/{id}`

One thing to test.

| Field | What |
| --- | --- |
| `group` | `machine` (a machine couldn't test it) or `design` (a design watch-out) |
| `rank` | Order within the group: 10, 20, 30… |
| `do` | Where to go and what to do, one line |
| `see` | What they should see, one line |
| `result` | `""` (not tried), `pass` or `fail` |
| `note` | What failed, in the director's words. Only shown on a fail |
| `tried_at` | ISO time of the last Pass or Fail |
| `retest` | `true` once a fix for this fail is live and the item has been reopened |
| `was` | The note from the fail the fix answered, kept when the item is reopened |
| `found` | The id of the `found` entry its fail became |

## `found/{id}`

One thing found in testing, after the fixes have been planned: a failed test, a comment on the page, or something the director raised in the thread.

| Field | What |
| --- | --- |
| `text` | What it is, one line |
| `rank` | Order |
| `issue` | The build issue's URL, if it became one |
| `state` | For a fix, where its issue is: `ready`, `building`, `review` or `released` (live). Otherwise `roadmap` (a new roadmap item) or `left` |
| `from` | Where it came from: a test's id, `comment:{thread id}` or `thread` |
| `result` | `""` (not tried), `pass` or `fail`. Only a fix that is live can be marked |
| `note` | What failed, in the director's words. Only shown on a fail |
| `tried_at` | ISO time of the last Pass or Fail |

## What the page shows

- **A stage pill on every fix**, linked to its issue: `#85 · Ready`, `#85 · Building`, `#85 · Review`, `#85 · Live`. It follows the issue's stage label: `stage: ready` is `ready`, `stage: building` is `building`, `stage: review` is `review` (merged into `next` and waiting for a release is still `review`), and closed with `stage: shipped` is `released`. A failed test shows its fix's pill while the fix is on its way.
- **Pass and Fail on a fix once it is live**, with the same note on a fail as a test has. Before that it shows the pill alone. A new roadmap item or something left shows a plain label and no buttons.
- **The tally in the header**: one ring with the number of items in the middle, sliced into passed, failed and fixing, with those three counts beside it. Items are every test plus every fix. Fixing is a fix on its way, or a failed test whose fix is on its way. Failed is a failed test with no fix on its way, or a live fix marked Fail. The grey of the ring is what hasn't been tried.

## Who writes what

- **The director, on the page.** Pass and Fail write `result`, `tried_at` and clear `retest`, on a test or on a fix that is live. The note writes `note`. Plan fixes sends a comment to Claude ("Plan fixes for roadmap item…") and sets `state: "planning"`. Reviewed sends one ("Reviewed: close roadmap item… as shipped") and sets `state: "closing"`. Feedback on What changed, a picture included, is an ordinary comment on the page: the page has no comment button of its own.
- **The review thread** (`skills/test-feature`). Writes `meta/config` and the `tests` when it makes the page. Nothing the director marks or writes is acted on until Plan fixes or their word in the thread. Then it writes `found`, sets `state` back to `open`, and keeps each `found` entry's `state` in step with its issue's stage label as the fix moves. Once a fix is live it reopens the tests it answers (`result: ""`, `retest: true`, `note` moved to `was`) and resolves the comments it answers. On Reviewed it sets `state: "reviewed"` and `reviewed_at`.
