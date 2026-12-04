"""Capstone 2 (5G NR): Four sandboxed radio KPI tools."""

from __future__ import annotations

import json
import math
from pathlib import Path
import chromadb


def _resolve_safe(workdir: Path, rel_path: str) -> Path:
    root = workdir.resolve()
    target = (root / rel_path).resolve()
    if root not in target.parents and target != root:
        raise PermissionError(f"Path '{rel_path}' escapes workspace.")
    return target


def list_dir(workdir: Path, directory: str = ".") -> dict:
    try:
        target = _resolve_safe(workdir, directory)
        if not target.is_dir():
            return {"ok": False, "error": "FileNotFoundError", "detail": f"Missing directory '{directory}'."}
        return {"ok": True, "entries": sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)}


def read_kpis(workdir: Path, filepath: str) -> dict:
    try:
        target = _resolve_safe(workdir, filepath)
        if not target.is_file():
            data_dir = workdir / "data"
            hints = sorted(f"data/{p.name}" for p in data_dir.iterdir()) if data_dir.is_dir() else []
            return {"ok": False, "error": "FileNotFoundError", "detail": f"Missing '{filepath}'.", "hints": hints}
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            return {"ok": False, "error": type(exc).__name__, "detail": f"Malformed JSON in '{filepath}': {exc}"}
        if not isinstance(raw, list):
            return {"ok": False, "error": "SchemaError", "detail": "Expected JSON array of cell KPIs."}
        valid, quarantined = [], []
        for idx, row in enumerate(raw):
            if not isinstance(row, dict) or not isinstance(row.get("cell_id"), str) or not row["cell_id"].strip():
                quarantined.append({"index": idx, "reason": "malformed_row"})
                continue
            vals = [row.get("prb_pct"), row.get("sinr_db"), row.get("bler_pct")]
            if any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v))
                for v in vals
            ):
                quarantined.append({"index": idx, "cell_id": row.get("cell_id"), "reason": "NaN_or_non_numeric"})
                continue
            valid.append(row)
        return {"ok": True, "filepath": filepath, "records": valid, "quarantined": quarantined}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)}


def query_sla(workdir: Path, query_text: str) -> dict:
    try:
        if not query_text or not query_text.strip():
            return {"ok": True, "hits": []}
        mem_db = workdir / "capstone_memory"
        cwd_chroma = Path.cwd() / "chroma_db"
        db_path = mem_db if mem_db.exists() else cwd_chroma
        client = chromadb.PersistentClient(path=str(db_path))
        col = client.get_or_create_collection("nr_specs")
        if col.count() == 0:
            return {"ok": True, "hits": []}
        res = col.query(query_texts=[query_text], n_results=min(2, col.count()), include=["documents", "distances"])
        return {"ok": True, "hits": [{"text": d, "distance": round(float(dist), 4)} for d, dist in zip(res["documents"][0], res["distances"][0])]}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)}


def write_report(workdir: Path, filepath: str, content: str) -> dict:
    try:
        target = _resolve_safe(workdir, filepath)
        out_root = (workdir.resolve() / "out").resolve()
        if out_root not in target.parents:
            return {"ok": False, "error": "PermissionError", "detail": f"Path '{filepath}' must stay inside 'out/'."}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"ok": True, "filepath": filepath, "bytes_written": len(content.encode("utf-8"))}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__, "detail": str(exc)}


def triage_cells(workdir: Path, filepath: str = "data/gnb_kpis.json") -> dict:
    res = read_kpis(workdir, filepath)
    if not res.get("ok"):
        return res
    summary = []
    for r in res["records"]:
        sinr, bler, prb = r.get("sinr_db", 0), r.get("bler_pct", 0), r.get("prb_pct", 0)
        s_lbl = "Excellent" if sinr > 20 else "Good" if sinr >= 10 else "Fair" if sinr >= 3.0 else "Poor"
        b_lbl = "Healthy" if bler < 10 else "Degraded" if bler <= 20 else "Unhealthy"
        p_lbl = "Low/Moderate" if prb < 50 else "Busy" if prb < 80 else "Congested"
        diag = []
        if s_lbl in ("Fair", "Poor"):
            diag.append("Adjust antenna tilt/reduce interference")
        if b_lbl != "Healthy":
            diag.append("Step down MCS/check HARQ")
        if p_lbl == "Congested":
            diag.append("Offload UEs/balance load")
        summary.append({
            "cell_id": r["cell_id"],
            "sinr": f"{sinr} dB ({s_lbl})",
            "bler": f"{bler}% ({b_lbl})",
            "prb": f"{prb}% ({p_lbl})",
            "diagnosis": "; ".join(diag) if diag else "Healthy; no action needed.",
        })
    return {"ok": True, "filepath": filepath, "cells": summary, "quarantined_count": len(res["quarantined"]), "quarantined": res["quarantined"]}


TOOL_REGISTRY = {
    "list_dir": list_dir,
    "read_kpis": read_kpis,
    "triage_cells": triage_cells,
    "query_sla": query_sla,
    "write_report": write_report,
}
