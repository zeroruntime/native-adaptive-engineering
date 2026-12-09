# Contributing

Thank you for helping improve NAE.

## Ground rules

- **Behaviour changes need a proposal.** Open an issue before you change the approval
  protocol, precedence, agent roles, model or effort allocations, or the git safeguards.
  The tests lock these values, so changing them is deliberate.
- **Standard library only.** The installer must not gain runtime dependencies.
- **Safety first.** The installer touches only paths listed in `payload/payload.json`, plus
  the marked block in `CLAUDE.md` and NAE's own manifest and backups. Do not add writes
  to `settings.json`, hooks or permissions.
- **No personal data.** Do not commit personal configuration, absolute home paths, emails,
  tokens or session files. `tests/test_secrets.py` checks for these.
- **Your own work only.** Contribute only material you have the right to license under
  MIT. Do not paste text or code from projects without a compatible license.

## Development

```sh
python3 -m unittest discover -s tests -v      # full suite, temp directories only
python3 scripts/build_payload.py              # after editing anything in payload/
python3 scripts/release_check.py --dev        # version and placeholder checks
```

Tests must never touch a real Claude configuration. Use the `NAETestCase` helpers in
`tests/helpers.py`.

## Changing payload files

1. Edit the file in `payload/`.
2. Run `python3 scripts/build_payload.py` to refresh the checksums.
3. Keep the previous release's checksums in `compat/`, so upgrades can recognise pristine
   installations (add `compat/vX.Y.Z.json` when you release).
4. Add a CHANGELOG entry.

## Pull requests

Keep each pull request focused. Describe the risk, and how you verified the change on
each platform you tested.
