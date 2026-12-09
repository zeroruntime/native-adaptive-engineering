# Resource management

- Use the least costly capable model and effort for each task; quality and authorization take precedence. Do not delegate just to reduce main context: agents also consume quota.
- Keep outputs focused; when the optional RTK integration is enabled, handle RTK output per RTK_OUTPUT.md.
- Avoid rereading unchanged files and repeated full builds when targeted checks suffice. Run appropriate broader checks before completion.
- Use /usage manually to monitor subscription limits and /context to inspect context use where supported. Do not invent quota readings. If the user reports tight quota, favor bounded work and fewer redundant agents without weakening critical checks.
- Use /compact or a fresh session at natural task boundaries if useful; preserve approval scope and unresolved risks explicitly. Do not assume compacted context retains every detail.
