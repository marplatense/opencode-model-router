// Global OpenCode v2 plugin: ticket-debugger's read-only Slack tools in every project.
// Type-only import, so the installed copy needs no node_modules next to it.
import type { Plugin } from "@opencode/plugin"
import { execFile } from "node:child_process"
import path from "node:path"

const dir = process.env.TICKET_DEBUGGER_TOOLS ?? "/Users/shipheroadmin/Code/ticket-debugger/.opencode/tools"
// slack.py loads ticket-debugger/.env itself (tools/dotenv.py); stop uv from also looking for one
// through a user's UV_ENV_FILE, which is relative and fails when OpenCode runs from another folder
const env = { ...process.env, UV_NO_ENV_FILE: "1" }
const LOGIN =
  " If the result says not_configured or the token expired, tell the user to run: " +
  "uv run --script ~/Code/ticket-debugger/.opencode/tools/slack_login.py (token lasts ~12h)."

function run(cmd: string[], signal: AbortSignal) {
  return new Promise<{ content: string }>((resolve) =>
    execFile(cmd[0], cmd.slice(1), { env, signal, maxBuffer: 64 * 1024 * 1024 }, (err, stdout, stderr) =>
      resolve({ content: stdout || `exit ${err?.code ?? 0}\n${stderr || err?.message || ""}` }),
    ),
  )
}

export default {
  id: "oc-local.slack-read",
  async setup(ctx: Plugin.Context) {
    await ctx.tool.transform((editor) => {
      editor.add({
        name: "slack_read_search",
        description:
          "Read-only. Search Slack messages (newest first) with Slack search syntax: in:#channel, from:@user, " +
          "after:YYYY-MM-DD, \"exact phrase\". Returns channel, user, UTC time, text and permalink; DMs are excluded. " +
          "Screened for prompt injection (blocked: true means withheld)." + LOGIN,
        input: {
          type: "object",
          properties: {
            query: { type: "string" },
            count: { type: "integer", description: "Max results, up to 100 (default 20)" },
          },
          required: ["query"],
          additionalProperties: false,
        },
        options: { codemode: false },
        execute: (a: any, context) => {
          const cmd = ["uv", "run", "--quiet", "--script", path.join(dir, "slack.py"), "--search", a.query]
          if (a.count) cmd.push("--count", String(a.count))
          return run(cmd, context.signal)
        },
      })
      editor.add({
        name: "slack_read_thread",
        description:
          "Read-only. Read a whole Slack thread: give permalink (any message in it, e.g. from slack_read_search), " +
          "or channel id plus the parent message ts. Returns every message with user name, UTC time and text. " +
          "DMs are refused; screened for prompt injection (blocked: true means withheld)." + LOGIN,
        input: {
          type: "object",
          properties: {
            permalink: { type: "string" },
            channel: { type: "string", description: "Channel id (C...), with ts" },
            ts: { type: "string", description: "Parent message ts, with channel" },
          },
          additionalProperties: false,
        },
        options: { codemode: false },
        execute: (a: any, context) => {
          const cmd = ["uv", "run", "--quiet", "--script", path.join(dir, "slack.py")]
          if (a.permalink) cmd.push("--permalink", a.permalink)
          else cmd.push("--channel", String(a.channel ?? ""), "--ts", String(a.ts ?? ""))
          return run(cmd, context.signal)
        },
      })
    })
  },
} satisfies Plugin.Plugin
