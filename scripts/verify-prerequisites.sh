#!/usr/bin/env bash
# Verify REA video prerequisites on this machine.
set -euo pipefail

ok=0
fail=0

pass() { echo "PASS  $*"; ok=$((ok + 1)); }
fail_() { echo "FAIL  $*"; fail=$((fail + 1)); }
info() { echo "INFO  $*"; }

# Prefer fnm Node 24 when available
if [[ -d "${HOME}/.local/share/fnm" ]]; then
  export PATH="${HOME}/.local/share/fnm:${PATH}"
  # shellcheck disable=SC1091
  eval "$(fnm env --shell bash)" 2>/dev/null || true
  fnm use 24 >/dev/null 2>&1 || true
fi

echo "== REA prerequisites check =="
echo

# Node version
if command -v node >/dev/null 2>&1; then
  NODE_V="$(node -v | sed 's/^v//')"
  MAJOR="${NODE_V%%.*}"
  MINOR="$(echo "$NODE_V" | cut -d. -f2)"
  PATCH="$(echo "$NODE_V" | cut -d. -f3)"
  good=0
  if [[ "$MAJOR" -eq 22 && ( "$MINOR" -gt 23 || ( "$MINOR" -eq 23 && "$PATCH" -ge 4 ) ) ]]; then good=1; fi
  if [[ "$MAJOR" -eq 24 && ( "$MINOR" -gt 22 || ( "$MINOR" -eq 22 && "$PATCH" -ge 1 ) ) ]]; then good=1; fi
  if [[ "$MAJOR" -ge 26 ]]; then good=1; fi
  if [[ "$good" -eq 1 ]]; then
    pass "Node.js v${NODE_V}"
  else
    fail_ "Node.js v${NODE_V} (need ^22.23.4 || ^24.22.1 || >=26.12.1; not 23/25)"
  fi
else
  fail_ "node not found"
fi

if command -v npm >/dev/null 2>&1; then
  pass "npm $(npm -v)"
else
  fail_ "npm not found"
fi

if command -v rea >/dev/null 2>&1; then
  pass "rea $(rea --version 2>/dev/null || echo present)"
else
  fail_ "rea CLI not on PATH (npm install -g rea-agents)"
fi

if command -v dsh >/dev/null 2>&1; then
  pass "dsh $(dsh --version 2>/dev/null || echo present)"
else
  fail_ "dsh not on PATH (npm install -g @deepseek-ai/dsh)"
fi

if command -v google-chrome >/dev/null 2>&1 || command -v chromium >/dev/null 2>&1 || command -v chromium-browser >/dev/null 2>&1; then
  CHROME_BIN="$(command -v google-chrome || command -v chromium || command -v chromium-browser)"
  pass "Chrome/Chromium: $($CHROME_BIN --version 2>/dev/null | head -1)"
else
  fail_ "Chrome/Chromium not found (needed for website analysis)"
fi

for tool in curl unzip; do
  if command -v "$tool" >/dev/null 2>&1; then
    pass "$tool available"
  else
    fail_ "$tool missing"
  fi
done

if [[ -f "${HOME}/.cursor/mcp.json" ]]; then
  if grep -q '"rea"' "${HOME}/.cursor/mcp.json"; then
    pass "Cursor MCP registration (~/.cursor/mcp.json)"
  else
    fail_ "~/.cursor/mcp.json exists but has no rea server"
  fi
else
  fail_ "Cursor MCP missing — run: npx -y rea-agents@latest setup --client cursor --yes"
fi

if [[ -f "${HOME}/.dsh/cordis.patch.yml" ]]; then
  if grep -q 'rea-mcp' "${HOME}/.dsh/cordis.patch.yml"; then
    pass "DeepSeek Harness REA patch (~/.dsh/cordis.patch.yml)"
  else
    fail_ "~/.dsh/cordis.patch.yml missing rea-mcp entry"
  fi
else
  fail_ "DSH patch missing — run: npx -y rea-agents@latest setup --client dsh --yes"
fi

if [[ -f "${HOME}/.agents/skills/reverse-engineer-anything/SKILL.md" ]]; then
  pass "REA skill installed"
else
  fail_ "REA skill missing"
fi

# doctor (read-only)
if command -v npx >/dev/null 2>&1; then
  for client in cursor dsh; do
    OUT="$(npx -y rea-agents@latest doctor --client "$client" --json 2>/dev/null || true)"
    if echo "$OUT" | grep -q '"healthy"[[:space:]]*:[[:space:]]*true'; then
      pass "rea doctor --client ${client} → healthy"
    else
      fail_ "rea doctor --client ${client} not healthy"
      info "raw: $(echo "$OUT" | head -c 400)"
    fi
  done
fi

# Smoke: JS analyze official notes example if download works
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
EXAMPLE_URL="https://rea.tools/examples/notes-example.zip"
if curl -fsSL "$EXAMPLE_URL" -o "$TMP/notes.zip" 2>/dev/null; then
  unzip -q "$TMP/notes.zip" -d "$TMP/notes"
  APP_DIR="$(find "$TMP/notes" -maxdepth 3 -type d -name 'notes-example' 2>/dev/null | head -1)"
  if [[ -z "$APP_DIR" ]]; then
    APP_DIR="$(find "$TMP/notes" -maxdepth 2 -type d | tail -1)"
  fi
  if [[ -n "$APP_DIR" ]] && command -v rea >/dev/null 2>&1; then
    if rea analyze-javascript-application "$APP_DIR" --semantic-analysis structure-only --json >/dev/null 2>&1; then
      pass "REA JS smoke test on notes-example"
    else
      fail_ "REA JS smoke test failed on $APP_DIR"
    fi
  else
    info "Skipped JS smoke (could not locate notes-example folder)"
  fi
else
  info "Skipped notes-example download (network or URL)"
fi

echo
echo "Summary: ${ok} passed, ${fail} failed"
if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
