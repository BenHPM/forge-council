---
name: forgecouncil-live-render-terminal-crash
description: Progress display crashed every interactive discuss — Rich 14.3.3 stopped auto-calling callable renderables; NUL isatty=True enables terminal-path repro in smoke tests
metadata: 
  node_type: memory
  type: project
  originSessionId: 82dd88cf-7452-46ed-8e0f-6f10e4a57888
  modified: 2026-08-03T16:09:39.235Z
---

During the 2026-08 release smoke test (after the F1–F10 sweep), a hidden crash surfaced: **every `forge-council discuss` in a real TTY raised `NotRenderableError: Unable to render <bound method ProgressDisplay._render>`** and exited before the discussion started. Three stacked pre-existing defects in the Live progress display, all invisible to piped-stdout CI:

1. **Rich 14.3.3 broke `Live(progress._render, ...)`.** Rich's `Live.get_renderable()` used to auto-call callables passed as the positional `renderable`; 14.3.3 returns `self._renderable` as-is (only the `get_renderable=` keyword is invoked). So the LiveRender held the uncalled bound method → every frame render raised NotRenderableError. Fix: `Live(get_renderable=progress._render, ...)` (cli.py discuss()).
2. **`len(self.session_rounds)` on an int counter** → TypeError during the `member_call` phase.
3. **`Text.assemble()` fed `Text`/`Spinner` renderables** (only accepts `(text, style)` tuples/str). Rebuilt `_render()` with `Table.grid`.

**Why the tests never caught it:** Rich only renders Live frames when the console is a terminal. Pytest's piped stdout → `is_terminal=False` → Live stays quiet. **On Windows Git Bash, `stdout=/dev/null` reports `isatty()=True`** (NUL is a character device), so `redirect >/dev/null` exercises the terminal path — that's how the smoke reproduced it.

**How to apply:**
- To verify terminal-only rendering paths on Windows, run the CLI with `> /dev/null` (Git Bash maps it to NUL → is_terminal=True), or use `Console(force_terminal=True)` in tests.
- Regression tests live in `tests/test_smoke_cli.py`: `test_progress_display_renders_all_phases`, `test_live_spinner_accepts_callable_renderable`.
- When upgrading Rich, re-check `Live`/`Progress` callable semantics — behavior changed at 14.x.

Committed as `8698453`. Related: [[forgecouncil-call-seam-gap]] (reliability seams), [[forgecouncil-review-actions-2026-08]] (release state).
