---
name: join-factory
description: Check whether a repo has everything the Wren factory needs (CLAUDE.md rules, factory.yml, workflows, spec template, labels, next branch, topic, secret), and open one PR with what's missing. Use for "add this repo to the factory", "is this repo set up right" or when a build or release can't start in a repo.
---

# Join the factory

Brings one repo into the factory, or finds what a member lacks. `join.py`, beside this file, does the checking and holds the list of what's needed; `templates/join/` holds the starting files.

## 1. Check

```
{this skill's folder}/join.py check --repo {owner/name}
```

It only reads. It prints what's missing, what it couldn't read, and the branch a join PR goes into. Exit 0 means nothing is missing.

If only setup steps are missing (a label, a branch, the topic), skip to step 4.

## 2. Learn the repo

Before writing anything, find out:

- **What goes live, and how.** Which host serves it, from which branch and folder, and whether a push to another branch or a PR deploys, costs or publishes anything. Look at the checks and comments on past PRs, then ask the director for what GitHub doesn't show. A host that serves the whole repo folder also serves `CLAUDE.md` and the specs: tell the director.
- **What must pass.** The one command that proves a change is good. A repo with no tests gets a first one here, because automerge has nothing to go on without it.
- **What is dangerous.** Its database, sign-in, deploy settings and dependencies, for `gate.protected`.

## 3. One PR

1. Clone the repo and branch from the branch the check named.
2. Write the missing files. Existing files are never overwritten; a `CLAUDE.md` that lacks some rules gets those sections at the end.

   ```
   {this skill's folder}/join.py write --repo {owner/name} --dir {clone} --app "{App name}" \
     --director {director} --needs-label {needs label} --check "{command that must pass}"
   ```

3. Fit them to the repo; the templates are a start. Set up the language in `ci.yml`'s `app` job, add the protected paths to `factory.yml` and the same list to `CLAUDE.md`, and write in anything special about how it deploys. Fix each "still to fix by hand" line.
4. Run the check command. Push the branch, then run `join.py check --repo {owner/name} --ref {branch}`. Only setup steps should be left.
5. Open one PR into the branch the check named. In its body, list the setup steps still to do. The director merges it: it sets the rules.

`gate.self_merge` stays at `small` unless the director says otherwise for this repo.

## 4. Set up what a PR can't

Show the director the steps left, in this order, and run them only once they agree. The check prints the command for each.

1. The `CLAUDE_CODE_OAUTH_TOKEN` secret. Only the director can add it; never ask them to paste it in a chat.
2. Merge the join PR.
3. `next`, cut from the default branch after that merge.
4. The labels.
5. The `wren-factory` topic, last. The sweep watches the repo from then on. If the session can't write topics, the director adds it on the repo's page.
6. Its roadmap: the **stamp-roadmap** skill.

Then run the check once more and give the director its result in one line.

## Rules

- Never create a branch named `next`, a label, a topic or a secret before the director agrees.
- "Can't read" is not "fine". Say which items nobody has confirmed.
- Nothing about one repo goes into this skill or the templates.
