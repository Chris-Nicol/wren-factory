---
name: design-studio
description: Explore how a new screen or layout could work, as rough wireframes the director picks from, mixes and rejects until one direction is left. Use inside define-feature for a new screen or a changed layout, or for "studio this", "sketch some options" or "how else could this work".
---

# Design studio

A grill with pictures. You show three different ways to solve the problem, the director reacts, and the reactions decide the next round. It ends with one agreed direction, which **design-feature** then draws properly. Nothing here is a mock, and nothing here is built.

Skip it for a small tweak to a screen that keeps its layout: go straight to design-feature.

## 1. Brief

- Read the screen's code, the data it has, and the app's principles document if its `CLAUDE.md` names one. Read the Decisions tables of past specs for the same screen: a direction already turned down there stays out unless something has changed.
- Write down the **job** in one sentence (who is here, and what they came to do) and three or four **tests** a good answer passes, such as "the overdue items are seen without scrolling on a phone". Take both from the grill if there was one. A test says what the person can do, never how the screen does it: "see what can move next in each project", not "a list of next tasks". A test that names the answer makes all three drawings the same.
- Ask the director to agree them, using the rules in **grill-me**: the question tool, a recommendation on each question, and never a fact you could look up.

## 2. The flow, in words

Only if the idea spans more than one screen or dialog. List each place, what the person can do there, and where each action leads. Draw nothing until the director agrees the order. If a step can go, propose that.

## 3. Three bets

Draw three wireframes. Each is a **bet**: a different idea of what matters most on the screen.

- They differ in structure: what comes first, what is grouped, what is hidden, how you move. If two could be described with the same sentence, redraw one.
- One is the smallest change to today's screen that could pass the tests.
- Draft each in its own fresh sub-agent, given only the brief, the tests and one line naming its bet, so no draft copies another. With no sub-agents, write the three one-line bets first and check they differ before you draw.
- **Grey boxes, realistic words.** Greys only, one plain font, no app colours, icons as labelled boxes. Text, amounts and counts are what the app would really hold on a busy day, with invented names. Never real people or real entries.
- Show only data the app stores. If a bet needs more, write "needs new data: …" under it.
- Phone and desktop widths, at real size, for any app that supports both. Draw every place a test depends on: a phone list that opens a second screen needs that screen too.

Put them side by side on one **Design** artifact, with today's screen first if there is one (a screenshot turned grey will do). Under each, three short lines: **Bet**, **Gives up**, and which **tests** it passes or fails. Look at the canvas before you share it.

## 4. React

Send the canvas link, then ask through the question tool: which direction, with your recommendation first and the reason tied to a test. Include "Mix them" and "None of these". Then ask only what the answer leaves open.

The director may comment on the canvas instead. "The header from B with the list from C" is a full answer. If they reject all three, ask what was wrong before drawing again: it is usually the brief.

## 5. Converge

- Redraw one combined direction on the same canvas, above the first three. Keep the old ones: label each `Turned down:` with the reason in one line.
- Show the state most likely to break it, such as empty, overloaded or a week behind.
- Repeat until the director agrees it. If a third round of drawings ends without agreement, say so plainly and suggest a smaller first slice, with your recommendation. It's a flag, not a stop.

## 6. Hand over

- Inside define-feature, link the canvas from the Doc and add to its Decisions table: the direction chosen, why, and what was turned down. Then run design-feature from the agreed wireframe.
- On its own, end with the link, the direction in two sentences, and an offer to take it into define-feature.

## Preferences

The director's reactions show what they like. When a reaction would hold for other screens too ("no hidden menus"), add it to the Decisions table marked "(preference)". Before that, search the repo's specs for the same one. If it is there already, this is the second time: propose one line for the app's principles document, quoting both. Add it only on the director's yes, in its own PR. If the app has no principles document, leave the preference in the Decisions table.

## Rules

- Rough on purpose. If the director comments on colour or spacing, note it for the mock and bring the talk back to structure.
- The wireframes are never ported into the build. Only the mock is.
- Recommend one. A studio that shows options without an opinion has done half the job.
