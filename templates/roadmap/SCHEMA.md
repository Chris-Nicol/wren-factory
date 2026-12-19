# Standard roadmap artefact: data contract

Every roadmap is a Claude artefact made from `index.html` in this folder, declaring `db`. Agents (signal agent, Wren sweep, the app project) change it only through the artefact's db, never by editing HTML.

## `meta/config`
- `name`: page title, e.g. "Coaching Hub roadmap"
- `app`: repo name, e.g. "coaching-hub-app"
- `refresh_trigger_id`: the scheduled task the page's Refresh button fires (the sweep). Set by the stamping skill; private, so it lives only in the db
- `synced_at`: ISO time of the sweep's last sync of this roadmap, shown as "Last synced"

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
| `source` | Who added it: `chris`, `signal`, `wren`, or `github` for an issue the sweep or the stamping skill picked up |

## Who writes what
- Signal agent: adds items with `stage: "Suggested"`, `source: "signal"`. Never moves or reorders other items.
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
- Refresh button: fires `refresh_trigger_id` through the viewer's Claude Code Remote connector (`fire_trigger` only), so a sync runs now instead of on the hour.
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
