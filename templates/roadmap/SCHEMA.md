# Standard roadmap artefact: data contract

Every roadmap is a Claude artefact made from `index.html` in this folder, declaring `db`. Agents (signal agent, Wren sweep, the app project) change it only through the artefact's db, never by editing HTML.

## `meta/config`
- `name`: page title, e.g. "Coaching Hub roadmap"
- `app`: repo name, e.g. "coaching-hub-app"
- `refresh_thread`: the comment thread the Refresh button reuses. Set by the page
- `synced_at`: ISO time of the sweep's last sync of this roadmap, shown as "Last synced"
- `lessons_thread`: the comment thread a lesson strike reuses. Set by the page

## `items/{id}` (one doc per item)
| field | meaning |
| --- | --- |
| `title` | The item's short name: at most four words and 28 characters, naming the thing itself, never a sentence or an instruction. Threads are named after it (`Idea: {title}`, `Build: {title}`, `Review: {title}`) |
| `was` | The longer name it had before it was shortened, if any |
| `detail` | Short description. For a suggestion, the evidence in one or two lines |
| `issue` | GitHub issue URL once filed, else "" |
| `stage` | `Suggested`, `Now`, `Next`, `Later` or `Dismissed`. The three columns say where the work is, not how much it matters: **Now** is being built or waiting to be tested, **Next** is being shaped or drafted, **Later** is everything nobody has started. `rank` is the priority inside a column |
| `rank` | Priority; lower is higher. Page renumbers in steps of 10 |
| `delivery` | Read-only mirror of the filed issue's stage label: `idea`, `defining`, `ready`, `building`, `review`, `shipped`. For a roadmap parent split into children, the parent's own label. "" when not filed |
| `needs_chris` | true while the issue has the repo's question label; shown as a pink Needs you flag |
| `phase` | Where the item is on its way to shipped: `shaping` (its idea thread is open), `building` (agreed and handed to the build loop), `testing` (its test thread is open), `closing` (Done was pressed and its issue is being closed), or "". The page shows a filed item whose `delivery` is `review` as Ready to test, with a Test button |
| `started_at` | `YYYY-MM-DD` Start was pressed, else "" |
| `done` | true once shipped |
| `shipped_at` | `YYYY-MM-DD` when shipped, else "" |
| `context` | Longer background, shown in the details panel; editable on the page |
| `sources` | Evidence: list of `{label, url?, note?}` |
| `found_at` | `YYYY-MM-DD` a suggestion was found |
| `source` | Who added it: `chris`, `signal`, `critic`, `wren`, or `github` for an issue the sweep or the stamping skill picked up |
| `key` | Critic items only: the finding's slug. One that has been raised is never raised again, whatever became of it |
| `cause` | Critic items only: the kind of fault, a slug shared by every app |

## `lessons/{key}` (one doc per lesson, from a signal lens)
| field | meaning |
| --- | --- |
| `text` | The lesson in one sentence: a pattern in how the director works |
| `lens` | Short name of the lens that found it, from the app's Signals section |
| `weeks` | London dates of the Mondays of the weeks behind it, `YYYY-MM-DD`. At least two |
| `sources` | Evidence: list of `{label, url?, note?}` |
| `added_at` | `YYYY-MM-DD` it was first added |
| `struck` | true once the director strikes it; a struck lesson is never re-added or rewritten |
| `struck_at` | `YYYY-MM-DD` it was struck, else "" |

## `runs/{YYYY-MM-DD}` (one doc per weekly signal run, London date)
| field | meaning |
| --- | --- |
| `ran_at` | ISO time the run finished |
| `result` | `ok`, `thin` (not enough to go on) or `failed` |
| `note` | One line: what it found, why it was thin, or the failed step and error |
| `suggested` | How many Suggested items it filed |
| `lessons_added`, `lessons_updated` | Lesson keys |
| `lenses` | Map of lens name to a one-line outcome |

## `critic/{YYYY-MM-DD}` (one doc per weekly critic run, London date)
| field | meaning |
| --- | --- |
| `ran_at` | ISO time the run finished |
| `result` | `ok` or `failed` |
| `note` | One line: what it raised, "nothing worth raising", or the failed step and error |
| `commit` | The commit of `next` it read |
| `merged` | How many PRs were merged in the week |
| `raised` | List of `{key, cause, title}`, at most three |

## `ways/{item id}` (one doc per idea thread, written by `skills/start-idea`)
| field | meaning |
| --- | --- |
| `kind` | The kind of idea, in a few words: new screen, agent behaviour, data change, tweak |
| `suggested` | The way in that was suggested: `draft`, `brainstorm` or `grill` |
| `used` | The way actually used |
| `switched` | true if the director changed the way part-way |
| `at` | `YYYY-MM-DD` of the hand-off |

