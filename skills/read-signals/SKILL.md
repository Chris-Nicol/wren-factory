---
name: read-signals
description: Run an app's weekly signal agent: read its PostHog usage data, file well-evidenced findings on its roadmap, run its own lenses (such as an agent learning from the director's edits) and record the run. Use for the app's weekly signals task, "run signals for…", and "set up signals for…".
---

# Read signals

Once a week, each factory app reads its own usage data and says what it suggests. This skill does the parts every app shares. Everything about one app comes from its repo: the Signals section of its `CLAUDE.md` and its PostHog map. Nothing about an app lives here.

It runs in the app's own Claude project, never in Wren's. Wren only checks that it ran.

## What the app gives you

Read the repo's `CLAUDE.md`. Its **Signals** section names:

- **When.** Day and London time of the weekly run.
- **Map.** The PostHog map file (the same one `posthog-reports` reads). It gives the project id, region, plan, named events, agent actors and synced warehouse tables.
- **Watch.** What counts as a finding for this app: which events are its headline moments, which errors matter, which drop-offs are worth a roadmap item.
- **Lenses.** Zero or more app skills, each with a short name, that read the same data for a purpose of their own and return lessons. Each lens says where its output goes and writes that output itself.

With no Signals section, stop and say in one line what's missing. Don't guess from PostHog.

The app's roadmap is the artefact the director added to this project, made by `stamp-roadmap`. Its data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Write to it only through its database.

## Set up

For "set up signals for {app}", in that app's Claude project:

1. Check the Signals section and the map exist, and that the PostHog connector reaches the map's project.
2. Create one scheduled task named "{Product} signals" at the section's day and time (`CRON_TZ=Europe/London`), at least an hour before Wren's Sunday programme note, a fresh session per run, with the PostHog connector, plus any connector a lens needs to write its output. Its prompt: "Run the wren-factory read-signals skill for {owner}/{repo}."
3. If the task stores no connectors, say so plainly with the remedy the tool gives. Don't report it as set up.
4. Tell the director in one line when it first runs.

## The weekly run

The window is the seven days up to the run, in London time. Pass the map's project id on every PostHog call.

1. **Check the data has arrived.** For each map event and table, confirm it exists with `read-data-schema` and count the window's rows. Note where the map and PostHog disagree.
2. **Thin data.** Under 20 events in the window, or under 7 days since the data starts: record the run as `thin`, file nothing and propose no lessons, and write "not enough to go on" with the date the data starts. Still hand each lens its unstruck lessons (step 4, last point), so strikes made since the last run apply. Then record the run.
3. **Findings.** Look for what the section's Watch list names, over the last four weeks. A finding is filed only if it shows in at least 2 of those 4 weeks.
   - File it as a Suggested item (`stage: "Suggested"`, `source: "signal"`, `found_at` today), with a one or two line `detail` that gives the numbers and `sources` that link the PostHog query.
   - At most 3 a week, strongest evidence first. Skip anything an open item already covers.
   - Counts and patterns only. Never quote what the director wrote: the edit log and replays hold their own words.
4. **Lenses.** Run each lens with the window, the map and the lens's existing `lessons/` docs (struck ones included). A lens returns proposed lessons, each with a `key` that stays the same for the same pattern from week to week (it reuses the key of an existing lesson, struck or not, rather than inventing a new one), the `text`, and the weeks and sources behind it. Then for each one:
   - Drop it if it has evidence from fewer than 2 distinct weeks.
   - Drop it if its key matches a struck lesson. Never re-add or rewrite a struck lesson.
   - Otherwise add or update `lessons/{key}`. A lesson already there keeps its `added_at`; add the new weeks to it.
   - Hand the lens every unstruck lesson of its own, so it rewrites its output from that list.
5. **Record the run.** Write `runs/{YYYY-MM-DD}` (London date): `ran_at`, `result` (`ok`, `thin` or `failed`), `note` (one line), `suggested` (items filed), `lessons_added` and `lessons_updated` (keys), and per lens a one-line outcome. A failed step still writes the record, with the step and the error in `note`.

The run never messages the director, and nothing it learns goes on GitHub. Wren's Sunday note reports it.

## A struck lesson

The director strikes a lesson on the roadmap page. The page sets `struck: true` and `struck_at`, and, where it can, sends a comment to Claude asking to apply it now. The session that answers hands that lens its unstruck lessons so it rewrites its output, and replies in the comment thread in one line. Unstriking works the same way. With no comment, the next run applies it.

## Rules

- Read only in PostHog. Never save insights or dashboards, turn on a product or change a setting.
- Stay inside the plan the map names.
- Lesson text describes patterns in how the director works, never other people or their customers.
- Nothing about an app, its data or the director goes into the wren-factory repo. A fix to an app's map or Signals section is a PR to that app's repo.
