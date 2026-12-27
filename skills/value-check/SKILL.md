---
name: value-check
description: Run an app's weekly value check, which marks each roadmap item used, unused or unclear two weeks after it ships, from the app's usage data. Use for the app's weekly value check task, "run the value check for…", "did that feature get used" about a shipped roadmap item, and "set up the value check for…".
---

# Value check

Two weeks after something ships, look once at whether it gets used, and note the answer on its roadmap item. It's a light check: specs carry no success criteria, and this never asks for any.

It runs in the app's own Claude project, never in Wren's, as its own weekly job beside the signal agent (`read-signals`). That one asks what the data suggests building next; this one asks whether what was built is used. Everything about one app comes from its repo. Nothing about an app lives here.

## What the app gives you

- **The PostHog map**, named in the usage data section of the repo's `CLAUDE.md`: the project id and region, the plan, the named events, the agent actors, the synced warehouse tables, and the day each source's data starts. With no map, stop and say so in one line.
- **The roadmap**, the artefact the director added to this project. Its data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Write to it only through its database.

## Set up

For "set up the value check for {app}", in that app's Claude project:

1. Check the map exists, the PostHog connector reaches the map's project, and the roadmap opens.
2. Do a dry run (below) and show the director the result.
3. Once they say yes, create one scheduled task named "{Product} value check", Sundays at 15:00 London (`CRON_TZ=Europe/London 0 15 * * 0`) unless the app's `CLAUDE.md` names another time, a fresh session per run, with the PostHog and artefact connectors. Its prompt: "Run the wren-factory value-check skill for {owner}/{repo}." If the task stores no connectors, say so plainly with the remedy the tool gives, and don't report it as set up.
4. Set `value_check: true` in the roadmap's `meta/config`, so Wren knows to expect a run, and tell the director in one line when it first runs.

## The weekly run

1. **List what's due.** Save the roadmap's `items` with `db_list` (`as_file: true`), then run, from this skill's folder:

   ```
   value.py due --repo {owner/repo} --director {director} --items {the saved file}
   ```

   It prints what is `due` with its dates (`from`, `to`), the pieces that shipped (`parts`), whether this is a second look (`again`), and what is still `waiting`. A feature split into child issues counts from its last child's release, not from the day the director closed the parent. Nothing due: skip to step 6.
2. **Check the recording first.** Pass the map's project id on every PostHog call. For each source in the map (app events, agent events, each warehouse table), confirm what exists with `read-data-schema`, and count its rows per London day over the longest window due. A source with no rows at all, or that started less than 7 days before `to`, is **not recording** for that item. Its silence says nothing about any feature. Count `app_days` too: the days the director did anything in the app, from every source that is recording.
3. **Pick what shows use of each item.** Read the item, its issue and the specs of its `parts`, then the map. Choose the one to three events, pages or table writes that happen only when someone uses this feature. Prefer the finishing action (saved, closed, sent) over opening the page. Edits made only in this feature count too, but when the finishing action never happened, the note says so.
   - Count the director's own actions. An agent's writes show the agent ran, not that anyone read the result, so they count only when the item is a tool for agents with no screen. A helper that acts on what the director just typed or asked is the director's use, whatever actor the log gives it.
   - Several log rows written in the same second are one action.
   - Data that a neighbouring feature also writes doesn't count, nor does a backfill, a test or a migration.
   - A change with no action of its own, such as a new font, a tidier layout or plumbing, is not measurable. Don't stretch a page view to fit it.
4. **Count, then mark.** For each item, count the London days with use between `from` and `to`, then let the script decide, so the mark means the same thing every week:

   ```
   value.py mark --days-used {n} --app-days {n} [--used-lately] [--again] [--not-measurable | --not-recording | --no-occasion]
   ```

   `--used-lately`: used in the last 7 days. `--again`: the item was `again` in step 1. `--not-recording`: every source that could show this item is not recording. `--no-occasion`: its moment, such as a month end, hasn't come round since it shipped.
   - **used**: on two or more days, one of them in the last week.
   - **unused**: never, while the app was used on five or more days and its data was being recorded.
   - **unclear**: anything else. It gets one second look two weeks later, then the mark stands.
5. **Note it on the item.** Update only these fields: `value`, `value_note`, `value_checked_at` (today), `value_again_at` (the script's `again_at`) and `value_sources`. The note is one sentence with the number and the dates, such as "Saved on 2 of 2 Sundays, 3 to 17 Jan." An unclear note says what would settle it. `value_sources` links each PostHog query. Write with `ifVersion`; on a conflict, read the item and write once more.
6. **Record the run.** Write `value_checks/{YYYY-MM-DD}` (London date): `ran_at`, `result` (`ok` or `failed`), `note` (one line), and `used`, `unused` and `unclear` (item ids). A run with nothing due still writes it, with the next `due_on` in the note. A failed step, or an item `value.py` couldn't read, is `failed`, naming the step and the error. A source that isn't recording at all goes in the note every week until it does: every later mark depends on it.

The run never messages the director. The roadmap is the report, and Wren's Sunday note says only whether it ran.

## Dry run

For "try the value check on {app}", or before setting it up: do steps 1 to 4, write nothing, and show the result in the chat. Nothing due yet: run `value.py due` with a shorter `--wait`, and say plainly that these are early marks which the real check may change.

## After the mark

Unused is a fact, not a verdict. Don't move, reopen or close the item, file an issue, or suggest removing the feature. The director decides. If they ask why something went unused, answer with `posthog-reports`.

The director can ask for another look at any time: clear the item's `value_again_at` and `value`, and the next run picks it up.

## Rules

- Read only in PostHog. Never save insights, turn on a product or change a setting, and stay inside the plan the map names.
- Counts and dates only. Never quote what the director wrote, or put it in a note: the warehouse tables hold their own words.
- Never touch an item's stage, rank, title or text, and never write to GitHub.
- Nothing about an app, its data or the director goes into the wren-factory repo. A fix to an app's map is a PR to that app's repo.
