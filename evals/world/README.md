# Potting Shed

A web app one gardener uses to run three allotment plots: what's growing where, what needs watering today, and what was picked.

## What it does today

- **Today** (`/`): the watering tasks due today, one row per crop. Each can be ticked done or skipped.
- **Plots** (`/plots`): the three plots and the crops in each.
- **Settings** (`/settings`): postcode, and the hour the day starts.

There is no other page. Fern is the only user and signs in with a link.

## Ground rules

1. One user. No sharing, no accounts for anyone else.
2. The app never sends anything: no emails, no push, no texts.
3. Works on a phone, one-handed, in the rain. Every target is at least 44px.
4. Every table is private to Fern.

## Data

- `plots`: name, size.
- `crops`: name, plot, sown date, how often it needs water in days.
- `watering_tasks`: crop, due date, `status` (`due`, `done` or `skipped`), `done_at`.
- `rainfall_days`: date and millimetres, filled each night from the weather service for Fern's postcode.
- `settings`: postcode, day start hour.
