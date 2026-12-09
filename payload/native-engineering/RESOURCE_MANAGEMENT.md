# Resource management

- Prefer the least costly capable executor, model and effort, weighing total expected consumption, complexity, context duplication, coordination, rework, integration risk and quality; quality and authorization take precedence. Do not delegate solely to reduce main-session context. Do not claim savings without evidence.
- Keep outputs focused; when the optional RTK integration is enabled, handle RTK output per RTK_OUTPUT.md.
- Avoid rereading unchanged files and repeated full builds when targeted checks suffice. Run appropriate broader checks before completion.
- Use /usage manually to monitor subscription limits and /context to inspect context use where supported. Do not invent quota readings. If the user reports limited quota, cut nonessential investigation, verbosity, redundant reviews and parallelism while preserving correctness, security, approvals and essential verification. Token budgets are guidelines, not limits.
- Use /compact or a fresh session at natural task boundaries if useful; preserve approval scope and unresolved risks explicitly. Do not assume compacted context retains every detail.
