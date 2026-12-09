# Security policy

## Supported versions

Only the latest minor release gets security fixes.

## Reporting a vulnerability

Report vulnerabilities privately through GitHub's **private vulnerability reporting**: the
repository's Security tab, then "Report a vulnerability". Do not open a public issue.
Include the affected version, your platform, and steps to reproduce.

## Scope

In scope:

- The installer writing outside its managed paths, or following symlinks, junctions or
  reparse points.
- Path traversal through payload, manifest or backup data.
- Loss or corruption of user files, or failures that rollback cannot recover.
- Payload content that weakens Claude Code permissions, or that tells Claude to bypass
  approval or git safeguards.
- Credentials or personal data in the repository or in release archives.

Out of scope:

- How the model behaves while following the instructions. The instructions are guidance,
  not an enforcement boundary.
- RTK and Claude Code themselves. Report those issues to their maintainers.

## Design guarantees

See [docs/security-model.md](docs/security-model.md). In short, NAE:

- never sends data over the network and has no telemetry;
- never collects credentials;
- never needs administrator rights;
- never runs remote scripts;
- never edits `settings.json`, permissions or hooks.
