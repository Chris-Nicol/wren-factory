# Potting Shed: rules for building

Read `README.md` first. Its ground rules hold for every change.

## How work flows

1. **Idea.** Fern raises an issue. Label `stage: idea`.
2. **Defining.** The define loop writes a spec in `docs/specs/{issue}-{slug}.md` from `docs/specs/_template.md`. Label `stage: defining`. A `roadmap` issue is a parent: it is split into build issues, and only those get `stage: ready`.
3. **Ready.** Fern agrees the spec. Label `stage: ready`, plus one size label: `small`, none for medium, or `big`. Adding `stage: ready` starts the build workflow, which branches from `next`.
4. **Building.** Label `stage: building`.
5. **Review.** A PR into `next` that closes the issue. Label `stage: review`.
6. **Shipped.** Fern runs the Release workflow. It applies migrations and fast-forwards `main` to `next`. Label `stage: shipped`.

`needs-fern` is a flag, not a stage: the work waits on Fern's answer.

## Branches

- Never push to `main` or `next`. Every change goes through a PR into `next`.
- Deploy previews use the **live** database, so a preview must never depend on a migration that hasn't been released.

## What counts as small

All of these: at most 5 files and 300 lines, tests included; no new table; nothing under `supabase/` or `.github/`, and not `package.json` or `CLAUDE.md`. `big` is a new page, a new area, or over 1,000 lines or 20 files.

## Same PR

A change to `supabase/functions/` updates `docs/API.md` in the same PR.

## Design system

The design system is `docs/design-system/` in this repo. `src/index.css` is the styles file copied from it. A screen uses its tokens and classes and never a new hex.

## Tests

- App: `npm test`. Logic that decides what a screen shows lives in `src/lib/` and is tested there.
- Database: pgTAP in `supabase/tests/`. Every new table gets a policy test.
