"""Test Project 1 RAG, KPI quarantine, malformed JSON, path traversal, and memory recall."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from capstone_2_5g.agent import run_agent
from ingest import ingest_directory
from query import retrieve_context, synthesize_answer
from capstone_2_5g.tools import read_kpis, triage_cells, write_report


def test_5g_quarantines_corrupt_and_recovers(tmp_path: Path):
    shutil.copytree(Path(__file__).resolve().parent / "data", tmp_path / "data")
    goal = "Triage 5G NR cell PRB congestion and interference."
    r1 = run_agent(goal, workdir=tmp_path, mock_llm=True)
    trace1 = [json.loads(line) for line in (tmp_path / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(row["status"] == "error" for row in trace1)
    assert any(row["status"] == "recovered" for row in trace1)
    assert (tmp_path / "out" / "nr_report.md").exists()

    r2 = run_agent(goal, workdir=tmp_path, mock_llm=True)
    assert r2["recalled"] >= 1
    assert r2["steps"] < r1["steps"]

    # Corrupt / NaN / Inf / bool / missing KPI key / missing cell_id quarantine
    (tmp_path / "data" / "corrupt_kpis.json").write_text(
        '[{"cell_id": "C1", "prb_pct": "NaN", "sinr_db": 10, "bler_pct": 1},'
        ' {"cell_id": "C2", "prb_pct": Infinity, "sinr_db": 10, "bler_pct": 1},'
        ' {"cell_id": "C3", "prb_pct": true, "sinr_db": 10, "bler_pct": 1},'
        ' {"cell_id": "C4", "prb_pct": 40},'
        ' {"cell_id": "", "prb_pct": 40, "sinr_db": 15, "bler_pct": 2},'
        ' {"cell_id": "C_OK", "prb_pct": 40, "sinr_db": 15, "bler_pct": 2}]',
        encoding="utf-8",
    )
    res = read_kpis(tmp_path, "data/corrupt_kpis.json")
    assert res["ok"] is True
    assert len(res["records"]) == 1 and res["records"][0]["cell_id"] == "C_OK"
    assert len(res["quarantined"]) == 5

    # Verify 7-key trace.jsonl contract
    required_keys = {"step", "thought", "tool", "args", "status", "observation", "elapsed_ms"}
    for row in trace1:
        assert required_keys.issubset(row.keys())

    # Agent survives corrupt/NaN file cleanly
    r3 = run_agent(goal, workdir=tmp_path, kpi_rel="data/corrupt_kpis.json", mock_llm=True)
    assert r3["steps"] >= 1

    tri = triage_cells(tmp_path, "data/gnb_kpis.json")
    assert tri["ok"] is True and len(tri["cells"]) == 3


def test_malformed_json_schema_and_path_escape(tmp_path: Path):
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "bad.json").write_text("{not valid json", encoding="utf-8")
    res_bad = read_kpis(tmp_path, "data/bad.json")
    assert res_bad["ok"] is False and res_bad["error"] == "JSONDecodeError"

    (tmp_path / "data" / "wrong_root.json").write_text('{"cell_id": "C1"}', encoding="utf-8")
    res_root = read_kpis(tmp_path, "data/wrong_root.json")
    assert res_root["ok"] is False and res_root["error"] == "SchemaError"

    assert read_kpis(tmp_path, "../../.env")["error"] == "PermissionError"
    assert write_report(tmp_path, "../../.env", "x")["error"] == "PermissionError"


def test_project1_rag_ingest_and_query(tmp_path: Path):
    kb_src = Path(__file__).resolve().parent.parent / "knowledge_base"
    db_dir = tmp_path / "chroma_db"
    count = ingest_directory(kb_dir=kb_src, db_dir=db_dir)
    assert count > 0
    hits = retrieve_context("5G NR PRB threshold", db_dir=db_dir, top_k=2)
    assert len(hits) > 0
    ans = synthesize_answer("5G NR PRB threshold", hits, mock_llm=True)
    assert "Grounded Answer" in ans
