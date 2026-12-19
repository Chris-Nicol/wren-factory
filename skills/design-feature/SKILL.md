---
name: design-feature
description: Mock a new or changed screen for one of the director's factory apps, matching the live app and built from its design system. Use inside define-feature, or for 'mock up…' or 'what would … look like'.
---

# Design feature

Make a mock the director can look at and comment on before anything is built. It should look like the real app, with only the change being proposed added.

## Which design system

The app's repo `CLAUDE.md` names its design system and the styles file it is copied into, usually in a "Design system" section. If it names none, ask the director which, if any, before you mock anything.

## 1. Gather

- Read the design system artifact (list Design System artifacts and open the product's one): its README for the rules, `tokens.json`, and the components it has.
- Read the screen's real code in the repo: the page and components it uses, and the classes from the styles file. The mock reproduces what's there today.
- Use realistic data in the shape of the live data, with invented names. Never put real client names or details in a mock.

## 2. Build

- Create a **Design** artifact named after the feature. Build it from the design system's tokens and component classes.
- Show the screen as it is today, then the proposed version beside it. Add one artboard per state that matters: empty, overdue, missing data, and phone width.
- Mark what changed with a short caption under each artboard, not with arrows or colour on the design.
- Follow the design system's own rules, as its README states them.

## 3. Gaps in the design system

If the change needs something the design system doesn't have (a progress bar, say), add it to the design system first, following its own conventions: tokens, a class with its prefix, a component README and a preview. Then use it in the mock. Tell the director what you added. Note it in the spec, so the build adds the same class to the repo's styles file.

## 4. Iterate

The director comments on the mock. Change the artboards in place; don't make a second artifact. When it's agreed, link it from the Doc or spec.
