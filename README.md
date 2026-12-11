# huf-app-builder

An AI coding agent skill that helps you build apps on top of HUF. Works with
Claude Code, Codex, Cursor, OpenCode, Kimi, or any agent CLI that can read a
file, run shell commands, and write files — it's not tied to one tool.

## What is this skill?

It's a set of plain-language instructions (`SKILL.md`, plus some templates)
that turns "I want to build an app on HUF" into a working scaffold. Instead
of you figuring out the manifest format, the seed file layout, or the API
auth headers from scratch, the agent asks a few questions, shows you a plan,
and then writes the files.

## Source of truth

The source of this skill is the Huf repo, at `skills/huf-app-builder/`. Edit
it there, not here. The skill describes Huf's APIs, so skill and API changes
land in one Huf commit.

This repo is a mirror. The files in it (`SKILL.md`, `references/`,
`templates/`, and the two validators under `scripts/`) are copied from Huf by:

```bash
bash scripts/sync_from_huf.sh /path/to/huf
```

The file `.huf-source` records the Huf commit the mirror was synced from. CI
fails if it is not a 40-character hex SHA. `install.sh` is unchanged, and
installs from this repo as before. Frappe v16.64.0 and later also serve the
bundle from a Huf site's installed app as `skill://huf/huf-app-builder/SKILL.md`
(v16.63 and earlier serve tools only).

## Using it with your agent

Claude Code, Codex CLI, Cursor, and Kimi Code all natively load skills the
same way: a directory containing `SKILL.md` with YAML frontmatter, placed in
that tool's skills root. OpenCode also auto-scans some of those same roots.

Run `./install.sh` from this directory — it symlinks this repo into every
skills root it finds on your machine (skipping any tool you don't have
installed):

```bash
./install.sh
```

The skill installs under the name in its `SKILL.md` frontmatter, so the links
are `~/.claude/skills/huf-app-builder` and so on, whatever this checkout is
called. If you installed an earlier version, which linked this repo as
`huf_app_skill`, re-running `./install.sh` removes that old link and creates the
new one. A real directory under the old name is never touched.

File install stays the default. MCP-served copies of this skill from a HUF site
are a planned alternative (FU1); until they exist, use `install.sh` or copy the
directory as described below.

| Harness | Skills root |
|---|---|
| Claude Code | `~/.claude/skills/` (or `.claude/skills/` in a project) |
| Codex CLI | `~/.codex/skills/` (or `~/.agents/skills/`) |
| Cursor | `~/.cursor/skills/` (or `.cursor/skills/` in a project) |
| Kimi Code | `~/.kimi-code/skills/`, or `extra_skill_dirs` in `config.toml` |
| OpenCode | auto-scans `~/.claude/skills/` and `~/.agents/skills/`; also `.opencode/skills/` or `skills.paths` in `opencode.json` |

No native skill loader for your tool? Copy the whole directory (not just
`SKILL.md` — it needs `templates/` and `references/` alongside it) into your project and point
the agent at `SKILL.md`, or paste its contents in as a prompt.

It doesn't run any magic — it just knows the HUF app patterns cold and
follows them consistently.

## What is a HUF app?

HUF is an AI agent platform. A "HUF app" is any agent-powered app that plugs
into it. There are two ways to build one:

1. **Inside HUF** — you seed an Agent (with a prompt, knowledge, tools)
   directly into a HUF/Frappe bench. It shows up as a tile in HUF and users
   open it like any other app in the platform.
2. **Outside HUF** — your own app (a website, a Slack bot, a script,
   whatever) that talks to HUF over its REST API using an API key. HUF is
   just a backend you call.

## Who can use it

Anyone using an AI coding agent against a HUF/Frappe workspace — internal
developers building agent features, or anyone integrating an external
service with HUF's API. You don't need to know the HUF app internals
beforehand; the skill exists so you don't have to.

## How to use it

1. Install it (`./install.sh`, or see the table above).
2. Tell your agent what you want to build, e.g. "build a HUF app that
   summarizes support tickets."
3. It will ask:
   - What's the app for, and who uses it?
   - Does it need its own UI, or is it agent-only?
   - Does it need to be *launched from* HUF, or does it just need to
     *call* HUF? (this decides inside vs. outside)
   - Is this for your own use, or are you shipping it as an app for other
     people to install? (this changes how the prompt and knowledge get
     written — see below)
   - What real material (files, URLs, existing docs) should the agent be
     grounded in, if any?
4. It shows you a concrete plan — what gets created, which files, which
   API scopes, and a draft of the actual system prompt — and waits for your
   go-ahead.
5. It scaffolds the files with real content: the finished system prompt,
   and knowledge sources seeded from the material you actually gave it (or
   no knowledge seed at all if you said you'd add your own later — it won't
   make up knowledge content). For an inside-HUF app, it also checks the files sync
   correctly. For an outside-HUF app, it never touches your secret key — you
   copy that yourself from HUF's Developer Settings.

### Personal vs. shipped apps

If you say the app is **for yourself**, the prompt and knowledge can
reference your own team, tools, and data directly.

If you say you're **shipping it to others**, the skill writes the prompt as
generic install instructions (not "you, the builder") and refuses to seed
your own private docs or credentials into it — an app meant for someone
else's site should only ship with material that's safe to hand them.

### Beyond chat: vision, voice, memory, and more

