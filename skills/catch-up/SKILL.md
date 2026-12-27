---
name: catch-up
description: Tell the director where things stand, at the scale they asked about: one feature, one app, or everything. Use for "update", "status", "where was I", "how's X going", "what's happening with the planner", "catch me up", in any project.
---

# Catch up

The director leaves and comes back, and wants to know where things stand without opening GitHub. This skill answers at the scale of the question, from the truth: GitHub and the roadmaps, never a thread's memory of them. It reads only.

## 1. What scale

Work it out from where it was asked and what was named. Don't ask unless two readings would give different answers.

| Asked | Scale |
| --- | --- |
| A feature by name or number, or "update" inside that feature's own thread | **Feature** |
| An app by name, or no name at all inside an app's own project | **App** |
| No name, in the orchestrator's project or the director's assistant | **Everything** |

## 2. Feature

Find the `roadmap` parent by title or number, and its roadmap item. Then at most six lines:

- where it is (shaping, building, ready to test, shipped), and since when;
- each build issue under it in one line: its stage, its PR, its checks;
- what waits on the director, with the link that clears it;
- what happens next, and when (the next sweep, the next release).

## 3. App

One line per feature that is in flight, grouped and in this order, each with the director's next move if they have one:

1. **Waiting on you:** questions, held PRs, a release that is due, features ready to test.
2. **Building:** what the crew is on, and anything stuck.
3. **Shaping:** ideas with an open thread, and how long each has been open.
4. **Up next:** the top three unstarted items in Next.

Then one line on the last release: when, and what it shipped. Leave out what is shipped and closed, and everything in Later.

## 4. Everything

Open with the score: "{n} building, {n} waiting on you, {n} stuck." Then one short block per app, as in App but only its "Waiting on you" lines and one line for the rest ("3 building, 2 shaping"). Then the factory's own repo the same way. End with the single most useful thing they could do now, as one line with its link.

In the director's assistant, or any session that can't read the repos, say what you can't see and name the project to ask in. Never fill the gap from memory.

## Rules

- Read, never act. If the answer shows something to clear, offer clear-desk in one line.
- No sweep, no state file writes, no pings to other threads.
- Plain words and links. Stage labels and PR numbers only inside links.
- Asked twice with nothing changed, say "No change since {time}" and the one line that matters.
