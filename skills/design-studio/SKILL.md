---
name: design-studio
description: Explore how a new screen, flow or product could work, roughest first, starting from the director's own idea, then the flow, then thumbnails, then three wireframes they pick from, mix and reject until one direction is left. Use inside define-feature for a new screen or a changed layout, or for "studio this", "sketch some options", "how else could this work", "I have an idea in my head" or a photo of the director's own sketch.
---

# Design studio

A grill with pictures. It works down a ladder, roughest first, and each rung is agreed before the next is drawn:

1. **Brief**: the job and its tests.
2. **Their idea**: what the director already has in their head, drawn as theirs.
3. **Flow**: the moments, in order, as a storyboard.
4. **Thumbnails**: many small ideas, pushed further each round.
5. **Three bets**: full wireframes of the directions worth a closer look.
6. **Converge** on one, then **hand over** to **design-feature**, which draws it properly.

Nothing here is a mock, and nothing here is built.

## How far down to start

- **One screen that stands alone**, new or changed, with nothing in the director's head yet: brief, then straight to three bets.
- **A new screen that is part of a flow, a new area, a new product, or an idea the director says they can't get out**: every rung.
- **A small tweak that keeps the layout**: skip the studio and go to design-feature.

Say which in one line. The director can skip a rung or go back to one at any point, and you follow at once:

| They say | You do |
| --- | --- |
| "draw them", "show me the options" | three bets, from whatever is agreed so far |
| "here's my idea", or a photo of a sketch | their idea (step 2), wherever you were |
| "what else?" | another thumbnail round, one level harder |
| "go wilder" | a thumbnail round at the hardest level |
| "more of that one" | draw that thumbnail as a full wireframe, then carry on |
| "back up", "that's not it" | return to the last thing they agreed |
| "that one", "the top of A with B" | converge (step 7) |

**If a styled mock or a prototype already exists** and the talk has turned to its details (a label, a field, a colour), say so and step back: it becomes "today", turned grey, and the studio restarts at the flow. Details are settled last.

## 1. Brief

- Read the screen's code, the data it has, and the app's principles document if its `CLAUDE.md` names one. Read the Decisions tables of past specs for the same screen: a direction already turned down there stays out unless something has changed. A new product has no code: take the brief from the director's words and any research or prototype there is.
- Write down the **job** in one sentence (who is here, and what they came to do) and three or four **tests** a good answer passes, such as "the overdue items are seen without scrolling on a phone". Take both from the grill if there was one. A test says what the person can do, never how the screen does it: "see what can move next in each project", not "a list of next tasks". A test that names the answer makes every drawing the same.
- Ask the director to agree them, using the rules in **grill-me**: the question tool, a recommendation on each question, and never a fact you could look up.

## 2. Their idea, first

Get the director's own picture out before you show one of yours. Once they have seen your drawings they react to those, and theirs is lost.

- Ask one thing: have they a picture of it already? They can say it out loud, however half-formed, or photograph a sketch on paper. "No, show me some" is a full answer: go on.
- **Said aloud.** Draw it exactly as described, as one grey thumbnail labelled `Yours`. Where they left a gap, leave it or mark it `[?]`. Don't fill it with your own idea.
- **A sketch.** Follow [their-sketch.md](their-sketch.md): read it back, ask about what you can't read, then redraw it faithfully.
- Ask "Have I got it right?" and fix it until they say yes. Keep your opinion of it for the thumbnail rounds.

Their idea heads the canvas from here on, and every later row shows it beside yours.

## 3. The flow, as a storyboard

For anything with more than one moment: several screens or dialogs, or one screen the person returns to over days or months.

- List the **moments** in order, each with what brings the person there, what they do, and what they leave with. Include the awkward ones: the first time, the time they nearly don't bother, and coming back after a gap.
- Draw it as one row of small frames, one per moment, a few boxes and a line of words each. Frames show what happens, not how the screen is laid out.
- If a moment can go, or two can merge, propose that. Where the order itself is in doubt, draw two rows and recommend one.
- Draw no screen until the director agrees the moments and their order. Then ask which moment matters most: the thumbnails start there.

## 4. Thumbnails, in rounds

Many small ideas, quickly, so the director compares ideas and not layouts.

