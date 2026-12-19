# Standard roadmap artefact: data contract

Every roadmap is a Claude artefact made from `index.html` in this folder, declaring `db`. Agents (signal agent, Wren sweep, the app project) change it only through the artefact's db, never by editing HTML.

## `meta/config`
- `name`: page title, e.g. "Coaching Hub roadmap"
- `app`: repo name, e.g. "coaching-hub-app"

## `items/{id}` (one doc per item)
| field | meaning |
| --- | --- |
| `title` | Name |
| `detail` | Short description. For a suggestion, the evidence in one or two lines |
| `issue` | GitHub issue URL once filed, else "" |
| `stage` | `Suggested`, `Now`, `Next`, `Later` or `Dismissed` |
| `rank` | Priority; lower is higher. Page renumbers in steps of 10 |
| `delivery` | Read-only mirror of the filed issue's stage label: `idea`, `defining`, `ready`, `building`, `review`, `shipped`. For a roadmap parent split into children, the parent's own label. "" when not filed |
| `needs_chris` | true while the issue has the `needs-chris` label; shown as a pink Needs you flag |
| `done` | true once shipped |
| `shipped_at` | `YYYY-MM-DD` when shipped, else "" |
| `context` | Longer background, shown in the details panel; editable on the page |
| `sources` | Evidence: list of `{label, url?, note?}` |
| `found_at` | `YYYY-MM-DD` a suggestion was found |
| `source` | Who added it: `chris`, `signal`, `wren` |

## Who writes what
- Signal agent: adds items with `stage: "Suggested"`, `source: "signal"`. Never moves or reorders other items.
- Chris (page): promotes, dismisses, drags, edits text, links issues, adds. Status is never set on the page; change it on GitHub or by commenting to Claude.
- Agreeing an item: it is filed as a `roadmap` issue and `issue` is set.
- Wren hourly sweep: for items with `issue`, set `delivery` and `needs_chris` from the issue's labels; when it ships also set `done: true` and `shipped_at`.
- A comment sent to Claude on the artefact wakes the app's project, which edits items here.
