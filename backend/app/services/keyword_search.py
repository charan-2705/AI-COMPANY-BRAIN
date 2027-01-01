"""Keyword rankings use the same row numbers as the snapshot's flat FAISS index."""
from collections import Counter, defaultdict
from heapq import nsmallest
from math import log1p
import re
from unicodedata import normalize


def _tokens(text):
    return re.findall(r"\w+", normalize("NFKC", text).casefold())


class BM25:
    def __init__(self, chunks):
        self.postings = defaultdict(list)
        self.lengths = []
        for row, chunk in enumerate(chunks):
            tokens = _tokens(chunk["text"])
            self.lengths.append(len(tokens))
            for term, count in Counter(tokens).items():
                self.postings[term].append((row, count))
        self.average_length = sum(self.lengths) / len(chunks) if chunks else 0

    def rank(self, query, limit):
        k1, b = 1.2, 0.75
        scores = defaultdict(float)
        for term in dict.fromkeys(_tokens(query)):
            matches = self.postings.get(term)
            if not matches:
                continue
            idf = log1p((len(self.lengths) - len(matches) + 0.5) / (len(matches) + 0.5))
            for row, frequency in matches:
                norm = 1 - b + b * self.lengths[row] / self.average_length
                scores[row] += idf * frequency * (k1 + 1) / (frequency + k1 * norm)
        return nsmallest(limit, scores, key=lambda row: (-scores[row], row))


def _fusion_scores(semantic, lexical):
    """Equal weights, one-based ranks. Prefer keyword hits on exact ties."""
    scores = defaultdict(float)
    for ranking in (lexical, semantic):
        for rank, row in enumerate(ranking, start=1):
            scores[row] += 1 / (60 + rank)
    return scores


def reciprocal_rank_fusion(semantic, lexical, limit):
    scores = _fusion_scores(semantic, lexical)
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def rerank(semantic, lexical, query, chunks, keyword_index, limit):
    """Rerank the bounded candidate union using coverage and exact token phrases.

    A bounded lexical bonus retains RRF as the primary relevance signal. No
    keyword hits means the semantic ranking is returned unchanged.
    """
    if not lexical:
        return semantic[:limit]
    terms = _tokens(query)
    if len(set(terms)) < 2:
        return reciprocal_rank_fusion(semantic, lexical, limit)

    weights = {
        term: log1p((len(chunks) - len(keyword_index.postings[term]) + 0.5)
                    / (len(keyword_index.postings[term]) + 0.5))
        for term in dict.fromkeys(terms) if term in keyword_index.postings
    }
    total = sum(weights.values())
    if not total:
        return reciprocal_rank_fusion(semantic, lexical, limit)
    phrase = " " + " ".join(terms) + " "
    scores = _fusion_scores(semantic, lexical)
    for row in scores:
        tokens = _tokens(chunks[row]["text"])
        present = set(tokens)
        coverage = sum(weight for term, weight in weights.items() if term in present) / total
        exact_phrase = phrase in (" " + " ".join(tokens) + " ")
        # At most one quarter of a rank-one RRF contribution. Strong
        # cross-retriever agreement remains more valuable than a phrase match.
        scores[row] += (0.25 / 61) * (0.8 * coverage + 0.2 * exact_phrase)
    return sorted(scores, key=scores.get, reverse=True)[:limit]
