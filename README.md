# REA prerequisites (from the DeepSeek + REA setup video)

This repo documents and verifies the **REA (Reverse Engineer Anything)** prerequisites shown in [DeepSeek + REA Cloned Claude Code for FREE](https://youtu.be/QNEjh31zRyg).

REA is the open-source MCP/CLI toolkit (`rea-agents` on npm). The video pairs it with **DeepSeek Harness** and an **OpenRouter** (or DeepSeek) API key so an agent can inspect software and rebuild a local app.

Official docs: [rea.tools get started](https://morluto.github.io/rea/get-started/) · [npm `rea-agents`](https://www.npmjs.com/package/rea-agents) · [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)

## What this environment already has

| Prerequisite | Status | Notes |
| --- | --- | --- |
| Node.js 24 LTS (`fnm`) | Installed | `v24.22.3` (requires `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`) |
| npm | Installed | Ships with Node |
| `rea-agents` CLI | Installed | Global `rea` **7.0.0** |
| REA ↔ Cursor MCP | Configured | `~/.cursor/mcp.json` + skill in `~/.agents/skills/reverse-engineer-anything` |
| REA ↔ DeepSeek Harness | Configured | `~/.dsh/cordis.patch.yml` (`--client dsh`) |
| DeepSeek Harness (`dsh`) | Installed | Global `@deepseek-ai/dsh` — run Web UI with `dsh web` |
| Google Chrome | Installed | Used for website inspection via DevTools |
| curl / unzip | Installed | Needed for Node/fnm and example downloads |

`rea doctor --client cursor` and `rea doctor --client dsh` report **healthy: true**. Optional native engines (Ghidra, IDA, Hopper, JADX) are **not** required for the video’s web / Instagram-style workflow; doctor may still list them as missing.

## Video checklist (8 steps) mapped to commands

1. **Install / open DeepSeek Harness**  
   - Linux (this machine): `dsh web --no-open` then open the printed URL (default `http://127.0.0.1:3080`).  
   - Desktop (macOS/Windows): download from [deepseek.com/harness](https://www.deepseek.com/en/harness/).

2. **Confirm Harness is running** — Web UI or desktop window shows the chat.

3. **Get an API key** — Create a key on [OpenRouter](https://openrouter.ai/keys) (add a little credit) **or** on DeepSeek’s own API. Never paste keys into chat or commit them.

4. **Connect the model in Harness** — Settings → Models → add OpenRouter (or DeepSeek), paste the key, select **DeepSeek** (video used V4.1 Flash via OpenRouter), apply until the status is connected.

5. **Session settings** — New chat, pick the DeepSeek model, high effort, and only use full filesystem access on a machine you trust.

6. **Install / connect REA** — Already done here via:

   ```bash
   npx -y rea-agents@latest setup --client dsh --yes
   # and for Cursor:
   npx -y rea-agents@latest setup --client cursor --yes
   ```

   Restart Harness / reconnect MCP after setup. Verify:

   ```bash
   npx -y rea-agents@latest doctor --client dsh --json
   npx -y rea-agents@latest doctor --client cursor --json
   ```

7. **Paste your build brief** into Harness (the long prompt from the video / community doc). Prefer targets you own or are authorized to study.

8. **Let the agent build** — When finished, open the local URL it reports (often `localhost`).

## Quick verify on this machine

```bash
# Load Node 24 from fnm (new shells)
source ~/.bashrc   # or: eval "$(fnm env)" && fnm use 24

./scripts/verify-prerequisites.sh
```

## Local install (your laptop)

```bash
# 1) Node 24 LTS
curl -fsSL https://fnm.vercel.app/install | bash
# reopen terminal, then:
fnm install 24 && fnm use 24 && fnm default 24

# 2) REA + DeepSeek Harness
npm install --global rea-agents @deepseek-ai/dsh

# 3) Wire REA into your agent
npx -y rea-agents@latest setup --client dsh --yes      # DeepSeek Harness
npx -y rea-agents@latest setup --client cursor --yes   # Cursor

# 4) Check
npx -y rea-agents@latest doctor --client dsh --json
npx -y rea-agents@latest doctor --client cursor --json

# 5) Start Harness Web UI
dsh web
```

Project-level Cursor MCP (optional copy for this repo) lives in `.mcp.json`.

## Analyze one app — what else do you need?

**Already enough for many apps:** Node 24, REA 7, Chrome, Cursor/DeepSeek Harness MCP. You only add an engine when the target type requires it.

| Your app type | Examples | Extra to install? | Ready here? |
| --- | --- | --- | --- |
| JavaScript / Electron / Node app folder or `.asar` | VS Code extensions, Electron apps, local web frontends | **Nothing** — REA alone | Yes |
| Website / web app in a browser | Public pages you are allowed to study | **Chrome** (already installed); open Chrome with remote debugging when REA asks | Yes |
| .NET / packages / WASM (static) | Many managed packages | Usually **nothing** beyond Node/REA | Yes |
| Native binary (`.exe`, `.dll`, ELF, Mach-O) | Desktop C/C++/Rust tools | **One of:** Ghidra 12.2+ + **JDK 25+**, Hopper, or licensed IDA | No — say which provider you want |
| Android APK | `.apk` files | **JADX** headless MCP JAR (+ Java) | No |
| Android on a device | live device | **adb** | No |

### What to send so we can start

1. **Path or URL** of the app (local folder, `.asar`, `.apk`, binary, or site).
2. **What you want explained** (e.g. “what happens on login”, “how export works”, “where settings are saved”).
3. Confirmation you **own it or are authorized** to analyze it.

Then ask your agent (Cursor or DeepSeek Harness):

> Use REA to inspect `/absolute/path/to/app`. Explain the main functionality and control flow with file/line evidence. Summarize loading, success, and error paths.

### Optional analysis engines

| Engine | When you need it | Notes |
| --- | --- | --- |
| Ghidra 12.2+ + JDK 25+ | Native binaries | Free; JDK here is currently 21 — need 25+ for REA’s Ghidra path |
| Hopper | Native (macOS / Linux x86_64) | Commercial; demo limits apply |
| IDA | Native | Needs your existing licensed install + MCP registration |
| JADX headless MCP JAR | Android APKs | Set `REA_JADX_MCP_JAR` after download |

See [REA get-started → Analyze another kind of software](https://morluto.github.io/rea/get-started/).

## Responsible use

Use REA only on software you own or are authorized to analyze. Do not use it to bypass access controls, scrape private accounts, or copy proprietary products for redistribution. REA’s own disclaimer: [morluto/rea DISCLAIMER](https://github.com/morluto/rea/blob/main/DISCLAIMER.md).