## `tidy/{YYYY-MM-DD}` (one doc per weekly roadmap tidy, London date, written by `skills/tidy-roadmap`)
| field | meaning |
| --- | --- |
| `ran_at` | ISO time the run finished |
| `proposed` | List of `{key, kind, title}`: `kind` is `merge`, `drop`, `split` or `start` |
| `accepted` | The keys the director accepted. A refused proposal is never made again |
| `note` | One line |

## Who writes what
- Signal agent (`skills/read-signals`): adds items with `stage: "Suggested"`, `source: "signal"`, and never moves or reorders other items. Adds and updates unstruck `lessons/`, and writes one `runs/` doc per run.
- Weekly critic (`skills/weekly-critic`): adds at most three items a week with `stage: "Suggested"`, `source: "critic"`, a `key` and a `cause`, and writes one `critic/` doc per run. It never changes another item.
- The director (page, lessons): strikes or unstrikes a lesson (`struck`, `struck_at`). Where comments are available the page also asks Claude to apply it now.
- Jot (`skills/jot`): adds an item to Later with `source: "chris"`, or adds to an existing item's `context`. It never moves or starts one.
- Roadmap tidy (`skills/tidy-roadmap`): on the director's yes only, merges, dismisses, splits and reorders items that nobody has started.
- Chris (page): promotes, dismisses, drags, edits text, links issues, adds. Status is never set on the page; change it on GitHub or by commenting to Claude.
- Start button (page): on an item nobody has started. It sends a comment to Claude ("Start the idea thread for roadmap item…"), then sets `phase: "shaping"` and `started_at`, and moves an item in Later to the bottom of Next. The session that answers opens the item's idea thread in the app's project (`skills/start-idea`).
- Idea thread (`skills/start-idea`): sets `issue` when it files the item's `roadmap` parent. When the first build issue is readied or held, it sets `phase: "building"` and moves the item to the bottom of Now. If the idea is dropped it sets `phase: ""`.
- Test button (page): on an item whose `delivery` is `review`. It sends a comment to Claude ("Start the test thread for roadmap item…"), then sets `phase: "testing"`. The session that answers opens the item's test thread in the app's project (`skills/test-feature`).
- Done button (page): beside Test. It sends a comment to Claude ("Done: close roadmap item… as shipped"), then sets `phase: "closing"`. The session that answers closes the parent and marks the item shipped, with no thread (`skills/test-feature`, "Done, with no thread").
- Test thread (`skills/test-feature`): adds what the director raises as new items in Next with `source: "chris"`. When the director says the feature is done, it closes the parent and sets `done: true`, `shipped_at`, `delivery: "shipped"` and `phase: ""`.
- Agreeing an item: it is filed as a `roadmap` issue and `issue` is set.
- Stamping skill (`skills/stamp-roadmap`): publishes the page, writes `meta/config`, seeds one item per open `roadmap` issue in Next, and registers the roadmap.
- Wren hourly sweep, for each registered roadmap:
  - For items with `issue`, set `delivery` and `needs_chris` from the issue's labels; when it ships also set `done: true` and `shipped_at`.
  - An item whose parent has a build issue under way moves to Now with `phase: "building"`.
  - Every item sits in the column its work is in (see `stage`): being built or tested in Now, being shaped or drafted in Next, the rest in Later.
  - A name longer than the short-name rule is shortened, with the old one kept in `was`.
  - An open `roadmap` issue the director opened, with no item, gets one at the bottom of Next with `source: "github"`.
  - An issue closed without shipping moves its item to `Dismissed`.
  - An item the director moved to `Dismissed` whose issue is still open: the sweep closes the issue as not planned, with a one-line comment.
  - An issue reopened since the last sweep moves its item back to the bottom of Next.
  - Every sync ends by setting `meta/config.synced_at`.
- Wren's Sunday programme note: reads each roadmap's latest `runs/` and `critic/` docs and the lessons added that day. It writes nothing here.
- Refresh button: sends a comment to Claude on the page ("Refresh this roadmap from GitHub…"). The session that answers runs the sweep's roadmap sync for this roadmap only and replies in one line.
- A comment sent to Claude on the artefact wakes the app's project, which edits items here.

## Registry

The sweep finds roadmaps through a `roadmaps` map in the orchestrator's state file, never through a repo, so no artefact ids are published:

```json
"roadmaps": {
  "owner/repo": {
    "slug": "artefact slug",
    "url": "artefact link",
    "seen": { "12": { "stage": "Next", "state": "open" } }
  }
}
```

`seen` holds each filed item's `stage` and its issue's `state` from the last sweep. It tells a page dismissal (stage changed to `Dismissed`, issue open) apart from a reopened issue (state changed from closed to open).
