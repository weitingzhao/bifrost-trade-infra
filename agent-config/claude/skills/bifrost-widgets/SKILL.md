---
name: bifrost-widgets
description: The widgets of Bifrost, each a question and the numbers that answer it. Use when asked how any part of Bifrost stands, before looking for the numbers anywhere else.
allowed-tools: Bash(node "${CLAUDE_SKILL_DIR}/agents/catalog.mjs")
---

# The widgets of Bifrost

Find the question in the list, read that widget by the call its line names, and answer with its number and its page. If no
widget answers it, say so before looking elsewhere.

To put in, change or take out a widget, call connect (find it among your tools: it may have another name there) and do as it says.

!`node "${CLAUDE_SKILL_DIR}/agents/catalog.mjs"`
