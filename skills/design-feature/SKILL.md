---
name: design-feature
description: Mock a new or changed screen for one of the director's factory apps, matching the live app and built from its design system. Use inside define-feature, or for 'mock up…' or 'what would … look like'.
---

# Design feature

Make a mock the director can look at and comment on before anything is built. It should look like the real app, with only the change being proposed added. Once agreed, the build ports its markup, so anything in the mock that differs from the real app becomes a difference at go-live.

## Which design system

The app's repo `CLAUDE.md` names its design system and the styles file it is copied into, usually in a "Design system" section. If it names none, ask the director which, if any, before you mock anything.

## 1. Gather

- If **design-studio** agreed a direction, start from its wireframe and brief. Keep its structure; you add the app's real look, data and states. If the real app makes that structure impossible, ask rather than quietly changing it.
- Read the design system artifact (list Design System artifacts and open the product's one): its README for the rules, `tokens.json`, and the components it has.
- Read the screen's real code in the repo: the page and components it uses, and the classes from the styles file. The mock reproduces what's there today.
- Read how the app really renders: its styles file and anything it imports, how its fonts load, and its root font size or any scale. The mock uses the same, at the same scale. Check the fonts really load in the app; if they don't, say so, because the mock would show something the app never has.
- Read the app's data model (types, schema, the queries the screen makes). The mock shows only fields the app stores, in the shapes it stores them: no extra options, statuses or timelines it has no data for.
- Use realistic data in the shape of the live data, with invented names. Never put real client names or details in a mock.

## 2. Build

- Create a **Design** artifact named after the feature. Build it from the app's own styles file (copied in whole) and the design system's tokens and component classes, with the app's fonts loaded the same way the app loads them.
- Draw at the app's real size: 1 CSS pixel in the mock is 1 CSS pixel in the app. Size each artboard to a real viewport width the app supports (for example 1280 and 390).
- Show the screen as it is today, then the proposed version beside it. Add one artboard per state that matters: empty, overdue, missing data, and phone width.
- Mark what changed with a short caption under each artboard, not with arrows or colour on the design.
- Follow the design system's own rules, as its README states them.
- Harden it: wherever the screen shows text or data, include in a state artboard the longest realistic value (it wraps or truncates, never overflows), the loading state, and the error state when its data can't load. Draw these from the design system, not invented.

## 3. New data

If the proposed version needs data the app doesn't store yet (a new field, status or option), don't draw it as if it exists. List it under "New data" in the Doc and the spec, so the build adds it or the director drops it.

## 4. Gaps in the design system

If the change needs something the design system doesn't have (a progress bar, say), add it to the design system first, following its own conventions: tokens, a class with its prefix, a component README and a preview. Then use it in the mock. Tell the director what you added. Note it in the spec, so the build adds the same class to the repo's styles file.

## 5. Iterate

Before you ask the director to sign the mock off, run the **design-challenge** skill on it. It has clear faults fixed first and brings the director at most three judgement calls. It advises: if they sign off without answering, carry on.

The director comments on the mock. Change the artboards in place; don't make a second artifact. When it's agreed, link it from the Doc or spec, and propose the five to eight points that must match (layout, components, states, copy) for define-feature to write as "(mock)" acceptance criteria. Leave pixel-level detail out of them.

## 6. Save the mock file

When the director agrees the mock, save it for the build as `docs/specs/{issue}-{slug}.mock.html`, beside the spec, in the same PR (define-feature does this at Ready). It is a standalone page: the agreed artboards only, with the styles and font links inlined, no scripts beyond the block below. It follows the kit's mock file contract (`docs/kit.md` in the wren-factory repo, "Mock check"):

- One `<script type="application/json" id="wren-mock">` block: `route`, the screen's path in the app (such as `/week`), and `fixture`, every row the artboards show, in the shape the app stores it (table or query name to rows). The build loop writes its tests from the same rows.
- Each agreed artboard is an element with `data-artboard` (lowercase name, such as `desktop` or `phone`) and `data-width` (its viewport width in px). Add `data-route` if it opens another path. Leave the "today" artboards out.

Open the file in a browser before committing and check each artboard looks exactly like the agreed artifact.
