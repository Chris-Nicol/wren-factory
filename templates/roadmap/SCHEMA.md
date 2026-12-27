# Standard roadmap artefact: data contract

Every roadmap is a Claude artefact made from `index.html` in this folder, declaring `db`. Agents (signal agent, Wren sweep, the app project) change it only through the artefact's db, never by editing HTML.

## `meta/config`
- `name`: page title, e.g. "Coaching Hub roadmap"
- `app`: repo name, e.g. "coaching-hub-app"
- `refresh_thread`: the comment thread the Refresh button reuses. Set by the page
- `synced_at`: ISO time of the sweep's last sync of this roadmap, shown as "Last synced"
- `lessons_thread`: the comment thread a lesson strike reuses. Set by the page
- `value_check`: true once the app's weekly value check is set up, so Wren expects its runs

## `items/{id}` (one doc per item)
| field | meaning |
| --- | --- |
| `title` | Name |
| `detail` | Short description. For a suggestion, the evidence in one or two lines |
| `issue` | GitHub issue URL once filed, else "" |
| `stage` | `Suggested`, `Now`, `Next`, `Later` or `Dismissed` |
| `rank` | Priority; lower is higher. Page renumbers in steps of 10 |
| `delivery` | Read-only mirror of the filed issue's stage label: `idea`, `defining`, `ready`, `building`, `review`, `shipped`. For a roadmap parent split into children, the parent's own label. "" when not filed |
| `needs_chris` | true while the issue has the repo's question label; shown as a pink Needs you flag |
| `done` | true once shipped |
| `shipped_at` | `YYYY-MM-DD` when shipped, else "" |
| `context` | Longer background, shown in the details panel; editable on the page |
| `sources` | Evidence: list of `{label, url?, note?}` |
| `found_at` | `YYYY-MM-DD` a suggestion was found |
| `source` | Who added it: `chris`, `signal`, `wren`, or `github` for an issue the sweep or the stamping skill picked up |
| `value` | Whether it gets used, from the weekly value check two weeks after it ships: `used`, `unused` or `unclear`. Missing until checked |
| `value_note` | One sentence behind the mark, with the count and dates |
| `value_checked_at` | `YYYY-MM-DD` it was marked |
| `value_again_at` | `YYYY-MM-DD` of an unclear item's one second look, else "" |
| `value_sources` | Evidence for the mark: list of `{label, url?, note?}` |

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

## `value_checks/{YYYY-MM-DD}` (one doc per weekly value check, London date)
| field | meaning |
| --- | --- |
| `ran_at` | ISO time the check finished |
| `result` | `ok` or `failed` |
| `note` | One line: what it marked, when the next item is due, any source that isn't recording, or the failed step and error |
| `used`, `unused`, `unclear` | Ids of the items marked in this run |

## Who writes what
- Signal agent (`skills/read-signals`): adds items with `stage: "Suggested"`, `source: "signal"`, and never moves or reorders other items. Adds and updates unstruck `lessons/`, and writes one `runs/` doc per run.
- Value check (`skills/value-check`): sets the `value` fields of shipped items and writes one `value_checks/` doc per run. It changes nothing else on an item.
- The director (page, lessons): strikes or unstrikes a lesson (`struck`, `struck_at`). Where comments are available the page also asks Claude to apply it now.
- Chris (page): promotes, dismisses, drags, edits text, links issues, adds. Status is never set on the page; change it on GitHub or by commenting to Claude.
- Agreeing an item: it is filed as a `roadmap` issue and `issue` is set.
- Stamping skill (`skills/stamp-roadmap`): publishes the page, writes `meta/config`, seeds one item per open `roadmap` issue in Next, and registers the roadmap.
- Wren hourly sweep, for each registered roadmap:
  - For items with `issue`, set `delivery` and `needs_chris` from the issue's labels; when it ships also set `done: true` and `shipped_at`.
  - An open `roadmap` issue the director opened, with no item, gets one at the bottom of Next with `source: "github"`.
  - An issue closed without shipping moves its item to `Dismissed`.
  - An item the director moved to `Dismissed` whose issue is still open: the sweep closes the issue as not planned, with a one-line comment.
  - An issue reopened since the last sweep moves its item back to the bottom of Next.
  - Every sync ends by setting `meta/config.synced_at`.
- Wren's Sunday programme note: reads each roadmap's latest `runs/` and `value_checks/` docs and the lessons added that day. It writes nothing here.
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
