# Optional RTK integration

[RTK](https://github.com/rtk-ai/rtk) is a separate, third-party tool that compresses
terminal output for coding agents. NAE does not bundle, install or configure RTK, and
works fully without it.

## What NAE adds when the integration is on

Only `native-engineering/RTK_OUTPUT.md`, which is imported from the NAE block in
`CLAUDE.md`. It explains when compressed output is enough. It also sets the precedence:
NAE's RTK rules override `RTK.md`, and NAE's planning and approval protocol overrides
both.

When the integration is off, the file is not installed and nothing imports it.

## What NAE never touches

- RTK itself, `RTK.md`, and the `@RTK.md` line in `CLAUDE.md`. RTK writes these.
- Hooks in `settings.json`, such as `rtk hook claude`.

## Enabling and disabling

| Command | Effect |
|---|---|
| `install.py install --rtk auto` | Default. Keeps your previous choice. On a first install, turns the integration on if `CLAUDE.md` imports `@RTK.md`. |
| `install.py install --rtk on` | Turn the integration on |
| `install.py install --rtk off` | Turn it off. `RTK_OUTPUT.md` is removed if unmodified. |

`install.py status` shows:

- whether `rtk` is on your PATH;
- whether `CLAUDE.md` imports `@RTK.md` and whether `RTK.md` exists;
- the RTK hooks found in `settings.json`, read-only, with a warning about duplicates.

## Setting up RTK safely

Follow RTK's own documentation. The usual steps:

1. Install RTK from a trusted source, such as its Homebrew tap or official releases.
   Check `rtk --version`.
2. Back up `settings.json` yourself, then run `rtk init --global`.
3. Open `settings.json` and confirm there is exactly one `rtk hook` entry and that your
   other hooks are unchanged. `install.py status` reports duplicates.
4. Run `python3 install.py install --rtk on`, or re-run with `auto`.
5. Restart Claude Code.

To remove RTK, follow RTK's documentation, then run `install.py install --rtk off`.
