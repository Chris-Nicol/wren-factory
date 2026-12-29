---
name: posthog-reports
description: Answer the director's plain question about how one of their factory apps is used, from its PostHog project through the PostHog connector, and save it as an insight or dashboard when asked. Use for "how often do I…", "did anyone…", "show me a funnel of…", "keep that chart", or any usage question about an app.
---

# PostHog reports

The director asks a question in plain words. You answer it from the app's PostHog data, with numbers, so they never open PostHog. Everything specific to an app comes from its PostHog map; nothing about an app lives here.

## Find the map

1. Match the question to a factory repo (define-feature, "Which repo"). Ask only if two fit or none does.
2. Read the repo's `CLAUDE.md`. Its usage data section names the map file. Read the map: the PostHog project id and region, the plan, the named events and their properties, the agent actors, the synced warehouse tables and their columns, and what replays and autocapture cover.
3. With no map, say so in one line and offer to write one. Don't guess events from PostHog's own lists and present them as the app's.
4. Pass the map's project id on every PostHog call, so a chat about one app never reads another's project.

The map is the truth for meaning. PostHog is the truth for what has arrived. When they disagree (an event in the map that PostHog has never seen, or the reverse), say so in the answer.

## Answer a question

1. Load PostHog's own skills first, as the connector tells you, then confirm each event and property you need with `read-data-schema` before you query it.
2. Pick the native query that fits (trends, funnel, retention, stickiness, paths, lifecycle). Use SQL only for the warehouse tables or what the native queries can't express, such as a join between events and the edit log.
3. Reuse before you build: look for a saved insight or dashboard that already answers it and run that.
4. Reply in this shape:
   - The answer, with the number, in one or two sentences.
   - One line of read: what it suggests, or "too early to say".
   - What it measured: the events or table, the date range in the app's time zone, and any filter.
   - A link to the query in PostHog.
5. Keep what the director wrote out of the reply unless they asked for it. The edit log's row copies and any replay hold their own words: count and link them, don't quote them back by default.

## Thin data

Never draw a trend from a handful of rows. Below 20 events, or fewer than 7 days of data, give the raw count and say "not enough to go on yet", with the date the data starts. Say when a number could be a test, a backfill or a merged edit (the map says how edits are merged) rather than real use.

## Save only when asked

Run queries without saving them. When the director says "keep it", "save that" or "put it on a dashboard":

- Save it as a named insight, titled with their question, in the PostHog folder the map names.
- Add it to an existing dashboard that fits before making a new one. A new dashboard gets a one-line description of what it is for.
- Reply with the link.

Never delete or change an insight or dashboard the director didn't ask about.

## Stay inside the plan

The map says the app's plan. On the free plan, use only what it includes. If a question needs a paid feature, or a query would eat a large share of the monthly allowance, say so in one line with the nearest free answer. Never turn on a paid product, raise a billing limit or change project settings.

## Session replays

Find and link replays that match a question ("sessions where I rage-clicked on the daily review"). Don't summarise or describe what a replay shows. Replays are masked, and the link is enough.

## The weekly line

When the orchestrator asks for an app's weekly line for the Sunday programme note, give one sentence of counts for the past seven days from the map's headline events, with the thin-data rule applied. Nothing is saved.

## Rules

- Read only, except the saves above.
- Nothing about an app, its data or the director goes into this repo. Fixes to an app's map go in a PR to that app's repo.
