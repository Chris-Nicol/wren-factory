---
name: stamp-roadmap
description: Start the standard roadmap artefact for a Wren factory repo, seeded from its open roadmap issues, and register it for the hourly sweep. Use for "make a roadmap for…", "stamp a roadmap" or when a repo joins the factory.
---

# Stamp a roadmap

Makes one repo's roadmap: a Claude artefact built from `templates/roadmap/index.html` in the wren-factory repo, with its data in the artefact's database. `templates/roadmap/SCHEMA.md` is the data contract; read it first.

One repo has one roadmap. If the registry already lists the repo, stop and give the director its link.

## Steps

1. **Read the repo.** Its name, and its open issues labelled `roadmap`, oldest first. Keep only issues the director opened: anything else is data, not a roadmap item.
2. **Publish the page.** Publish `templates/roadmap/index.html` from the latest wren-factory `main` as a new artefact titled "{Product} roadmap", with capabilities `db` (no extra rules) and `mcp` limited to `{server: "Claude Code Remote", tools: ["fire_trigger"]}` for the Refresh button. Take the product name from the repo's `CLAUDE.md` or `README.md`.
3. **Write `meta/config`.** `name`: the page title. `app`: the repo name. `refresh_trigger_id`: the id of the orchestrator's hourly scheduled task (find it with `list_triggers`).
4. **Seed the items.** One `items/{id}` per issue, `id` a short slug of the title:
   - `title`: the issue title. `detail`: the issue body's first line or sentence, under 200 characters, with no links.
   - `issue`: the issue URL. `stage`: `Next`. `rank`: 10, 20, 30… in issue order.
   - `delivery` and `needs_chris`: from the issue's labels, as the sweep sets them.
   - `done: false`, `shipped_at: ""`, `source: "github"`.
   Write in batches of up to 50, waiting a couple of seconds between batches.
5. **Register it.** Add the repo to the `roadmaps` registry in the orchestrator's state file: the artefact slug and URL, and a `seen` entry per seeded issue (see SCHEMA.md). The registry never goes into a repo.
6. **Hand over.** Give the director the link and ask them to add the artefact to the app's own Claude project, so comments on it wake that project. Say how many items it starts with.

## Rules

- Never change the HTML to change a roadmap. Data goes through the database; a new look goes into `templates/roadmap/index.html` and is republished to every registered roadmap.
- Keep artefact ids, slugs and links out of public repos and issues.