An Agent isn't just a prompt. The skill also asks whether yours needs
document/vision upload, OCR, image generation, voice (STT/TTS), a custom
context/summarization strategy, reasoning control, prompt caching, memory,
or code execution/SSH tools — and sets only the fields each one needs. Full
index: [`templates/target1/AGENT_CONFIG_REFERENCE.md`](templates/target1/AGENT_CONFIG_REFERENCE.md).

### Connecting to other apps (CRM, ERPNext, HR, ...)

If the agent needs to read or write data in another installed app, the skill
discovers the real installed apps and DocTypes on your site first (`bench
list-apps`, then each DocType's live meta) instead of guessing field names
from general ERPNext/CRM knowledge — schemas vary by version and
customization.

## Capabilities

Beyond a chat agent, the skill asks which HUF capabilities your app uses:
gateways/messaging channels (WhatsApp, Telegram, Slack, Email), the decision
runtime (JEV), skills, data tables, knowledge, flows, approvals, and the
external API. For each one it reads the matching reference in
[`references/`](references/):

- [`gateways-and-whatsapp.md`](references/gateways-and-whatsapp.md) — channels, who may message the agent, the `execution_user`, and what an app must never seed (credentials, numbers)
- [`decision-runtime-jev.md`](references/decision-runtime-jev.md) — what the Decision Runtime is and why apps shouldn't depend on it yet
- [`platform-surfaces.md`](references/platform-surfaces.md) — every platform surface and how each app target reaches it
- [`api-v1.md`](references/api-v1.md) — the real `/huf/api/v1` routes, scopes, auth and errors
- [`users-roles-permissions.md`](references/users-roles-permissions.md) — who can use the app, which roles and capabilities it needs, and why creating users and roles is an owner action
- [`usage-and-limits.md`](references/usage-and-limits.md) — spend cap and run limits, where cost shows up, analytics
- [`knowledge-and-skills.md`](references/knowledge-and-skills.md) — seeding knowledge, verifying search, uploads, prompt versions

Each capability is tagged **[available]**, **[pending: PR]**,
**[experimental/shadow]** or **[planned]**. The skill won't build on anything
that isn't `[available]` without telling you and offering the supported
alternative.

### Messaging operations, flows and media

The skill can now also plan WhatsApp-connected apps (operations depth; tagged per the availability convention above): Gateway and WhatsApp
templates, deterministic (non-LLM) Flow Definitions, voice/audio/media, and
model/provider keys. These are set up after sync (the seeder does not import
them) and are documented in `references/`.

## File map

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions the agent follows |
| `references/whatsapp-gateway.md` | Gateway setup, access, 24h window, send actions |
| `references/whatsapp-templates.md` | Templates, template guard, MCP approval |
| `references/flows.md` | Pre-develop-only flow engine notes (superseded by `flows-authoring.md`) |
| `references/flows-authoring.md` | Authoring Flows: create, validate, publish, test-run, debug; six validated examples |
| `references/end-to-end-recipes.md` | Worked builds and known gaps |
| `references/audio-and-media.md` | Voice, audio, image and document handling |
| `references/models-and-keys.md` | Model catalogue and provider keys |
| `references/testing-and-pitfalls.md` | Testing and pitfall list |
| `references/users-roles-permissions.md` | Default roles, capabilities per feature, owner-run user and role commands |
| `references/usage-and-limits.md` | Run budget, per-agent limits, Agent Run cost, analytics |
| `references/knowledge-and-skills.md` | SQLite FTS seed, `test_search`, uploads, prompt versioning |
| `scripts/validate_agent_seed.py` | Read-only seed checker (keys, linked names, key-like strings, `allow_guest`) |
| `templates/target1/` | Seed JSON templates, `flow_definition.json.template`, `examples/` |
| `references/gateways-and-whatsapp.md`, `decision-runtime-jev.md`, `platform-surfaces.md`, `api-v1.md` | Capability references (see Capabilities above) |
| `templates/target2/` | External client stubs |

## Examples

**Inside HUF**

- *Support ticket triage agent* — reads incoming tickets, tags them by
  urgency/category, drafts a reply. Seeded as an Agent + Prompt + Knowledge
  Source (your support docs), shows up as a tile in HUF.
- *Meeting notes agent* — takes a transcript, produces action items and a
  summary. Just an Agent + Prompt, no extra tools needed, launched from HUF.

**Outside HUF**

- *Slack bot* — a small external service that receives Slack messages,
  calls a HUF agent over the REST API to generate a reply, and posts it
  back. Uses an API key scoped to `agents:run` and `conversations:write`.

## What it won't do for you

- It won't run `bench new-app` — you create the Frappe app yourself, the
  skill only adds the HUF seed files into it.
- It won't create or seed gateways, channel credentials, tokens, or phone
  numbers — the installer sets those up; the app only ships the Agent/Flow
  the channel routes to.
- It won't build on capabilities that aren't shipped yet (planned, pending
  an unmerged PR, or experimental — e.g. the decision runtime, file/voice/OCR
  API endpoints, API-key approvals) without telling you and offering the
  supported alternative.
- It won't create or reveal API keys — you mint those yourself in HUF's
  Developer Settings UI.
- It won't scaffold a Desk-page delivery — that path isn't supported by HUF
  yet, so the skill will tell you that instead of pretending it works.
