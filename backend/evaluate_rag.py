"""Run from backend with python evaluate_rag.py. Uses only synthetic data."""
import argparse
import json
import math
import os
import platform
import re
from pathlib import Path
from statistics import mean, median
from time import perf_counter

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["OLLAMA_MODEL"] = "qwen3:4b"

from app.services.embedding_service import MODEL_ID, create_embeddings
from app.services.keyword_search import BM25, reciprocal_rank_fusion, rerank
from app.services.llm_service import ask_llm
from app.services.prompt_service import build_prompt
from app.services.rag_service import grounded_reply
from app.services.vector_store import VectorStore

METHODS = ("faiss", "bm25", "hybrid", "reranked")
DATA = Path(__file__).with_name("rag_cases.json")


def retrieve(method, query, store, keywords):
    if method != "bm25":
        vector = create_embeddings([{"text": query}])[0]
        semantic = [c["document_id"] for c in store.search(vector, k=10)]
        if method == "faiss":
            return semantic[:3]
    lexical = keywords.rank(query, 10)
    if method == "bm25":
        return lexical[:3]
    if method == "hybrid":
        return reciprocal_rank_fusion(semantic, lexical, 3)
    return rerank(semantic, lexical, query, store.chunks, keywords, 3)


def matches(text, expected):
    # A verbatim excerpt can include a policy ID such as HR-12.
    normalized = " ".join(re.sub(r"\b[A-Z]+-\d+\b", "", text).casefold().split())
    return (bool(re.search(r"\b" + re.escape(expected) + r"\b", normalized))
            and re.findall(r"\d+", normalized) == [expected.split()[0]])


def score(reply, gold, expected):
    citations = reply["citations"]
    if gold is None:
        abstained = not citations and reply["answer"].startswith("The information is not available")
        return dict(correct=abstained, hallucination=not abstained)
    supported = bool(citations) and all(
        c["filename"] == gold and matches(c["excerpt"], expected) for c in citations)
    return dict(correct=matches(reply["answer"], expected), citation_ok=supported)


def summarize(rows):
    known = [r for r in rows if r["gold"]]
    unknown = [r for r in rows if not r["gold"]]
    return {
        "recall@1": mean(r["rank"] == 1 for r in known),
        "recall@3": mean(bool(r["rank"]) for r in known),
        "mrr@3": mean(1 / r["rank"] if r["rank"] else 0 for r in known),
        "answer_accuracy": mean(r["correct"] for r in rows),
        "citation_accuracy": mean(r["citation_ok"] for r in known),
        "hallucinations": sum(r["hallucination"] for r in unknown),
        "median_retrieval_ms": median(r["retrieval_ms"] for r in rows),
        "median_total_ms": median(r["total_ms"] for r in rows),
    }


def main():
    data = json.loads(DATA.read_text())
    chunks = [dict(document_id=i, filename=name, text=name + ": " + text, chunk=1, page=1)
              for i, (name, text) in enumerate(data["documents"].items())]
    store = VectorStore()
    store.add(create_embeddings(chunks), chunks)
    keywords = BM25(chunks)
    ask_llm(build_prompt("What is the sample count?", [{"text": "Sample count is 5."}]))
    rows = []
    for i, (question, gold, expected) in enumerate(data["cases"]):
        if gold and not matches(data["documents"][gold], expected):
            raise ValueError(gold)
        offset = i % len(METHODS)
        for method in METHODS[offset:] + METHODS[:offset]:
            start = perf_counter()
            indices = retrieve(method, question, store, keywords)
            hits = [chunks[j] for j in indices]
            elapsed = perf_counter() - start
            result = ask_llm(build_prompt(question, hits))
            reply = grounded_reply(result, hits)
            total = perf_counter() - start
            names = [c["filename"] for c in hits]
            rows.append(dict(method=method, question=question, gold=gold, hits=names,
                             rank=names.index(gold) + 1 if gold in names else None,
                             retrieval_ms=round(elapsed * 1000, 3), total_ms=round(total * 1000, 3),
                             reply=reply, **score(reply, gold, expected)))
        print(i + 1, "of", len(data["cases"]), flush=True)
    save_report(rows)


def save_report(rows):
    summary = {m: summarize([r for r in rows if r["method"] == m]) for m in METHODS}
    report = dict(python=platform.python_version(), embedding=MODEL_ID,
                  model=os.environ["OLLAMA_MODEL"], summary=summary, rows=rows)
    Path("rag_results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


def verify():
    """Replay scoring from recorded outputs without retrieval or generation."""
    data = json.loads(DATA.read_text())
    report = json.loads(DATA.with_name("rag_results.json").read_text())
    documents = data["documents"]
    cases = {q: (gold, expected) for q, gold, expected in data["cases"]}
    pending = {(method, q) for method in METHODS for q in cases}
    if len(cases) != len(data["cases"]):
        raise ValueError("Duplicate question")
    for row in report["rows"]:
        key = row["method"], row["question"]
        pending.remove(key)
        gold, expected = cases[row["question"]]
        if gold and not matches(documents[gold], expected):
            raise ValueError("Invalid gold label")
        hits = row["hits"]
        if len(set(hits)) != len(hits) or len(hits) > 3 or not set(hits) <= documents.keys():
            raise ValueError("Invalid recorded hits")
        rank = hits.index(gold) + 1 if gold in hits else None
        reply = row["reply"]
        for cite in reply["citations"]:
            name = cite["filename"]
            if (name not in hits or cite["document_id"] != list(documents).index(name)
                    or cite["page"] != 1 or cite["chunk"] != 1
                    or cite["excerpt"] not in name + ": " + documents[name]):
                raise ValueError("Invalid citation")
        fields = dict(gold=gold, rank=rank, **score(reply, gold, expected))
        if any(row[k] != v for k, v in fields.items()):
            raise ValueError("Recorded score mismatch")
        if not 0 <= row["retrieval_ms"] <= row["total_ms"] < math.inf:
            raise ValueError("Invalid timing")
    rows = report["rows"]
    if pending or report["summary"] != {
        m: summarize([r for r in rows if r["method"] == m]) for m in METHODS
    }:
        raise ValueError("Incomplete or inconsistent report")
    print(f"Verified {len(rows)} recorded rows and {len(METHODS)} summaries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="Check the saved report offline")
    if parser.parse_args().verify:
        verify()
    else:
        main()