- A **thumbnail** is three to five grey boxes, a word or two in each, one piece of realistic content, and its bet in one line above. The biggest box is what matters most.
- A round is **three or four thumbnails side by side**, with `Yours` beside them if there is one. Each makes a different structural bet: who does the work, what it is organised by, what the main object is, where it starts, how much shows at once. If two could be described with the same sentence, redraw one.
- Each round answers one **provocation** from [provocations.md](provocations.md), aimed at the part of the idea nobody has questioned yet. Rounds get harder: **bend** one assumption, then **break** the structure, then go **too far** on purpose. Ideas that go too far rarely win, but they hold the best parts to steal.
- At least one thumbnail a round ignores today's screen entirely. A thumbnail may use data the app doesn't store: write "needs new data: …" under it.
- After each round ask two things: how would they answer the provocation themselves, and what is worth stealing. Draw their answer first in the next round, labelled as theirs.
- Three rounds unless they stop sooner or ask for more. Then ask which ideas, or which parts of several, go forward.

Keep an **idea log** on the canvas: every thumbnail in a line, marked kept, stolen (which part) or turned down, with the director's reason in their own words. Don't tidy their words.

## 5. Three bets

Draw three wireframes. Each is a **bet**: a different idea of what matters most on the screen. After thumbnail rounds, the bets are the ideas pulled forward, and one of them is the director's own if they had one.

- They differ in structure: what comes first, what is grouped, what is hidden, how you move. If two could be described with the same sentence, redraw one.
- One is the smallest change to today's screen that could pass the tests.
- Draft each in its own fresh sub-agent, given only the brief, the tests and one line naming its bet, so no draft copies another. With no sub-agents, write the three one-line bets first and check they differ before you draw.
- **Grey boxes, realistic words.** Greys only, one plain font, no app colours, icons as labelled boxes. Text, amounts and counts are what the app would really hold on a busy day, with invented names. Never real people or real entries.
- Show only data the app stores. If a bet needs more, write "needs new data: …" under it.
- Phone and desktop widths, at real size, for any app that supports both. Draw every place a test depends on: a phone list that opens a second screen needs that screen too.

Put them side by side on the canvas, with today's screen first if there is one (a screenshot turned grey will do). Under each, three short lines: **Bet**, **Gives up**, and which **tests** it passes or fails. Look at the canvas before you share it.

## 6. React

Send the canvas link, then ask through the question tool: which direction, with your recommendation first and the reason tied to a test. Include "Mix them" and "None of these". Then ask only what the answer leaves open.

The director may comment on the canvas instead. "The header from B with the list from C" is a full answer. If they reject all three, ask what was wrong before drawing again: it is usually the brief.

## 7. Converge

- Redraw one combined direction on the same canvas, above the first three, and say under it where each part came from. Keep the old ones: label each `Turned down:` with the reason in one line.
- Show the state most likely to break it, such as empty, overloaded or a week behind.
- Repeat until the director agrees it. If a third round of wireframes ends without agreement, say so plainly and suggest a smaller first slice, with your recommendation. It's a flag, not a stop. Thumbnail rounds don't count towards it.

## 8. Hand over

- Inside define-feature, link the canvas from the Doc and add to its Decisions table: the direction chosen, why, and what was turned down. Then run design-feature from the agreed wireframe.
- On its own, end with the link, the direction in two sentences, and an offer to take it into define-feature.

## The canvas

One **Design** artifact for the whole studio. The newest row goes on top, and nothing is removed: their idea, the storyboard, each thumbnail round, the three bets, the combined direction, and the idea log. Greys throughout.

## Preferences

The director's reactions show what they like. When a reaction would hold for other screens too ("no hidden menus"), add it to the Decisions table marked "(preference)". Before that, search the repo's specs for the same one. If it is there already, this is the second time: propose one line for the app's principles document, quoting both. Add it only on the director's yes, in its own PR. If the app has no principles document, leave the preference in the Decisions table.

## Rules

- Theirs first. The director's idea is drawn before yours, shown beside yours, and never improved while you redraw it.
- Rough on purpose. No app colours, no working controls and no prototype until a direction is agreed. If the director comments on colour, spacing or wording, note it for the mock and bring the talk back to structure.
- Flow before screens, screens before fields.
- A round of safe tweaks has failed. Push harder in the next one.
- The wireframes are never ported into the build. Only the mock is.
- Recommend one. A studio that shows options without an opinion has done half the job.
