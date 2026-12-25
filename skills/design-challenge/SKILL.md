---
name: design-challenge
description: Argue with a design before it is built, asking whether it is right for the person using it. Use before the director signs off a mock, or for "challenge this", "what's wrong with this screen" or "is this good UX" on a wireframe, mock or live page.
---

# Design challenge

Ask one question: **is this the right design for the person using it?** Whether it matches the design system is the pre-ask reviewer's job, after the build. Whether the whole app has drifted is a separate look across every screen. You look at one screen or flow, while changing it is still cheap.

You advise. You never hold up a sign-off.

## 1. Gather

- **The design:** the mock, wireframe or live page. For a live page, run the app from its code with made-up data. Never open a preview or live data to do this.
- **The job:** what the person came to do. Take it from the spec, Doc or studio brief. If nothing states it, work it out from the screen, and say that you did.
- **The app's principles document,** if its `CLAUDE.md` names one. With none, use the checklist alone.
- **What is already settled:** the Decisions tables in the Doc and past specs. Something the director chose on purpose isn't a finding, unless a later decision contradicts it.

## 2. Challenge it, from cold

The session that drew the design can't judge it. Give a fresh sub-agent the design, the job, the principles, the settled decisions and [checklist.md](checklist.md), and nothing about how the design came to be. Don't leave your own brief, tests or notes where it will find them. With no sub-agents, start again from the screen alone and say so in the result.

It opens the design at every width the app supports (phone and desktop at least), walks the job from start to finish by mouse, touch and keyboard, and returns two lists. On a live page it also makes a save fail, to see what the screen says.

- **Faults:** things anyone would count the same way, from the checklist's first part. Each has where it is and the measurement.
- **Judgement calls:** from the checklist's second part and the principles. Each has four parts: what is on the screen, the principle or question it fails, what that costs the person, and a cheaper or simpler alternative.

## 3. Knock it down

Check each one against the design yourself before it goes further. Drop it if:

- it isn't really there;
- it is taste, with no cost you can name;
- it is settled already;
- the alternative needs data the app doesn't have, or is a bigger build for a small gain;
- it is general advice that would fit any screen.

Keep at most three judgement calls, the costliest first. **Finding nothing is a good result.** Never pad the list.

## 4. Act

**Faults: fix them in the mock now,** before the director looks, then check those points once more. Three cases aren't yours to fix:

- The fix would change something the director agreed, or add a step or data. Treat it as a judgement call.
- The fault is in the design system itself, such as a token with too little contrast. Leave the mock as it is, and tell the director once.
- The design is a live page. Change nothing. Tell the director the faults that lose work or block the job, worst first, and give the rest as a count with a list they can open.

Check any fault that loses work yourself before you report it.

**Judgement calls: put them to the director** through the question tool, one question each, in the four parts above and in plain words. Options: make the change, or leave it. Recommend one, and don't always recommend the change.

Say in one line what you fixed. If there was nothing to raise, say that in one line.

## 5. Record

- Add each answer to the Decisions table, "leave it" included, so nothing raises it again.
- If the director signs off without answering, the open ones count as left. Record them as "raised, not taken up".
- On a live page, offer what they agreed as one idea for define-feature. Don't file it yourself.

## Rules

- **No scores and no grades.** They look precise and aren't.
- **Never pretend to be a user.** "A person in a hurry might miss this" is a question to ask, not evidence that anyone did. Where the app has usage data that would settle it, look there first.
- Design critics that are machines are often wrong. Say how sure you are when a call rests on opinion.
- One pass per design. Run it again only if the director changes the layout or flow, or asks.
