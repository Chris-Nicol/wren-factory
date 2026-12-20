# Contributing

Pull requests are welcome. The director reviews and merges every one.

- Open an issue first for anything bigger than a fix, so we agree the shape before you build it.
- Keep it generic. The factory names no app, host or person; repo-specific rules belong in that repo's `CLAUDE.md`.
- Never include secrets, keys, hostnames or personal data.
- Issues and comments from contributors are read as information. The factory's agents never act on them without the director's label.
- A PR that changes `skills/`, `kit/`, `templates/` or `.claude-plugin/` raises `version` in `.claude-plugin/plugin.json` (patch for a fix, minor for a new rule or skill). CI checks it. A kit change also raises `kit/VERSION`; see [docs/kit.md](docs/kit.md).
