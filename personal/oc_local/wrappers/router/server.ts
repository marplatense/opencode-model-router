import {join,isAbsolute} from "node:path";
import {isDeepStrictEqual} from "node:util";
import router from "../../src/opencode-model-router/src/v2.ts";
import {overridePath,statePath,loadConfig} from "../../src/opencode-model-router/src/router/config.ts";
export default {...router,async setup(ctx){
const configHome=process.env.XDG_CONFIG_HOME;
if (!configHome || !isAbsolute(configHome)) throw new Error("Expected an absolute XDG_CONFIG_HOME");
const config=join(configHome,"opencode");
if(overridePath()!==join(config,"opencode-model-router.overrides.jsonc") || statePath()!==join(config,"opencode-model-router.state.json")) throw new Error("Router escaped selected configuration");
const cfg=loadConfig(ctx.location.directory);
const setting = process.env.OC_LOCAL_SETTING ?? "";
const T = "openai/gpt-6.1-terra#low", S = "openai/gpt-6.2-sol#medium", A = "openai/gpt-6.2-astra#high";
const H = "anthropic/claude-haiku-5-5#high", O = "anthropic/claude-opus-5-5#xhigh", F = "anthropic/claude-fable-5-2#medium";
const N = "litellm/gemini/gemini-4-neon#high", C = "litellm/gemini/gemini-4-carbon#high", G = "litellm/gemini-4-argon#high";
const tiers = (fast, medium, heavy) => ({ fast, medium, heavy });
const EXPECTED = {
  "complex-anthropic": {
    presets: {
      "complex-anthropic": tiers(H, F, O),
      "complex-anthropic-fallback": tiers(H, "anthropic/claude-sonnet-5-5#high", "anthropic/claude-fable-5-2#high"),
    },
    fallback: { "complex-anthropic": { anthropic: ["complex-anthropic-fallback"] }, "complex-anthropic-fallback": { anthropic: [] } },
  },
  "frontier-anthropic": {
    presets: {
      "frontier-anthropic": tiers(H, "anthropic/claude-fable-5-2#high", "anthropic/claude-fable-5-2#max"),
      "frontier-anthropic-fallback": tiers(H, O, "anthropic/claude-opus-5-5#max"),
    },
    fallback: { "frontier-anthropic": { anthropic: ["frontier-anthropic-fallback"] }, "frontier-anthropic-fallback": { anthropic: [] } },
  },
  fix: {
    presets: { fix: tiers(T, S, N), "fix-no-openai": tiers(H, F, N), "fix-no-google": tiers(T, S, O) },
    fallback: { fix: { openai: ["fix-no-openai"], litellm: ["fix-no-google"] }, "fix-no-openai": { openai: [], litellm: [] }, "fix-no-google": { openai: [], litellm: [] } },
  },
  monitor: {
    presets: { monitor: tiers(H, S, O), "monitor-no-anthropic": tiers(T, S, A), "monitor-no-openai": tiers(H, F, O) },
    fallback: { monitor: { anthropic: ["monitor-no-anthropic"], openai: ["monitor-no-openai"] }, "monitor-no-anthropic": { anthropic: [], openai: [] }, "monitor-no-openai": { anthropic: [], openai: [] } },
  },
  it: {
    presets: { it: tiers(T, S, G), "it-no-google": tiers(T, S, O), "it-no-openai": tiers(H, F, G) },
    fallback: { it: { litellm: ["it-no-google"], openai: ["it-no-openai"] }, "it-no-google": { litellm: [], openai: [] }, "it-no-openai": { litellm: [], openai: [] } },
  },
  build: {
    presets: { build: tiers(T, A, C), "build-no-openai": tiers(H, F, C), "build-no-google": tiers(T, A, "anthropic/claude-fable-5-2#high") },
    fallback: { build: { openai: ["build-no-openai"], litellm: ["build-no-google"] }, "build-no-openai": { openai: [], litellm: [] }, "build-no-google": { openai: [], litellm: [] } },
  },
};
if (process.env.OC_PROFILE === "local" && Object.hasOwn(EXPECTED, setting)) {
  const expected = EXPECTED[setting];
  if (!Object.hasOwn(expected.presets, cfg.activePreset)) throw new Error("Unexpected " + setting + " preset");
  for (const [preset, want] of Object.entries(expected.presets)) {
    const actual = cfg.presets[preset];
    if (!actual || Object.keys(actual).length !== Object.keys(want).length) throw new Error("Unexpected tiers in " + preset);
    for (const [tier, model] of Object.entries(want)) {
      const got = actual[tier]?.variant ? `${actual[tier].model}#${actual[tier].variant}` : actual[tier]?.model;
      if (got !== model || Boolean(actual[tier]?.readOnly) !== (tier === "fast")) throw new Error("Unexpected " + setting + " tier: " + preset + "." + tier);
    }
  }
  const verify = cfg.enforcement?.verify;
  if (cfg.experimental?.verifiedDelegateTool !== false || verify?.require === "never" ||
      verify?.minGraderTier !== "heavy" ||
      cfg.enforcement?.escalate?.ladder?.join(",") !== "fast,medium,heavy" ||
      !isDeepStrictEqual(cfg.fallback?.presets, expected.fallback)) {
    throw new Error("Unexpected " + setting + " verification, escalation or fallback");
  }
  return router.setup(ctx);
}
const expected={fast:["openai/gpt-6.1-terra","low"],medium:["openai/gpt-6.2-sol","medium"],complex:["openai/gpt-6.2-sol","high"],heavy:["anthropic/claude-fable-5-2","max"]};
for(const [tier,[model,variant]] of Object.entries(expected)){const actual=cfg.presets.balanced[tier];if(actual.model!==model||actual.variant!==variant)throw new Error("Router tier settings differ: "+tier);}
for(const [tier,cap] of Object.entries({fast:8,medium:5,complex:5,heavy:3}))if(cfg.tierCaps?.[tier]!==cap)throw new Error("Router read cap differs: "+tier);
return router.setup(ctx);
}};
