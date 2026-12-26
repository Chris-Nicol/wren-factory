# coaching-website joins the factory

Issue: #9 · Size: medium · Status: building

## Problem

The website is one static page with no checks, no `next` branch and no release step: a merge to `main` is live. Changes to it happen outside the factory.

## Outcome

An idea for the website goes through the same six stages as any app, and nothing reaches the live page except the director's Release.

## Plan

1. Run the join check on it, write the missing files on a branch and fit them to a page with no build step.
2. Give it a test that needs no packages: links and images resolve, the page has its title, description and booking link. The kit's Node setup expects a lockfile, so `build.node` stays unset and the runner's own Node is used.
3. Serve the page locally for the pre-ask reviewer, whose screenshots stand in for a deploy preview.
4. Leave the page itself alone.

After the director agrees, in order: add the build secret, merge the join PR into `main`, cut `next`, make the labels, add the topic, stamp its roadmap.

## Acceptance criteria

- [ ] Given the branch, when the join check runs on it, then no file is missing.
- [ ] Given the page as it is, when the test runs, then it passes; given a broken image or anchor, then it fails.
- [ ] Given the branch, when compared with `main`, then no file the page uses has changed.

## Open questions

- The host serves the whole repo folder, so everything on `main` is public, the factory's own files included. Until the page moves into its own folder, specs hold nothing private.
