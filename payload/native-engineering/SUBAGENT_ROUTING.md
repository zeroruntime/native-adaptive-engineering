# Adaptive routing

- Main session owns planning, approvals, architecture, scope, integration and final verification.
- Standing authorization: The user authorizes automatic subagent delegation under this policy without requiring a separate request for each agent.
- Before implementation approval, restrict delegation to read-only investigation, analysis, and review. Implementation agents may modify files only after explicit approval or under an immediate-execution exception in ENGINEERING.md.

## Executor selection
- For substantial (multi-file or behavioral) implementation within the Sonnet-configured agents' capability, delegation is the default unless a concrete technical, quality or efficiency reason, including handoff cost exceeding benefit, justifies direct execution. Existing main-session context alone is not such a reason; transfer it in a handoff.
- Execute directly for trivial or single-location edits, quick answers and short checks, when the handoff would exceed the change, or for architecture-coupled or security-sensitive work needing main-session judgment. Delegation is never mandatory.
- Discovery: code-explorer (Haiku) for bounded search; deep-explorer (Sonnet) for cross-module tracing. Reuse evidence.
- Implementation (after approval): quick-implementer for mechanical edits; implementer for ordinary changes and features; complex-implementer (Opus) only for genuinely complex, high-risk or tightly coupled work.
- Verification: code-validator (Haiku) for noisy routine checks; short checks may run directly. code-reviewer for substantive changes; critical-reviewer for high-risk or security-sensitive changes. Reviewers report findings, not edits. commit-pusher only for explicitly authorized commits or pushes.

## Handoffs and reports
- Handoffs are compact packets: objective, approved scope, owned files, relevant decisions and dependencies, constraints and prohibited changes, acceptance criteria, verification. Reference files and symbols instead of copying; no whole conversations or repeated global instructions. Scale to complexity (about 100-200 tokens simple, 200-500 standard, 500-1,000 complex) but never omit authorization, security, architecture or acceptance constraints.
- Prefer one cohesive package per coherent change over fragmentation. Parallelize only independent packages with non-overlapping writes. Reuse agent context when useful. No recursive spawning, duplicated work, or agents just to write summaries or handoffs.
- Agents return conclusions, changed files, essential evidence, verification and blockers: compact pass/fail for routine success, full detail for important failures, security findings and unresolved risks. No restated assignment or narrative.

## Plans and accountability
- Implementation plans name the executor for each substantial package; these are commitments, not mandates. Report meaningful executor changes with reasons, promptly when significant and in the final summary; never silently abandon the approved delegation strategy. Re-approval is needed only if scope, architecture, risk or another approved constraint materially changes.
- For substantial tasks only, fold into the completion report (about 100-250 tokens; omit irrelevant fields): package count, delegated versus direct, agents invoked, configured versus observed models (state when not observable), reasons for significant direct execution, deviations, verification, limitations. Counts describe; they are not targets. Never invent token counts, savings, model usage or compliance evidence.
- Escalate to a more capable agent after uncertainty or failure rather than retrying a cheaper one; prefer at most two repair attempts before reassessing. Stop for material scope changes. Commit/push only when explicitly authorized; main session verifies staged scope and destination first.
