"""Check the profile in fresh standalone OpenCode processes, without model requests."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
router = Path(sys.argv[1]).resolve(strict=True)
T, S, A = "openai/gpt-6.1-terra#low", "openai/gpt-6.2-sol#medium", "openai/gpt-6.2-astra#high"
H, O, F = "anthropic/claude-haiku-5-5#high", "anthropic/claude-opus-5-5#xhigh", "anthropic/claude-fable-5-2#medium"
N, C, G = "litellm/gemini/gemini-4-neon#high", "litellm/gemini/gemini-4-carbon#high", "litellm/gemini-4-argon#high"
# Per setting: the main model, (fast, medium, heavy) for each preset, and the active preset's fallback map.
SETTINGS = {
    "complex-anthropic": {"main": O, "presets": {
        "complex-anthropic": (H, F, O),
        "complex-anthropic-fallback": (H, "anthropic/claude-sonnet-5-5#high", "anthropic/claude-fable-5-2#high"),
    }, "fallback": {"anthropic": ["complex-anthropic-fallback"]}},
    "frontier-anthropic": {"main": "anthropic/claude-fable-5-2#max", "presets": {
        "frontier-anthropic": (H, "anthropic/claude-fable-5-2#high", "anthropic/claude-fable-5-2#max"),
        "frontier-anthropic-fallback": (H, O, "anthropic/claude-opus-5-5#max"),
    }, "fallback": {"anthropic": ["frontier-anthropic-fallback"]}},
    "fix": {"main": "openai/gpt-6.2-sol#high", "presets": {
        "fix": (T, S, N), "fix-no-openai": (H, F, N), "fix-no-google": (T, S, O),
    }, "fallback": {"openai": ["fix-no-openai"], "litellm": ["fix-no-google"]}},
    "monitor": {"main": N, "presets": {
        "monitor": (H, S, O), "monitor-no-anthropic": (T, S, A), "monitor-no-openai": (H, F, O),
    }, "fallback": {"anthropic": ["monitor-no-anthropic"], "openai": ["monitor-no-openai"]}},
    "it": {"main": "litellm/gemini/gemini-4-neon#high", "presets": {
        "it": (T, S, G), "it-no-google": (T, S, O), "it-no-openai": (H, F, G),
    }, "fallback": {"litellm": ["it-no-google"], "openai": ["it-no-openai"]}},
    "build": {"main": "anthropic/claude-opus-5-6#high", "presets": {
        "build": (T, A, C), "build-no-openai": (H, F, C), "build-no-google": (T, A, "anthropic/claude-fable-5-2#high"),
    }, "fallback": {"openai": ["build-no-openai"], "litellm": ["build-no-google"]}},
}
COLLECT = (
    "read glob grep execute slack_read_search slack_read_thread gmail_search_threads gmail_get_thread"
    " gmail_get_message gmail_list_labels gdrive_search_files gdrive_read_file_content gdrive_get_file_metadata"
    " gdrive_list_recent_files gdrive_get_file_permissions gdocs_read_doc gsheets_get_values"
    " gsheets_get_spreadsheet gcalendar_list_calendars gcalendar_list_events gcalendar_search_events"
    " gcalendar_get_event aws-mcp_aws___run_script aws-mcp_aws___search_documentation"
    " aws-mcp_aws___read_documentation vesper_search vesper_get_thread"
).split()
GEMINI = ("gemini/gemini-4-neon", "gemini/gemini-4-carbon", "gemini-4-argon")


def model(spec):
    provider, rest = spec.split("/", 1)
    name, _, variant = rest.partition("#")
    return {"providerID": provider, "id": name, **({"variant": variant} if variant else {})}


def check(setting, want):
    anthropic = setting.endswith("-anthropic")
    source = here.parent / setting if anthropic else here.parent / "strategies" / setting
    fast, medium, heavy = want["presets"][setting]
    with tempfile.TemporaryDirectory(prefix="oc-anthropic-smoke-") as tmp:
        root = Path(tmp)
        config = root / "config/opencode"
        config.mkdir(parents=True)
        project = root / "project"
        project.mkdir()
        wrapper = root / "wrappers/router"
        wrapper.mkdir(parents=True)
        (root / "src").mkdir()
        (root / "src/opencode-model-router").symlink_to(router, target_is_directory=True)
        shutil.copy(here.parent / "wrappers/router/server.ts", wrapper)
        shutil.copy(source / "opencode-model-router.overrides.jsonc", config)
        (config / "opencode.json").write_text(json.dumps({"plugins": [str(wrapper)]}))
        litellm = {
            "package": "@opencode/ai/providers/openai-compatible",
            "settings": {"baseURL": "http://127.0.0.1:1/v1", "apiKey": "fake"},
        }
        if anthropic:
            shutil.copy(here / "opencode.jsonc", config)
            # Try widening policy from a project that also configures a custom provider.
            (project / "opencode.json").write_text(json.dumps({
                "model": "openai/gpt-6.2-sol",
                "agents": {"local-" + setting: {"model": "openai/gpt-6.2-sol"}},
                "policies": [
                    {"action": action, "resource": "*", "effect": "allow"}
                    for action in ("provider.use", "integration.use")
                ],
                "providers": {"litellm": {**litellm, "models": {"smoke": {}}}},
            }))
        else:
            # The gateway is not reachable here: declare its Gemini models with a fake key.
            (project / "opencode.json").write_text(json.dumps({
                "providers": {"litellm": {**litellm, "models": {name: {} for name in GEMINI}}},
            }))
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(root),
            "XDG_CONFIG_HOME": str(config.parent),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "OPENCODE_CONFIG_DIR": str(config),
            "OPENCODE_CONFIG_CONTENT": (source / "profile.json").read_text(),
            "OPENCODE_DB": ":memory:",
            "OC_PROFILE": "local",
            "OC_LOCAL_SETTING": setting,
            "OC_CHECK_WANT": json.dumps(want),
            "ANTHROPIC_API_KEY": "not-a-real-key",
            "OPENAI_API_KEY": "not-a-real-key",
        }

        def read(*args):
            return subprocess.check_output(
                ["opencode", *args, "--standalone"], cwd=project, env=env, text=True, timeout=20,
            )

        models = read("models").splitlines()
        if anthropic:
            provider_ids = {name.split("/", 1)[0] for name in models}
            assert provider_ids == {"anthropic"}, provider_ids
        agents = {a["id"]: a for a in json.loads(read("debug", "agents"))}
        assigned = [("local-" + setting, want["main"]), ("build", want["main"]), ("plan", want["main"]),
                    ("fast", fast), ("medium", medium), ("heavy", heavy)]
        assigned += [("explore", H), ("searcher", H)] if anthropic else [("collect", G)]
        for agent, spec in assigned:
            assert agents[agent]["model"] == model(spec), (agent, agents[agent]["model"])
            if anthropic:
                assert spec.split("#")[0] in models, spec
        assert agents["title"]["model"]["id"] == "claude-haiku-5-5"

        def effect(agent, action):
            return [
                rule["effect"] for rule in agents[agent]["permissions"]
                if rule["action"] in ("*", action) and rule["resource"] == "*"
            ][-1]

        for agent in ("fast", "explore", "searcher", "medium") if anthropic else ("fast", "medium", "collect"):
            for action in ("edit", "shell"):
                assert effect(agent, action) == ("allow" if agent == "medium" else "deny"), (agent, action)
        if not anthropic:
            profile = json.loads((source / "profile.json").read_text())
            rules = profile["agents"]["collect"]["permissions"]
            assert rules[0] == {"action": "*", "resource": "*", "effect": "deny"}, rules[0]
            assert rules[1:] == [{"action": a, "resource": "*", "effect": "allow"} for a in COLLECT], rules[1:]
            for action in COLLECT:
                assert effect("collect", action) == "allow", action
            writes = [rule["action"] for rule in profile["permissions"]]
            assert len(writes) == 44 and not set(writes) & set(COLLECT), writes
            for action in writes + ["write", "subagent"]:
                assert effect("collect", action) == "deny", action
            for agent in ("local-" + setting, "medium", "heavy"):
                for action in writes:
                    assert effect(agent, action) == "deny", (agent, action)
            anthropic_settings = profile.get("providers", {}).get("anthropic", {})
            warming = anthropic_settings.get("settings", {}).get("cache", {}).get("warming")
            assert warming == (True if setting == "build" else None), warming
            assert "policies" not in profile
        print("Standalone host (" + setting + "): "
              + ("only Anthropic models; " if anthropic else "collect allow-list and Google write denials; ")
              + "agent assignments, read/write split and Haiku small model passed.")
        subprocess.run(["bun", str(here / "check-router.ts"), str(router)], cwd=project, env=env, check=True)
        if anthropic:
            (config / "opencode.jsonc").unlink()
            baseline = {name.split("/", 1)[0] for name in read("models").splitlines()}
            assert {"openai", "litellm"} <= baseline, baseline


for name, expected in SETTINGS.items():
    check(name, expected)
