# Future extensibility (not implemented in v1.2)

This page records design notes only. Each item needs its own approval before work starts.

## Native Claude Code plugin

- A plugin (`.claude-plugin/plugin.json`) can ship `agents/`. Two limits:
  - Plugin agents ignore `permissionMode`.
  - User-level agents with the same name take priority, so plugin agents and an existing
    NAE install would shadow each other.
- A plugin cannot ship always-on `CLAUDE.md` instructions. A plugin-root `CLAUDE.md` is
  not loaded. The instructions would have to become a skill (loaded on demand, which is
  weaker than always-on) or be injected by a `SessionStart` hook. Both change how
  reliably the approval protocol is applied.
- **Likely design:** a hybrid. The plugin carries the agents, and the installer (or a
  documented one-line import) keeps the always-on instructions. Migrating would need a
  step that removes the user-level copies so they don't shadow the plugin.

## Marketplace

A `.claude-plugin/marketplace.json` in this repository could list the plugin. Version
pinning would use the plugin's `version` and a git `ref`/`sha`. This should wait until the
plugin design above is settled.

## NAE CLI

`nae_installer` is already a self-contained package with a `main()` entry point. Adding a
`pyproject.toml` with a `nae` console script would allow `pipx install`, with no change in
behaviour. Automatic updates would stay out of scope.

## Codex and other agents

Keep `payload/` as the agent-neutral source of truth. Add one adapter per target that
translates:

- instruction import syntax (for example, `AGENTS.md` for Codex);
- the subagent definition format and model names;
- config directory discovery.

Each adapter would get its own manifest namespace and tests. Precedence and the approval
protocol must survive translation without weakening.

## Agent file-ownership enforcement

During v1.3.0 implementation the implementer agent edited two test files outside its
assigned list (only to update hard-coded version strings). Handoff "owned files" are
currently advisory. A future release could enforce ownership, for example by having the
orchestrator diff changed paths against the assignment after each delegation and flag
out-of-brief edits. Not planned for v1.3.
