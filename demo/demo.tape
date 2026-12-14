# The README demo: one request followed through every component of the stack.
# Regenerate with `make demo` (needs vhs, uv). CI regenerates it on every release.
Output assets/demo.gif

Require uv

Set Shell "bash"
Set FontSize 14
Set Width 1200
Set Height 540
Set Padding 18
Set Theme "GitHub Dark"
Set TypingSpeed 35ms

Hide
Type "export NO_COLOR=1 UV_NO_PROGRESS=1 STACK_LOG_LEVEL=warning; scripts/run_stubs.sh > /tmp/stubs.log 2>&1 & sleep 6; clear" Enter
Sleep 7s
Show

Type "# Shootout, Ledger (MCP), Gatekeeper, Tape running as contract stubs" Enter
Sleep 600ms
Type "uv run -q stack tour --no-traces" Enter
Sleep 7s

Hide
Type "kill %1" Enter
