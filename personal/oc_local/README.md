# Personal `oc_local` snapshot (Option 3)

This is an opt-in snapshot for an existing OpenCode v2 `oc_local` setup, not a
standalone installer. It does not include the complete launcher, base OpenCode
config, provider credentials, MCP configuration, or runtime state.

| Snapshot file | Installed path |
| --- | --- |
| `profiles/local-settings.json` | `~/.config/opencode-v2/opencode/profiles/local-settings.json` |
| `profiles/local-v2.json` | `~/.config/opencode-v2/opencode/profiles/local-v2.json` |
| `opencode-model-router.overrides.jsonc` | `~/.config/opencode-v2/opencode/opencode-model-router.overrides.jsonc` |
| `wrappers/router/server.ts` | `~/.local/share/opencode-v2/wrappers/router/server.ts` |
| `wrappers/router/tui.ts` | `~/.local/share/opencode-v2/wrappers/router/tui.ts` |
| `xdg.patch` | `~/.local/share/opencode-v2/.router-update/xdg.patch` (optional storage for updates) |

1. In the **runtime router source directory** at
   `~/.local/share/opencode-v2/src/opencode-model-router`, run
   `git apply --reverse --check /path/to/xdg.patch` to see if it is already
   applied. If not, run `git apply --check /path/to/xdg.patch`, then
   `git apply /path/to/xdg.patch` only if the check passes.
   The patch redirects only the global router override and state paths to the
   selected XDG config home, and includes its regression test.
2. Copy the profiles and override to the paths above. **Copy both wrappers into
   the runtime before importing them.** Their relative imports resolve from
   the installed directory into the runtime's `src/opencode-model-router`
   source, not from this snapshot. The existing local
   `~/.config/opencode-v2/opencode/opencode.json` must load the installed
   `~/.local/share/opencode-v2/wrappers/router` directory as a plugin.
