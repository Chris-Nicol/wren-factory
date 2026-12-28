---
name: jot
description: Catch a loose idea from the director, in any words, and put it on the right app's roadmap, tidied and merged with what is already there. Use for "jot this down", "add to the roadmap", "idea:", "note for the planner…", or any passing thought about an app that isn't a request to start work.
---

# Jot

Ideas arrive at bad moments, often by voice. This skill makes catching one cost a sentence. It doesn't grill, define or start anything.

The roadmap's data contract is `templates/roadmap/SCHEMA.md` in the wren-factory repo. Write only through the roadmap's database.

## 1. Catch it

1. **Which app.** From their words, or this project's own app. Ask only if two fit.
2. **Duplicate?** Read the roadmap's items, open, shipped and dismissed. If one already covers the idea, add the new angle to that item's `context` and say which item. If it was shipped or dismissed, say so and ask whether this is a new take.
3. **Otherwise add it** to Later, at the bottom: a `title` that is a short name: at most four words and 28 characters, naming the thing itself ("Waiting-for list", "Skill evals"), never a sentence, an instruction or a description, then a one-line `detail` that carries what the name leaves out, their own words kept in `context`, `source: "chris"`. One idea per item: split a message that holds two.
4. Reply in one line: the title, and where it went. A message that held several ideas gets one line each.

Always Later: the columns say where work is, and nobody has started this. If they say it matters soon, put it at the top of Later. Never Next, never Now, never an issue, never Start.

**Challenge the name.** If the director gives a name that breaks the short-name rule, don't store it and don't argue: store your short version, keep theirs in `was`, and show both in the reply ("Added as **Basket reminder email** (you said: send one basket reminder email)"). They can rename it on the page.

## 2. A moment more, if they have one

After the one-line reply, offer once, and only when it would help: "Got a minute? I've two questions and an idea that would sharpen this." Offer when the idea is vague enough that a future Start would have to begin from nothing, or when the app's code or data suggests a better version of it.

- If they say yes: at most three questions, each with a recommended answer, and at most two ideas of your own (a smaller first slice, a neighbouring item it could join). Write what comes out into the item's `context`.
- If they say no, or say nothing, the jot is done. Don't offer again in that conversation.

## Rules

- Never turn a jot into work. If they say "and start it", point at the item's Start button, or run start-idea if this is the app's own project.
- Keep their words. Tidy the title, never the meaning.
- If the roadmap can't be reached from this session, say so, and give the item as text they can paste.
