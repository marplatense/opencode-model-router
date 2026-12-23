#!/usr/bin/env python3
"""Month-to-date AI spend per provider from the OpenCode logger files. Read-only, stdlib only."""
import calendar
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone

LOGS = os.path.expanduser("~/.local/share/opencode/logs/*.ndjson")
# USD per million tokens: (input, output + reasoning, cache_read)
OPENAI = {
    "gpt-6.2-astra": (8, 40, 0.4),
    "gpt-6.2-sol": (2, 10, 0.1),
    "gpt-6.1-terra": (1, 5, 0.05),
    "gpt-6.1-sol": (2, 10, 0.1),
    "gpt-6-luna": (0.1, 0.5, 0.01),
}
GEMINI = {"neon": (3, 15, 0.15), "carbon": (4, 20, 0.2), "argon": (4, 20, 0.2), "hydrogen": (1.5, 7.5, 0.075)}
PROVIDERS = ("openai", "anthropic", "google")
NOTE = ("OpenAI and Gemini are list-price estimates; Anthropic is OpenCode's logged cost. "
        "Orca's meters and the gateway are authoritative.")


def list_price(price, tokens):
    t = lambda k: tokens.get(k) or 0
    return (t("input") * price[0] + (t("output") + t("reasoning")) * price[1] + t("cache_read") * price[2]) / 1e6


def cost_of(row):
    """Returns (provider, usd, unknown_model_or_None)."""
    model = (row.get("model_norm") or "").rsplit("/", 1)[-1]
    tokens, logged = row.get("tokens") or {}, row.get("cost_usd") or 0
    if model.startswith("claude"):
        return "anthropic", logged, None
    if "gemini" in model:
        if logged > 0:
            return "google", logged, None
        price = next((p for name, p in GEMINI.items() if name in model), None)
        return ("google", list_price(price, tokens), None) if price else ("google", 0, model)
    if model.startswith("gpt-"):
        base, mult = model, 1
        for suffix in ("-ultrafast", "-fast"):
            if base.endswith(suffix):
                base, mult = base[: -len(suffix)], 2
                break
        if base not in OPENAI:
            return "openai", 0, model
        return "openai", mult * list_price(OPENAI[base], tokens), None
    return "other", 0, None


def summarize(rows, now):
    """rows: parsed message.turn dicts; now: aware datetime. Per-provider month-to-date totals."""
    today = now.date()
    # ponytail: avg3 only counts full days inside the current month (fewer than 3 before day 4)
    full_days = min(3, today.day - 1)
    out = {p: {"mtd": 0.0, "last3": 0.0, "tokens": 0} for p in PROVIDERS}
    other, unknown = 0, set()
    for row in rows:
        try:
            day = datetime.fromisoformat(row["_ts"].replace("Z", "+00:00")).astimezone(now.tzinfo).date()
        except (KeyError, ValueError, AttributeError):
            continue
        if (day.year, day.month) != (today.year, today.month):
            continue
        provider, usd, unknown_model = cost_of(row)
        if provider == "other":
            other += 1
            continue
        if unknown_model:
            unknown.add(unknown_model)
        entry = out[provider]
        entry["mtd"] += usd
        entry["tokens"] += sum(v for v in (row.get("tokens") or {}).values() if isinstance(v, (int, float)))
        if 1 <= (today - day).days <= full_days:
            entry["last3"] += usd
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    for entry in out.values():
        entry["avg3"] = entry.pop("last3") / full_days if full_days else 0.0
        entry["projected"] = entry["mtd"] + entry["avg3"] * (days_in_month - today.day)
    return {"providers": out, "other": other, "unknown": sorted(unknown),
            "day": today.day, "days": days_in_month, "elapsed": 100 * today.day / days_in_month}


def load(now):
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()
    seen = set()
    for path in glob.glob(LOGS):
        try:
            if os.path.getmtime(path) < start:
                continue
            with open(path, errors="replace") as fh:
                for line in fh:
                    if "message.turn" not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(row, dict) or row.get("type") != "message.turn":
                        continue
                    key = row.get("_key")  # the same turn can be logged in more than one file
                    if key:
                        if key in seen:
                            continue
                        seen.add(key)
                    yield row
        except OSError:
            continue


def render(summary):
    lines = [f"{'provider':<10} | {'MTD $':>9} | {'% budget':>8} | {'avg $/day (3d)':>14} | {'projected $':>11} | status",
             "-" * 73]
    for provider, entry in summary["providers"].items():
        try:
            budget = float(os.environ.get("SPEND_BUDGET_" + provider.upper()) or 2000)
        except ValueError:
            budget = 2000.0
        pct = 100 * entry["mtd"] / budget if budget > 0 else 0.0
        status = "ahead" if pct - summary["elapsed"] > 10 else "on pace"
        lines.append(f"{provider:<10} | {entry['mtd']:>9.2f} | {pct:>7.1f}% | {entry['avg3']:>14.2f} | "
                     f"{entry['projected']:>11.2f} | {status}")
    lines.append(f"Month elapsed: {summary['elapsed']:.0f}% (day {summary['day']} of {summary['days']})")
    if summary["unknown"]:
        lines.append("Warning: no list price for " + ", ".join(summary["unknown"]) + " (tokens counted, cost 0)")
    if summary["other"]:
        lines.append(f"Other models ignored: {summary['other']} turns")
    lines.append(NOTE)
    return "\n".join(lines)


def self_test():
    now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    million = {"input": 1_000_000, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0}
    row = lambda model, cost=0, ts="2026-12-08T10:00:00.000Z": {
        "type": "message.turn", "_ts": ts, "model_norm": model, "tokens": million, "cost_usd": cost}
    s = summarize([
        row("gpt-6.2-astra-fast"),                              # 8 doubled
        row("gpt-6.1-terra", ts="2026-12-01T10:00:00.000Z"),     # 1, outside the 3-day window
        row("gpt-9-nope"),                                      # unknown: cost 0, warned
        row("claude-fable-5-2", 1.5),                           # logged cost
        row("gemini/gemini-4-neon"),                            # cost 0, list price 3
        row("gemini-4-argon", 0.25),                            # logged cost wins
        row("claude-fable-5-2", 99, "2026-11-30T10:00:00.000Z"),  # last month
        row("complexity-router"),
    ], now)
    p = s["providers"]
    assert abs(p["openai"]["mtd"] - 17) < 1e-9, p
    assert abs(p["openai"]["avg3"] - 16 / 3) < 1e-9, p
    assert abs(p["openai"]["projected"] - (17 + 16 / 3 * 22)) < 1e-9, p
    assert abs(p["anthropic"]["mtd"] - 1.5) < 1e-9, p
    assert abs(p["google"]["mtd"] - 3.25) < 1e-9, p
    assert s["unknown"] == ["gpt-9-nope"] and s["other"] == 1, s
    assert (s["day"], s["days"]) == (9, 31), s
    os.environ["SPEND_BUDGET_OPENAI"] = "40"  # 17/40 = 42.5% vs 29% elapsed
    out = render(s)
    assert [l for l in out.splitlines() if l.startswith("openai")][0].endswith("ahead"), out
    assert [l for l in out.splitlines() if l.startswith("anthropic")][0].endswith("on pace"), out
    print("self-test ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        now = datetime.now().astimezone()
        print(render(summarize(load(now), now)))
