# Release process

## Versioning

NAE follows [Semantic Versioning](https://semver.org/):

| Bump | When |
|---|---|
| MAJOR | Incompatible behaviour change: the approval protocol, precedence, agent roles or names, or removing a managed file |
| MINOR | Compatible features: installer capabilities, new optional integrations, documentation |
| PATCH | Bug fixes. The installed engineering behaviour doesn't change. |

Any change to a payload file needs a CHANGELOG entry that says how it affects behaviour.

## Checklist

1. Every acceptance item below passes.
2. Update `VERSION`, run `python3 scripts/build_payload.py`, and give the CHANGELOG entry
   a date.
3. Copy the previous release's checksums into `compat/vPREV.json`, so upgrades can
   recognise it.
4. Run `python3 scripts/release_check.py`. This must pass outside dev mode, with no
   `COPYRIGHT_HOLDER` or `OWNER` placeholders left.
5. CI is green on macOS, Linux and Windows.
6. Run the manual checklist in [compatibility.md](compatibility.md) on each platform you
   claim.
7. Create an annotated tag, signed if possible: `git tag -a v1.2.0 -m "NAE 1.2.0"`.
8. Build the archives from the tag: `git archive --format=tar.gz --prefix=native-adaptive-engineering-1.2.0/ v1.2.0`
   (and `--format=zip`). Generate `SHA256SUMS`.
9. Publish a GitHub Release. Use the CHANGELOG section as the notes, and attach the
   archives and `SHA256SUMS`.

Steps 7–9 publish the release. They need the maintainer's explicit go-ahead.

## Release acceptance criteria

- The full test suite passes on all three operating systems.
- Upgrading from v1.1 leaves the agents, `ENGINEERING.md` and `SUBAGENT_ROUTING.md`
  byte-identical.
- A repeat install writes nothing.
- Unrelated files are byte-identical after install, upgrade, rollback and uninstall.
- The secret scan is clean.
- No placeholders remain, and provenance and attribution have been reviewed.
- The documented platform claims match what was verified.
