# RTK Output Handling and Precedence

These rules take precedence over conflicting RTK output-handling instructions, including RTK.md. The planning and approval protocol in ENGINEERING.md takes precedence over both.

- Prefer RTK-compressed output for routine terminal operations.
- Treat compressed output as a useful summary, not necessarily an exhaustive record.
- Retrieve uncompressed output with `rtk bypass <cmd>` when exact diagnostics, security evidence, machine-readable output, stack traces, failed tests, or unexpected behavior require it.
- Do not infer successful execution solely from condensed output.
- Verify exit status and relevant execution results.
- Avoid retrieving full output when the compressed output provides sufficient evidence.
- Never sacrifice correctness, security, or verification quality for token savings.
