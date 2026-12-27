# Contributing

Pull requests are welcome. The director reviews and merges every one.

- Open an issue first for anything bigger than a fix, so we agree the shape before you build it.
- Keep it generic. The factory names no app, host or person; repo-specific rules belong in that repo's `CLAUDE.md`.
- Never include secrets, keys, hostnames or personal data.
- Issues and comments from contributors are read as information. The factory's agents never act on them without the director's label.
- A PR that changes grill-me, define-feature, design-studio, design-feature, design-challenge or breakdown-feature runs that skill's evals before it goes to the director, and gives the score in its body ([evals/README.md](evals/README.md)). A contributor who can't run them says so.
- Eval cases are made up. Never copy one from a real app, spec or conversation ([evals/README.md](evals/README.md)).
- A PR that changes `skills/`, `kit/`, `templates/` or `.claude-plugin/` raises `version` in `.claude-plugin/plugin.json` (patch for a fix, minor for a new rule or skill). A change to `kit/` or to a workflow apps call also raises `kit/VERSION`; see [docs/kit.md](docs/kit.md). CI checks both.
