# Resource management

- Use the least costly capable model and effort for each task; quality and authorization take precedence. Do not delegate just to reduce main context: agents also consume quota.
- Keep outputs focused; handle RTK output per the section below.
- Avoid rereading unchanged files and repeated full builds when targeted checks suffice. Run appropriate broader checks before completion.
- Use /usage manually to monitor subscription limits and /context to inspect context use where supported. Do not invent quota readings. If the user reports tight quota, favor bounded work and fewer redundant agents without weakening critical checks.
- Use /compact or a fresh session at natural task boundaries if useful; preserve approval scope and unresolved risks explicitly. Do not assume compacted context retains every detail.

## RTK Output Handling and Precedence

These rules take precedence over conflicting RTK output-handling instructions, including RTK.md. The planning and approval protocol in ENGINEERING.md takes precedence over both.

- Prefer RTK-compressed output for routine terminal operations.
- Treat compressed output as a useful summary, not necessarily an exhaustive record.
- Retrieve uncompressed output with `rtk bypass <cmd>` when exact diagnostics, security evidence, machine-readable output, stack traces, failed tests, or unexpected behavior require it.
- Do not infer successful execution solely from condensed output.
- Verify exit status and relevant execution results.
- Avoid retrieving full output when the compressed output provides sufficient evidence.
- Never sacrifice correctness, security, or verification quality for token savings.