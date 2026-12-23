// Run with a temporary XDG config home and the installed router source path.
import assert from "node:assert/strict";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const source = pathToFileURL(process.argv[2] + "/");
const { loadConfig, overridePath } = await import(new URL("src/router/config.ts", source).href);
const { graderTierFor } = await import(new URL("src/verify/plan-task.ts", source).href);
const { buildFallbackInstructions, getActiveTiers } = await import(new URL("src/router/protocol.ts", source).href);
const cfg = loadConfig(process.cwd());
const setting = process.env.OC_LOCAL_SETTING!;
// The table lives in check-host.py: { presets: { name: [fast, medium, heavy] }, fallback: { provider: [names] } }.
const want: { presets: Record<string, string[]>; fallback: Record<string, string[]> } = JSON.parse(process.env.OC_CHECK_WANT!);
const spec = (tier: { model: string; variant?: string }) => (tier.variant ? tier.model + "#" + tier.variant : tier.model);
assert.equal(overridePath(), join(process.env.XDG_CONFIG_HOME!, "opencode/opencode-model-router.overrides.jsonc"));
assert.equal(cfg.activePreset, setting);
assert.equal(cfg.experimental.verifiedDelegateTool, false);
const tiers = getActiveTiers(cfg);
assert.deepEqual(["fast", "medium", "heavy"].map((tier) => spec(tiers[tier])), want.presets[setting]);
assert.equal(tiers.fast.readOnly, true);
assert.equal(Boolean(tiers.medium.readOnly), false);
const empty = Object.fromEntries(Object.keys(want.fallback).map((provider) => [provider, []]));
for (const [preset, models] of Object.entries(want.presets)) {
  assert.deepEqual(Object.keys(cfg.presets[preset]).sort(), ["fast", "heavy", "medium"], preset);
  assert.deepEqual(["fast", "medium", "heavy"].map((tier) => spec(cfg.presets[preset][tier])), models, preset);
  assert.equal(cfg.presets[preset].fast.readOnly, true, preset);
  assert.equal(Boolean(cfg.presets[preset].medium.readOnly), false, preset);
  assert.equal(Boolean(cfg.presets[preset].heavy.readOnly), false, preset);
  assert.deepEqual(cfg.fallback.presets[preset], preset === setting ? want.fallback : empty, preset);
}
assert.deepEqual(cfg.enforcement.escalate.ladder, ["fast", "medium", "heavy"]);
assert.equal(cfg.enforcement.verify.minGraderTier, "heavy");
assert.equal(graderTierFor("medium", cfg), "heavy");
const chain = buildFallbackInstructions(cfg);
for (const [provider, names] of Object.entries(want.fallback)) {
  assert.ok(chain.includes(provider + "→" + names.join("→")), chain);
}
if (setting.endsWith("-anthropic")) {
  assert.match(chain, new RegExp("Chain: anthropic→" + setting + "-fallback$"));
  for (const tier of Object.values<{ model: string }>(cfg.presets[setting + "-fallback"])) {
    assert.match(tier.model, /^anthropic\//);
  }
}
console.log("Router (" + setting + "): isolated override, native delegation, grader selection, escalation and fallback configuration passed.");
