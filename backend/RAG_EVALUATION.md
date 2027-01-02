# Local RAG benchmark

## Verify the published numbers

From `backend`, use the existing backend environment and run
`python evaluate_rag.py --verify`. This read-only check needs no model server.
It checks one record per method and question, derives gold ranks from saved
hits, checks citation provenance against synthetic text, scores the saved
replies again and compares every summary including the latency medians.
It cannot independently reproduce the retrieved lists, model output or wall
times. The recorded run used Python 3.12.10.

## Run a new benchmark

From backend, run `python evaluate_rag.py` in the existing backend environment.
Start local Ollama with qwen3:4b installed and cache all-MiniLM-L6-v2 first.
The script uses offline embeddings and the application Ollama client. It overwrites
rag_results.json after a complete run. No database, chat history or uploads are used.

rag_cases.json contains 16 synthetic one-chunk policies. Each case lists the
question, gold policy ID and required quantity with units. Two nulls indicate
an unsupported request. The ID is prepended to the document text for lookup.
Each method receives the same 12 answerable and 4 unsupported questions.
This is a small diagnostic set, not a representative estimate of production quality.

## Method

Use the application FAISS L2 store, BM25, equal-weight RRF and existing
coverage/phrase reranker. Hybrid variants fuse up to ten candidates per
retriever. Send up to three chunks to the same Qwen prompt and grounding
checks for every method, including empty retrievals. Rotate method order by
question. Score the user-visible reply after evidence validation.

- Recall@K is the fraction of answerable queries with the gold chunk in the first K.
- MRR@3 averages reciprocal gold rank over answerable queries, with zero for misses.
- Answer accuracy counts correct quantities with units and correct abstentions
  across all 16. It is a strict string-based proxy, not semantic entailment.
- Citation accuracy requires at least one citation and every citation to point
  to the gold policy with the required quantity in its verified quote. Missing
  citations count as failures on answerable questions.
- Hallucinations count any non-abstention on the four unsupported queries.
  This measures false answers after grounding, not raw model behavior.
- Latencies are wall-clock medians over 16 individual calls per method. Retrieval
  includes query embedding where applicable. Total also includes prompt construction,
  local Ollama model checks, generation and grounding. Indexing, one warm-up
  generation, scoring, database and HTTP application routing are excluded.
  Timing includes natural Ollama cache effects and varies with hardware and load.

## Interpretation and limitations

Each supported question has one gold document. Recall is therefore a hit
rate over 12 questions. A single hit changes recall by 8.33 percentage points.
The four unsupported questions contribute to answer accuracy and latency only
among the aggregate rates, and get a separate false-answer count. Abstention
requires no citations and an answer starting with "The information is not available".
Zero errors on four cases gives little evidence about other hallucination risks.

For answers and quoted evidence, remove uppercase policy IDs such as HR-12,
fold case and collapse whitespace. Require the exact number and unit phrase
with word boundaries and exactly one number. Score answers independently of
citations. A correct paraphrase can fail and a negated statement can pass.
The saved replies were rescored after correcting the handling of policy IDs.

The short, English, single-fact policies bypass parsing and chunking. This
set does not test long documents, multiple supporting sources, conversations,
permissions or real user traffic. All methods share the same questions.
There is one measurement per pair, no uncertainty estimate and no guarantee
of identical model outputs across runs. The single warm-up uses a separate
prompt. No model warm-up time is included in the reported medians.

## Recorded run

Upstream 5ed5141, Windows, Intel i5-13420H, FAISS CPU 1.16.1, torch 2.16.0+cpu,
sentence-transformers 6.3.0, all-MiniLM-L6-v2 revision
1110a243fdf4706b3f48f1d95db1a4f5529b4d41, Ollama 0.40.26,
qwen3:4b ID 359d7dd4bcda. See rag_results.json for individual outcomes.
The scorer ignores policy IDs in quotes and answers before checking numbers.

| Method | R@1 | R@3 | MRR@3 | Answers | Citations | False answers | Retrieval ms | Total ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FAISS | 12/12 | 12/12 | 1.000 | 15/16 | 12/12 | 0/4 | 12.231 | 1857 |
| BM25 | 7/12 | 11/12 | 0.750 | 14/16 | 11/12 | 0/4 | 0.033 | 1820 |
| Hybrid | 10/12 | 11/12 | 0.875 | 14/16 | 11/12 | 0/4 | 12.404 | 1856 |
| Reranked | 10/12 | 11/12 | 0.875 | 14/16 | 11/12 | 0/4 | 11.457 | 1801 |

All methods returned "23" to a question asking how many days. The strict
scorer rejects this because "days" is missing, even though the number is
correct. Only FAISS retrieved the rail reimbursement policy in the top three
for "train fare cap". Reranking did not improve aggregate scores here.
Single-run timing differences are too small to establish a generation speed advantage.
