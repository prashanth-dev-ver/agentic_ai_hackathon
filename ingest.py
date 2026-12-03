"""Split knowledge-base documents into chunks and save 5G NR SLA rules to ChromaDB."""

from __future__ import annotations

import argparse
from pathlib import Path
import chromadb

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_KB_DIR = BASE_DIR / "knowledge_base"
DEFAULT_DB_DIR = Path.cwd() / "chroma_db"


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping character chunks."""
    clean = " ".join(text.split())
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]

    step = max(1, chunk_size - overlap)
    chunks: list[str] = []
    for start in range(0, len(clean), step):
        piece = clean[start : start + chunk_size].strip()
        if piece:
            chunks.append(piece)
        if start + chunk_size >= len(clean):
            break
    return chunks


def ingest_directory(
    kb_dir: Path = DEFAULT_KB_DIR,
    db_dir: Path = DEFAULT_DB_DIR,
    collection_name: str = "ece_knowledge",
    chunk_size: int = 500,
    overlap: int = 50,
) -> int:
    """Save .md, .txt, and .pdf files into ChromaDB with idempotent upsert."""
    db_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(db_dir))
    collection = client.get_or_create_collection(collection_name)

    docs, ids, metas = [], [], []
    if kb_dir.is_dir():
        for path in sorted(kb_dir.glob("*")):
            if path.suffix.lower() not in {".md", ".txt", ".pdf"} or not path.is_file():
                continue
            if path.suffix.lower() == ".pdf":
                if PdfReader is None:
                    continue
                reader = PdfReader(str(path))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
            else:
                text = path.read_text(encoding="utf-8")
            for idx, chunk in enumerate(chunk_text(text, chunk_size=chunk_size, overlap=overlap)):
                docs.append(chunk)
                ids.append(f"{path.name}::chunk_{idx}")
                metas.append({"source": path.name, "chunk_index": idx})

    if docs:
        collection.upsert(documents=docs, ids=ids, metadatas=metas)
    return collection.count()


def ingest_domain_kb(data_dir: Path | None = None, db_dir: Path | None = None) -> int:
    """Save 5G NR SLA rules from data/*.md into ChromaDB safely."""
    data_dir = data_dir or (BASE_DIR / "data")
    target_db = db_dir or (Path.cwd() / "chroma_db")
    target_db.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(target_db))
    col = client.get_or_create_collection("nr_specs")
    docs, ids, metas = [], [], []
    if data_dir.is_dir():
        for p in sorted(data_dir.glob("*.md")):
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines()):
                clean = line.strip()
                if len(clean) > 10:
                    docs.append(clean)
                    ids.append(f"{p.name}::{i}")
                    metas.append({"source": p.name})
    if docs:
        col.upsert(documents=docs, ids=ids, metadatas=metas)
    return col.count()


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest ECE knowledge base into ChromaDB.")
    parser.add_argument("--kb-dir", type=Path, default=DEFAULT_KB_DIR)
    parser.add_argument("--db-dir", type=Path, default=DEFAULT_DB_DIR)
    args = parser.parse_args()

    total = ingest_directory(args.kb_dir, args.db_dir)
    nr_total = ingest_domain_kb(BASE_DIR / "data", args.db_dir)
    print(f"Ingestion complete. 'ece_knowledge'={total} chunks, 'nr_specs'={nr_total} rules.")


if __name__ == "__main__":
    main()
