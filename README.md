# Agentic AI Hackathon — Vector RAG & 5G NR Radio Triage

Repository combining **Project 1 (Day 2 Vector RAG)** and **Capstone 2 (5G NR gNodeB Radio Triage Agent)** with hardened fault-injection handling, ChromaDB episodic memory, and Gemini integration.

## Project Structure
- `ingest.py` / `query.py` / `knowledge_base/` — Project 1 Vector RAG pipeline (`ece_knowledge` collection)
- `capstone_2_5g/` — 5G NR gNodeB Radio Triage ReAct agent (`agent.py`, `tools.py`, `ingest.py`, `memory.py`, `test_tools.py`, `data/`)
- `pyproject.toml` — Dependencies (`chromadb`, `pypdf`, `python-dotenv`, `requests`, `pytest`)

## Run on Windows PowerShell (`uv`)
Create a `.env` file in the repo root with `GEMINI_API_KEY=your_key`, then run:
```powershell
uv sync
uv run python ingest.py
uv run python query.py "What is the 5G NR PRB congestion threshold?" --mock-llm
uv run python capstone_2_5g/agent.py --mock-llm
uv run python capstone_2_5g/agent.py
uv run pytest capstone_2_5g/test_tools.py -v
```

## Run with Conda (`t_flow`)
```bash
conda run -n t_flow python ingest.py
PYTHONPATH=. conda run -n t_flow python -m pytest capstone_2_5g/test_tools.py -v
```
