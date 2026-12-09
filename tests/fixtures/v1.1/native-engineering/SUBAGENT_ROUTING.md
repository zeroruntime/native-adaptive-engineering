# Adaptive routing

- Main session owns planning and approvals. Typical delegation benefits are specialization, isolation and parallelism.
- Standing authorization: The user authorizes automatic subagent delegation under this policy without requiring a separate request for each agent.
- Delegate only when the expected benefit outweighs the combined costs of agent initialization, context duplication, coordination, reasoning, and integration.
- Before implementation approval, restrict delegation to read-only investigation, analysis, and review.
- Implementation agents may modify files only after explicit approval or when the task qualifies for an existing immediate-execution exception in ENGINEERING.md.
- Prefer direct execution for simple, localized tasks when delegation would introduce unnecessary overhead.
- The main orchestrator retains responsibility for architectural decisions, scope management, integration, and final verification.
- Use code-explorer (Haiku) for bounded discovery; deep-explorer (Sonnet) for cross-module tracing. Prefer existing evidence over repeated scans.
- After approval, use quick-implementer for mechanical edits, implementer for ordinary changes, complex-implementer for difficult approved changes. Escalate after uncertainty or failed attempts rather than repeatedly retrying cheap models.
- Use code-validator for noisy routine checks when isolation helps; direct checks are fine. Use code-reviewer for substantive changes where independent review adds value; critical-reviewer for high-risk changes. Reviewers report findings, not edits.
- Delegate only with explicit objective, authorized scope, owned files, constraints and acceptance criteria. Parallelize independent work only; never allow overlapping writes. Reuse agent context if useful. Keep summaries concise (roughly 300 words, plus essential evidence).
- Prefer at most two repair attempts before reassessing or escalating; stop for material scope changes. Do not recursively spawn agents or duplicate work. Commit/push only when explicitly authorized; main session verifies staged scope and destination first.