3. Use the existing `oc_local` launcher (via `opencode-with-jev` and the
   runtime's `launch.py`). It sets `XDG_CONFIG_HOME` to `~/.config/opencode-v2`,
   reads both profile files, and applies the selected setting. For example,
   `oc_local --setting more` selects `more`. The names are `default`, `more`,
   `complex`, and `frontier`. Selection falls back to `OC_LOCAL_SETTING`,
   then to the snapshot default (`default`, Sol 6.2 medium). Select
   `oc_local --setting complex` when you want Astra 6.2 high.

The `.ts` wrappers are outside the repository's TypeScript, Vitest, and npm
package inputs. The regression test is only stored inside the patch.

## Opt-in setting: `complex-anthropic`

Run `oc_local --setting complex-anthropic`. The existing `default`, `more`,
`complex`, `frontier` and ShipHero profiles stay as they were; there is no new
default.

| Work | Model |
| --- | --- |
| Main (`local-complex-anthropic`, Build and Plan) | Opus 5.5 `xhigh` |
| Writable coding (`@medium`) | Fable 5.2 `medium` |
| Read-only exploration and search (`@fast`, `@explore`, `@searcher`) | Haiku 5.5 `high` |
| Small model | Haiku 5.5 |
| Verification grader and highest escalation tier (`@heavy`) | Opus 5.5 `xhigh` |

Use native `subagent` with explicit deterministic acceptance checks and inspect
the verdict. The optional `delegate` tool is disabled: in a live OpenCode
2.4.0 test it treated the child response as pending, retried, and cancelled
the children before they produced a result. The independent semantic grader
is configured but has not passed an end-to-end test on this host.
The escalation ladder is `fast → medium → heavy`; the fallback preset
`complex-anthropic-fallback` keeps Haiku for reads, substitutes Sonnet 5.5
`high` for coding and Fable 5.2 `high` for grading and escalation. Select it
with `/preset complex-anthropic-fallback` for a model-specific failure, or
return with `/preset complex-anthropic`. It cannot fail over an Anthropic
provider outage to another provider.

### Restore or install

Requires the existing OpenCode v2 `oc_local` installation and XDG-aware
router wrapper above. Back up `launch.py` and `wrappers/router/server.ts`
under `~/.local/share/opencode-v2` before replacing either. If the isolated
directory already exists, save it too; do not copy its router state back to
the regular profile.

1. Create `~/.config/opencode-v2-anthropic/opencode/profiles` with private
   permissions. Copy the installed local `opencode.json`, `cli.json`,
   `AGENTS.md`, `agents/`, `commands/`, and any supporting files referenced by
   your local configuration into the isolated `opencode/` directory. Keep
   those private copies out of this repo. Do not copy the regular router
   override/state or `service.json`.
2. Copy `complex-anthropic/opencode.jsonc` and
   `complex-anthropic/opencode-model-router.overrides.jsonc` to that same
   isolated `opencode/` directory. Copy `complex-anthropic/profile.json` to
   its `profiles/complex-anthropic.json`.
3. Check and apply `complex-anthropic/launch.patch` with
   `git -C ~/.local/share/opencode-v2 apply --check /absolute/path/to/launch.patch`
   and then `git -C ~/.local/share/opencode-v2 apply /absolute/path/to/launch.patch`.
   Install the versioned `wrappers/router/server.ts` at the path above.

The launcher requires the isolated files, ignores inherited `OPENCODE_*`
overrides, and uses a standalone server with the usual OpenCode database.
That keeps the selected Anthropic account available without copying any keys.
Start a new session to avoid resuming a saved agent or model. The user-level
`provider.use` policy defaults to deny, allowing only Anthropic. On the
validated machine, system configuration additionally allows OpenAI and
LiteLLM at a higher priority; separate `integration.use` denials block
their unauthenticated and account-qualified routes. Project allowances
cannot undo those denials. Recheck after changing the managed/system
policy or upgrading OpenCode. This is a model-provider restriction, not
a sandbox for plugins or shell processes.

To undo, restore the backed-up launcher and wrapper and move the isolated
config directory aside. No session database changes are needed to roll back.

### Smoke checks

No model requests:

```sh
oc_local --setting complex-anthropic --migration-check
oc_local --setting complex-anthropic models
oc_local --setting complex-anthropic debug agents
python3 personal/oc_local/complex-anthropic/check-host.py \
  "$HOME/.local/share/opencode-v2/src/opencode-model-router"
```

For a **billable** verified dispatch in a throwaway directory:

```sh
(cd "$(mktemp -d)" && oc_local --setting complex-anthropic run \
  --model 'anthropic/claude-opus-5-5#xhigh' \
  'Use native subagent with @medium to write smoke.txt containing only ok. Do not edit it yourself. Include the following in the worker prompt:
VERIFY:required
[acceptance]
check: fileExists path=smoke.txt
[/acceptance]
Report the verification verdict.')
```

Check for a Fable `medium` worker and an actual verification pass. This uses a
deterministic file check and need not invoke the Opus grader.

## Opt-in setting: `frontier-anthropic`

Run `oc_local --setting frontier-anthropic`. It is the Anthropic-only frontier
line-up, uses the same launcher patch, router wrapper and provider policy as
`complex-anthropic`, and changes no other setting or default.

| Work | Model |
| --- | --- |
| Main (`local-frontier-anthropic`, Build and Plan) | Fable 5.2 `max` |
| Writable coding (`@medium`) | Fable 5.2 `high` |
| Read-only exploration and search (`@fast`, `@explore`, `@searcher`) | Haiku 5.5 `high` |
| Small model | Haiku 5.5 |
| Verification grader and highest escalation tier (`@heavy`) | Fable 5.2 `max` |

The ladder, verification settings and disabled `delegate` tool match
`complex-anthropic`. The fallback preset `frontier-anthropic-fallback` keeps
Haiku for reads and substitutes Opus 5.5 `xhigh` for coding and Opus 5.5 `max`
for grading and escalation; select it with `/preset frontier-anthropic-fallback`
and return with `/preset frontier-anthropic`.

To install, follow the `complex-anthropic` steps above with its own isolated
directory, `~/.config/opencode-v2-anthropic-frontier/opencode`:

1. Create its `profiles` directory with private permissions and copy the same
   private base files as in step 1 above (`opencode.json`, `cli.json`,
   `AGENTS.md`, `agents/`, `commands/` and supporting files). Do not copy
   router override/state or `service.json` from another profile.
2. Copy `complex-anthropic/opencode.jsonc` and
   `frontier-anthropic/opencode-model-router.overrides.jsonc` to that
   `opencode/` directory, and `frontier-anthropic/profile.json` to its
   `profiles/frontier-anthropic.json`.
3. Install `complex-anthropic/launch.patch` and `wrappers/router/server.ts` as
   in step 3 above; one launcher and one wrapper serve both settings.

Smoke checks without model requests (`check-host.py` covers both settings):

```sh
oc_local --setting frontier-anthropic --migration-check
oc_local --setting frontier-anthropic models
oc_local --setting frontier-anthropic debug agents
python3 personal/oc_local/complex-anthropic/check-host.py \
  "$HOME/.local/share/opencode-v2/src/opencode-model-router"
```

## Work strategies: fix, monitor, it, build

Four opt-in, deliberately multi-provider settings. Each has its own config
home (`~/.config/opencode-v2-<name>`), a primary agent `local-<name>`, router
tiers `fast` (read-only), `medium` (writable) and `heavy` (grader and
escalation), and two fallback presets. They change no existing setting or
default and carry no provider policy.

| Setting | Use | Main agent | `@fast` | `@medium` | `@heavy` | Fallback presets (fast / medium / heavy) |
| --- | --- | --- | --- | --- | --- | --- |
| `fix` | Low-complexity fixes: Sentry errors, security bugs | Sol 6.2 `high` | Terra 6.1 `low` | Sol 6.2 `medium` | Gemini 4 Neon `high` | `fix-no-openai`: Haiku 5.5 `high` / Fable 5.2 `medium` / Neon `high`; `fix-no-google`: Terra `low` / Sol `medium` / Opus 5.5 `xhigh` |
| `monitor` | On-demand IT and security checks | Gemini 4 Neon `high` | Haiku 5.5 `high` | Sol 6.2 `medium` | Opus 5.5 `xhigh` | `monitor-no-anthropic`: Terra `low` / Sol `medium` / Astra 6.2 `high`; `monitor-no-openai`: Haiku `high` / Fable `medium` / Opus `xhigh` |
| `it` | IT operations: contracts, access catalog, logs | Gemini 4 Neon `high` | Terra 6.1 `low` | Sol 6.2 `medium` | Gemini 4 Argon `high` | `it-no-google`: Terra `low` / Sol `medium` / Opus `xhigh`; `it-no-openai`: Haiku `high` / Fable `medium` / Argon `high` |
| `build` | Complex architecture, migration, security program | Opus 5.6 `high` | Terra 6.1 `low` | Astra 6.2 `high` | Gemini 4 Carbon `high` | `build-no-openai`: Haiku `high` / Fable `medium` / Carbon `high`; `build-no-google`: Terra `low` / Astra `high` / Fable 5.2 `high` |

Router fallback maps are keyed by provider id: `fix` and `build` use
`openai` and `litellm`, `monitor` uses `anthropic` and `openai`, `it` uses
`litellm` and `openai`. Google models go through the ShipHero LiteLLM gateway
(`litellm/gemini/gemini-4-neon`, `litellm/gemini/gemini-4-carbon`,
`litellm/gemini-4-argon`). The small model is Haiku 5.5. `build` alone turns on
Anthropic cache warming (off for Haiku).

Every strategy profile also defines `@collect`, a read-only Gemini 4 Argon
`high` subagent for Slack, Gmail, Drive, Docs, Sheets, Calendar, Vesper and
AWS. Its permissions deny everything and then allow only the listed read
tools. Each profile denies the Google write tools (send, draft, label, trash,
share, update, calendar changes) for all agents.

Launch with `oc_local --setting fix`, `oc_local --setting monitor`,
`oc_local --setting it` or `oc_local --setting build`. Start a new session so
a saved agent or model is not resumed.

### Install

1. Run `bash personal/oc_local/strategies/install.sh`. For each strategy it
   creates `~/.config/opencode-v2-<name>/opencode/profiles` (mode 700),
   symlinks every top-level entry of `~/.config/opencode-v2/opencode` except
   the router override, router state, `profiles`, `service.json` and `*.bak*`
   files, and copies the strategy's router override and
   `profiles/<name>.json` (mode 600). It can be re-run: symlinks are replaced,
   real files are never deleted, and it stops if an installed copy differs.
2. Apply `complex-anthropic/launch.patch` as in the `complex-anthropic` steps.
   It is a diff from the original launcher; if the earlier version of the
   patch is installed, reverse that one first. One table, `ISOLATED`, maps
   each of the six isolated settings to its config-home suffix.
3. Install `wrappers/router/server.ts`. Its `EXPECTED` table validates the
   presets, tiers and fallback map of all six isolated settings and refuses
   to start the router when the installed override differs.

As with the Anthropic settings, the launcher requires the isolated files,
forces a standalone server on the usual OpenCode database, and refuses daemon
and administration commands.

### When a provider runs low

- Tiers: switch the router preset, for example `/preset fix-no-openai` or
  `/preset fix-no-google`, and return with `/preset fix`. The names follow
  `<setting>-no-<provider>` as in the table.
- Main model: pick another in the model picker. `fix` → Neon `high`,
  `monitor` → Sol 6.2 `high`, `it` → Sol 6.2 `medium`, `build` → Astra 6.2
  `xhigh`.
- Pacing rule: each provider has about $66 a day. When a provider's used
  percentage runs more than 10 points ahead of the share of the month that
  has elapsed, switch that provider's heaviest strategy to its fallback.

### `/spend`

`/spend` prints month-to-date spend per provider (OpenAI, Anthropic, Google)
from the OpenCode logger files in `~/.local/share/opencode/logs`: dollars,
percentage of the budget ($2000 each; override with `SPEND_BUDGET_OPENAI`,
`SPEND_BUDGET_ANTHROPIC`, `SPEND_BUDGET_GOOGLE`), the average per day over the
last 3 full days, the projected month-end total and `ahead` or `on pace` by
the pacing rule above. OpenAI and Gemini are list-price estimates; Anthropic
is OpenCode's logged cost. Orca's meters and the gateway are authoritative.

Install:

```sh
mkdir -p ~/.local/share/opencode-v2/tools
cp personal/oc_local/spend/spend.py ~/.local/share/opencode-v2/tools/spend.py
cp personal/oc_local/spend/spend.md ~/.config/opencode-v2/opencode/commands/spend.md
```

Copy `spend.md` to the `commands/` directory of each config home. The strategy
homes share the regular one through a symlink, so they need no copy.
`python3 personal/oc_local/spend/spend.py --self-test` checks the pricing.

### Logins

```sh
aws sso login --sso-session shiphero
uv run --script ~/Code/ticket-debugger/.opencode/tools/slack_login.py
```

Google (Gmail, Drive, Docs, Sheets, Calendar): authenticate from `/mcps`
inside OpenCode.

### Smoke checks

No model requests; `check-host.py` covers all six isolated settings in
temporary config homes with fake keys:

```sh
oc_local --setting fix --migration-check
oc_local --setting fix debug agents
python3 personal/oc_local/complex-anthropic/check-host.py \
  "$HOME/.local/share/opencode-v2/src/opencode-model-router"
```

## Global read-only Slack tools: `wrappers/slack`

`wrappers/slack/server.ts` is a small OpenCode v2 plugin that exposes
ticket-debugger's read-only Slack script in every project as two tools,
`slack_read_search` and `slack_read_thread` (DMs excluded, results screened for
prompt injection). It holds no token: it runs
`uv run --quiet --script <tools>/slack.py`, where `<tools>` is
`$TICKET_DEBUGGER_TOOLS` or `~/Code/ticket-debugger/.opencode/tools`.

Install: copy the file to `~/.local/share/opencode-v2/wrappers/slack/server.ts`
and add `~/.local/share/opencode-v2/wrappers/slack` to the `plugins` list of
each config home's `opencode.json`.

Log in (the token lasts about 12 hours):

```sh
uv run --script ~/Code/ticket-debugger/.opencode/tools/slack_login.py
```
