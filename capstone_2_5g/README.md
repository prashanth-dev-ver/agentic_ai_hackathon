# Capstone 2 — 5G NR gNodeB Radio Triage Agent

Checks 5G FR1 Band n78 cell KPIs against PRB, SINR, and BLER thresholds, moves broken rows to quarantine, and recalls AAR rules across runs.

## Run on Windows PowerShell (`uv`)
Create a `.env` file in the repo root with `GEMINI_API_KEY=your_key`, then run:
```powershell
uv sync
uv run python ingest.py
uv run python agent.py --mock-llm
uv run python agent.py
uv run pytest test_tools.py -v
```

## Day 4 Mandatory Extensions (Required for Originality Score)
1. **Expand `data/`**: Add 10+ realistic Band n78 cell KPI records to `gnb_kpis.json` (covering PRB saturation, neighbor-cell interference, and HARQ/BLER spikes) plus 1 new `.md` radio planning spec (e.g., MCS selection or antenna tilt policy).
2. **Add 2 Custom Registered Tools in `tools.py` (`TOOL_REGISTRY`)** — ideas (define your own spec using C-S-F-V):
   - `estimate_spectral_efficiency(workdir, sinr_db, bandwidth_mhz, prb_pct)` — estimate Shannon-bounded cell throughput and flag capacity bottlenecks, guarding non-numeric/NaN values.
   - `recommend_rf_mitigation(workdir, cell_record)` — map KPI fault combinations to concrete 3GPP actions (load balancing, tilt adjustment, MCS step-down).
3. **Hardening & Custom Unit Tests**: Verify `read_kpis`, `list_dir`, and `write_report` reject `"NaN"`, `Inf`, wrong root JSON types, and `../../` path escapes cleanly; add custom tests in `test_tools.py`.
