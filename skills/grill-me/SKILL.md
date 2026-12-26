---
name: grill-me
description: Interview the director in rounds, each question with a recommended answer, until a plan, feature or decision has nothing left assumed. Use for 'grill me', stress-testing a plan, and inside define-feature.
---

# Grill me

Adapted from Matt Pocock's `grilling` skill (github.com/mattpocock/skills, MIT licence; see `LICENSE.grilling`).

Interview the director until you share one understanding of the plan. Treat it as a **decision tree**: every decision has others hanging off it.

## Rounds

Work in rounds. The **frontier** is every decision whose prerequisites are settled: the questions you can ask now without guessing at answers you haven't heard. Ask the whole frontier in one round. Hold back any question that depends on an answer you don't have yet. Before sending, test each pair: if any option of one question would answer or reshape another, the second waits for the next round.

Each round:

1. Before the first question, check which question tool this session has: AskUserQuestion, ask_user_input_v0, or a decision-card tool such as ask_decision. If one is deferred, load it first (ToolSearch). Every question goes through that tool. Never ask a question in plain text while a question tool exists.
2. Post a one-line summary of the round (how many questions, what they cover), then ask them through the question tool, up to three per call, until the round is done. Put the ones that change the outcome most first. Don't also write the questions out in text.
3. Each question has 2 to 4 short, mutually exclusive options. Put your recommendation first, marked "(Recommended)". Word it so that picking it accepts your recommendation.
4. Every choice includes the smallest option: do nothing, reuse what exists, or defer. Recommend it unless you can name a concrete case the director will hit where it fails. When you recommend more, say what it adds and what breaks without it.
5. Only if you checked and no question tool exists, ask in text, each question with your recommended answer underneath, and say once that no question tool was available.

After each round, recompute the frontier. Settled decisions unlock new questions. Ask the next round.

## Premise

Before the first round, test the ask itself. Raise only the gaps that are really there, first in round one, since the rest hangs off them:

- **A solution posing as a problem:** it names a thing to build, not what goes wrong today. Say what problem you think is behind it, and ask if that's right.
- **No sign it happens:** nobody can say when it last bit. Look for it in the data, issues or files before you ask.
- **Nothing lost by waiting:** ask what happens if it is never done. "Not much" is a good reason to stop, so say so.

A premise the director has already argued through is settled. Don't reopen it.

## Facts are your job

Never ask the director for a fact you can find yourself: in the code, the database, their files, email or the web. Look it up, then ask only about decisions. Show the fact in the question when it matters ("She's done 1 of 9 sessions. Weekly gets her there by 7 Jan.").

## Challenge

If an answer is thin, contradicts an earlier one, or solves a problem nobody has named, say so in the next round. Don't accept an answer just because it was given.

## Done

You're done when the frontier is empty: every branch visited, nothing silently assumed. Sum up the decisions in a short list and ask the director to confirm. Don't act on them until they do.
