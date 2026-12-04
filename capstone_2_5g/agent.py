"""Capstone 2 (5G NR): ReAct loop that finds cell congestion and signal drops."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

try:
    from .ingest import ingest_domain_kb
    from .memory import EpisodicMemory
    from .tools import TOOL_REGISTRY
except ImportError:
    from ingest import ingest_domain_kb
    from memory import EpisodicMemory
    from tools import TOOL_REGISTRY

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
RETRYABLE_CODES = (400, 404, 429, 500, 502, 503, 504)


def _compact_obs(obs: dict, max_samples: int = 5) -> dict:
    if not isinstance(obs, dict) or "records" not in obs:
        return obs
    records = obs.get("records", [])
    quarantined = obs.get("quarantined", [])
    degraded = [
        r for r in records
        if r.get("prb_pct", 0) > 80 or r.get("sinr_db", 20) < 3.0 or r.get("bler_pct", 0) > 10
    ]
    return {
        "ok": obs.get("ok", True),
        "filepath": obs.get("filepath"),
        "valid_count": len(records),
        "quarantined_count": len(quarantined),
        "sample_quarantined": quarantined[:max_samples],
        "degraded_cells": degraded[:max_samples],
        "sample_valid": records[:max_samples],
    }


def _parse_json(raw: str | None) -> dict:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        text = text[start : end + 1]
    decision = json.loads(text)
    if not isinstance(decision, dict) or "tool" not in decision:
        raise ValueError("Missing 'tool' in LLM JSON.")
    return decision


def _llm_decide(
    goal: str,
    trace: list[dict],
    precedents: list[dict],
    session: requests.Session,
    api_key: str,
) -> tuple[dict, dict]:
    compact_trace = [
        {
            "step": e["step"],
            "tool": e["tool"],
            "status": e["status"],
            "obs": _compact_obs(e["observation"]),
        }
        for e in trace[-3:]
    ]
    sys_prompt = (
        "Reply ONLY with raw JSON: "
        '{"thought":"...","tool":"list_dir|read_kpis|triage_cells|query_sla|write_report|FINAL_ANSWER","args":{...}}. '
        "Tools: list_dir(directory), read_kpis(filepath), triage_cells(filepath), query_sla(query_text), write_report(filepath,content), FINAL_ANSWER(). "
        "Use relative paths (e.g. 'data/gnb_kpis.json', 'out/nr_report.md'). "
        "Classify valid cells using: sinr_db (>20 Excellent, 10-20 Good, 3.0-10 Fair, <3.0 Poor); "
        "bler_pct (<10% Healthy, 10-20% Degraded, >20% Unhealthy); "
        "prb_pct (<50% Low/Moderate, 50-80% Busy, 80-85%+ Congested). "
        "Include Valid Cells, Quarantined Corrupt Rows, and short actionable diagnoses (<150 words)."
    )
    user_msg = json.dumps(
        {"goal": goal, "precedents": precedents[:2], "trace": compact_trace},
        separators=(",", ":"),
    )

    primary = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    models = list(dict.fromkeys([primary, "gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemma-4-26b-a4b-it"]))

    resp = None
    for attempt, model in enumerate(models):
        body: dict = {
            "model": model,
            "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_msg}],
            "temperature": 0.1,
            "max_tokens": 550,
        }
        if "gemma" in model.lower():
            body["reasoning_effort"] = "minimal"
        else:
            body["response_format"] = {"type": "json_object"}

        resp = session.post(
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=body,
            timeout=(10, 60),
        )
        if resp.status_code not in RETRYABLE_CODES or attempt == len(models) - 1:
            break
        if resp.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(float(resp.headers.get("Retry-After", 1.5 * (attempt + 1))), 10.0))

    if resp is None or not resp.ok:
        raise RuntimeError(f"API error {resp.status_code if resp is not None else 'none'}: {resp.text[:250] if resp is not None else ''}")

    payload = resp.json()
    return _parse_json(payload["choices"][0]["message"].get("content")), (payload.get("usage") or {})


def _mock_decide(step: int, trace: list[dict], precedents: list[dict], kpi_rel: str) -> dict:
    warm = any("gnb_kpis" in p["lesson"] or "data/" in p["lesson"] for p in precedents)
    last_obs = trace[-1]["observation"] if trace else {}

    if warm and step == 1:
        return {"thought": "Recalled AAR precedent: read 5G KPI JSON directly.", "tool": "read_kpis", "args": {"filepath": kpi_rel}}
    if not warm:
        if step == 1:
            return {"thought": "Open default root KPI export.", "tool": "read_kpis", "args": {"filepath": "missing_gnb.json"}}
        if step == 2 and not last_obs.get("ok"):
            return {"thought": "Recover from FileNotFoundError by inspecting data/.", "tool": "list_dir", "args": {"directory": "data"}}
        if step == 3:
            entries = [e for e in last_obs.get("entries", []) if e.endswith(".json")]
            target = kpi_rel if (kpi_rel != "data/gnb_kpis.json") else f"data/{entries[0]}" if entries else kpi_rel
            return {"thought": f"Inspect discovered KPI file {target}.", "tool": "read_kpis", "args": {"filepath": target}}

    kpi_obs = next((r["observation"] for r in reversed(trace) if r["tool"] == "read_kpis" and r["observation"].get("ok")), {})
    records = kpi_obs.get("records", [])
    quarantined = kpi_obs.get("quarantined", [])
    if step <= (2 if warm else 4) and not any(r["tool"] == "query_sla" for r in trace):
        return {"thought": "Lookup 5G NR PRB congestion and SINR thresholds.", "tool": "query_sla", "args": {"query_text": "PRB utilization and SINR threshold"}}

    degraded = [r["cell_id"] for r in records if r.get("prb_pct", 0) > 80 or r.get("sinr_db", 20) < 3.0 or r.get("bler_pct", 0) > 10]
    report = (
        "# 5G NR gNodeB Triage Report\n\n"
        f"- **Valid Cells Analyzed**: {len(records)}\n"
        f"- **Quarantined Corrupt Rows**: {len(quarantined)}\n"
        f"- **Degraded Cells**: {', '.join(degraded) if degraded else 'None'}\n"
    )
    return {"thought": "Write 5G NR triage Markdown report.", "tool": "write_report", "args": {"filepath": "out/nr_report.md", "content": report}}


def run_agent(
    goal: str,
    workdir: Path | None = None,
    db_dir: Path | None = None,
    kpi_rel: str = "data/gnb_kpis.json",
    max_steps: int = 8,
    mock_llm: bool = False,
) -> dict:
    workdir = workdir or Path(__file__).resolve().parent
    db_dir = db_dir or (workdir / "capstone_memory")
    load_dotenv(workdir / ".env")
    load_dotenv(workdir.parent / ".env")
    load_dotenv()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not mock_llm and not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY; use --mock-llm offline.")

    ingest_domain_kb(workdir / "data", db_dir)
    mem = EpisodicMemory(db_dir)
    precedents = mem.recall(goal)

    trace: list[dict] = []
    usage_total = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    with requests.Session() as session:
        for step in range(1, max_steps + 1):
            t0 = time.perf_counter()
            if mock_llm:
                decision = _mock_decide(step, trace, precedents, kpi_rel)
            else:
                try:
                    decision, u = _llm_decide(goal, trace, precedents, session, api_key)
                    for k in usage_total:
                        usage_total[k] += int(u.get(k, 0) or 0)
                except (ValueError, KeyError) as exc:
                    trace.append({
                        "step": step,
                        "thought": "Malformed LLM JSON; retrying.",
                        "tool": "parse_error",
                        "args": {},
                        "status": "error",
                        "observation": {"ok": False, "error": type(exc).__name__, "detail": str(exc)},
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
                    })
                    continue

            tool = decision["tool"]
            raw_args = decision.get("args")
            args = raw_args if isinstance(raw_args, dict) else {}
            if tool == "FINAL_ANSWER":
                break
            fn = TOOL_REGISTRY.get(tool)
            if fn is None:
                obs = {"ok": False, "error": "UnknownTool"}
            else:
                try:
                    obs = fn(workdir, **args)
                except Exception as exc:
                    obs = {"ok": False, "error": type(exc).__name__, "detail": str(exc)}
            status = "ok" if obs.get("ok") else "error"
            if status == "ok" and any(e["status"] == "error" for e in trace):
                status = "recovered"
            trace.append({
                "step": step,
                "thought": decision.get("thought", ""),
                "tool": tool,
                "args": args,
                "status": status,
                "observation": obs,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            })
            if tool == "write_report" and obs.get("ok"):
                break

    trace_path = workdir / "trace.jsonl"
    trace_path.write_text("\n".join(json.dumps(r) for r in trace) + "\n", encoding="utf-8")
    lesson = f"Inspect '{kpi_rel}' in data/ directly before verifying PRB/SINR SLA limits."
    mem.store_aar(goal, lesson, len(trace))
    return {"goal": goal, "steps": len(trace), "recalled": len(precedents), "token_usage": usage_total, "trace_path": str(trace_path)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("goal", nargs="?", default="Triage 5G NR cell PRB congestion and interference.")
    ap.add_argument("--kpis", default="data/gnb_kpis.json")
    ap.add_argument("--mock-llm", action="store_true")
    args = ap.parse_args()
    print(json.dumps(run_agent(args.goal, kpi_rel=args.kpis, mock_llm=args.mock_llm), indent=2))
