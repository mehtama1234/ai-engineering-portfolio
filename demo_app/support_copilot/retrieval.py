"""Multi-tenant document ingestion and BM25 + dense-proxy RRF hybrid retrieval.

Strict tenant isolation: every tenant has an independent document dictionary,
inverted index statistics, and vector projection. Queries for tenant A never
inspect documents belonging to tenant B.
"""
from __future__ import annotations

import hashlib
import math
import re
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_VECTOR_DIM = 128


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _hash_feature(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    raw = int.from_bytes(digest, "big")
    bucket = raw % _VECTOR_DIM
    sign = 1.0 if ((raw >> 8) & 1) == 0 else -1.0
    return bucket, sign


def _embed_text(text: str) -> list[float]:
    """Deterministic zero-dependency hashed word + char-3gram L2-normalized vector."""
    vec = [0.0] * _VECTOR_DIM
    tokens = tokenize(text)
    if not tokens:
        return vec

    for tok in tokens:
        idx, sign = _hash_feature(f"w:{tok}")
        vec[idx] += sign * 1.5
        padded = f"^{tok}$"
        for i in range(max(0, len(padded) - 2)):
            tri = padded[i : i + 3]
            c_idx, c_sign = _hash_feature(f"c:{tri}")
            vec[c_idx] += c_sign * 0.5

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [v / norm for v in vec]
    return vec


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


@dataclass(frozen=True)
class TenantDocument:
    doc_id: str
    tenant_id: str
    title: str
    content: str
    tags: tuple[str, ...] = ()
    created_at: float = field(default_factory=time.time)
    tokens: tuple[str, ...] = ()
    term_freqs: dict[str, int] = field(default_factory=dict)
    embedding: tuple[float, ...] = ()

    def to_summary(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "tenant_id": self.tenant_id,
            "title": self.title,
            "tags": list(self.tags),
            "length_chars": len(self.content),
            "token_count": len(self.tokens),
            "created_at": round(self.created_at, 3),
        }


@dataclass(frozen=True)
class RetrievalHit:
    doc_id: str
    tenant_id: str
    title: str
    snippet: str
    bm25_score: float
    dense_score: float
    rrf_score: float
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "tenant_id": self.tenant_id,
            "title": self.title,
            "snippet": self.snippet,
            "bm25_score": round(self.bm25_score, 4),
            "dense_score": round(self.dense_score, 4),
            "rrf_score": round(self.rrf_score, 6),
            "tags": list(self.tags),
        }


class HybridTenantStore:
    """Thread-safe multi-tenant document store with BM25 + dense-proxy RRF search."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75, rrf_k: int = 60) -> None:
        self.k1 = k1
        self.b = b
        self.rrf_k = rrf_k
        self._lock = threading.RLock()
        self._tenants: dict[str, dict[str, TenantDocument]] = {}

    @staticmethod
    def _normalize_tenant(tenant_id: str) -> str:
        cleaned = tenant_id.strip().lower()
        if not cleaned or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", cleaned):
            raise ValueError(f"Invalid tenant_id: {tenant_id!r}")
        return cleaned

    def ingest_document(
        self,
        tenant_id: str,
        title: str,
        content: str,
        *,
        doc_id: str | None = None,
        tags: list[str] | tuple[str, ...] | None = None,
    ) -> TenantDocument:
        tenant = self._normalize_tenant(tenant_id)
        title_clean = title.strip()
        content_clean = content.strip()
        if not title_clean or not content_clean:
            raise ValueError("Both title and content must be non-empty")

        full_text = f"{title_clean}\n{content_clean}"
        toks = tuple(tokenize(full_text))
        tf = dict(Counter(toks))
        emb = tuple(_embed_text(full_text))
        tag_tuple = tuple(str(t).strip() for t in (tags or ()) if str(t).strip())

        with self._lock:
            bucket = self._tenants.setdefault(tenant, {})
            if not doc_id:
                digest = hashlib.sha256(f"{tenant}:{title_clean}:{len(bucket)}".encode("utf-8")).hexdigest()[:10]
                doc_id = f"doc-{digest}"
            doc = TenantDocument(
                doc_id=doc_id,
                tenant_id=tenant,
                title=title_clean,
                content=content_clean,
                tags=tag_tuple,
                tokens=toks,
                term_freqs=tf,
                embedding=emb,
            )
            bucket[doc_id] = doc
            return doc

    def delete_document(self, tenant_id: str, doc_id: str) -> bool:
        tenant = self._normalize_tenant(tenant_id)
        with self._lock:
            bucket = self._tenants.get(tenant)
            if not bucket or doc_id not in bucket:
                return False
            del bucket[doc_id]
            return True

    def list_documents(self, tenant_id: str) -> list[dict[str, Any]]:
        tenant = self._normalize_tenant(tenant_id)
        with self._lock:
            bucket = self._tenants.get(tenant, {})
            return [doc.to_summary() for doc in bucket.values()]

    def list_tenants(self) -> list[str]:
        with self._lock:
            return sorted(self._tenants.keys())

    def search(self, tenant_id: str, query: str, *, top_k: int = 3) -> list[RetrievalHit]:
        tenant = self._normalize_tenant(tenant_id)
        q_tokens = tokenize(query)
        q_vec = _embed_text(query)

        with self._lock:
            docs = list(self._tenants.get(tenant, {}).values())

        if not docs or not q_tokens:
            return []

        n_docs = len(docs)
        avgdl = sum(len(d.tokens) for d in docs) / max(1, n_docs)

        # Document frequencies strictly within this tenant's partition.
        df: dict[str, int] = {}
        unique_q = set(q_tokens)
        for term in unique_q:
            df[term] = sum(1 for d in docs if term in d.term_freqs)

        bm25_scores: dict[str, float] = {}
        dense_scores: dict[str, float] = {}

        for doc in docs:
            dl = len(doc.tokens)
            score = 0.0
            for term in q_tokens:
                freq = doc.term_freqs.get(term, 0)
                if freq <= 0:
                    continue
                term_df = df.get(term, 0)
                idf = math.log(1.0 + (n_docs - term_df + 0.5) / (term_df + 0.5))
                denom = freq + self.k1 * (1.0 - self.b + self.b * (dl / max(1.0, avgdl)))
                score += idf * (freq * (self.k1 + 1.0)) / denom
            bm25_scores[doc.doc_id] = score
            dense_scores[doc.doc_id] = max(0.0, _cosine(q_vec, list(doc.embedding)))

        bm25_ranked = sorted(docs, key=lambda d: (-bm25_scores[d.doc_id], d.doc_id))
        dense_ranked = sorted(docs, key=lambda d: (-dense_scores[d.doc_id], d.doc_id))

        bm25_rank = {d.doc_id: rank + 1 for rank, d in enumerate(bm25_ranked)}
        dense_rank = {d.doc_id: rank + 1 for rank, d in enumerate(dense_ranked)}

        hits: list[RetrievalHit] = []
        for doc in docs:
            b_score = bm25_scores[doc.doc_id]
            d_score = dense_scores[doc.doc_id]
            if b_score <= 0.0 and d_score <= 0.05:
                continue
            rrf = (1.0 / (self.rrf_k + bm25_rank[doc.doc_id])) + (1.0 / (self.rrf_k + dense_rank[doc.doc_id]))
            snippet = doc.content[:240] + ("..." if len(doc.content) > 240 else "")
            hits.append(
                RetrievalHit(
                    doc_id=doc.doc_id,
                    tenant_id=doc.tenant_id,
                    title=doc.title,
                    snippet=snippet,
                    bm25_score=b_score,
                    dense_score=d_score,
                    rrf_score=rrf,
                    tags=doc.tags,
                )
            )

        hits.sort(key=lambda h: (-h.rrf_score, -h.bm25_score, h.doc_id))
        return hits[: max(1, top_k)]


def seed_demo_tenants(store: HybridTenantStore) -> None:
    """Populate realistic multi-tenant support runbooks for interactive demos."""
    store.ingest_document(
        "acme-cloud",
        "Acme SSO SAML Rotation Runbook",
        (
            "Rotate the Acme SAML signing certificate every 90 days in Admin Console -> Security -> SAML. "
            "Upload the new X.509 certificate before removing the expiring cert to prevent login lockouts. "
            "Escalation contact: oncall-sso@acme-cloud.example (internal escalation ticket SLA: 15 minutes)."
        ),
        doc_id="acme-sso-01",
        tags=["sso", "saml", "security"],
    )
    store.ingest_document(
        "acme-cloud",
        "Acme GPU Quota & Rate Limit Policy",
        (
            "Enterprise workspaces default to 120 requests per minute on inference endpoints and 4M tokens per day. "
            "Burst spikes above 120 RPM return HTTP 429 with Retry-After headers. "
            "Open a support ticket with category quota-increase to raise limits."
        ),
        doc_id="acme-quota-02",
        tags=["quota", "rate-limit", "inference"],
    )
    store.ingest_document(
        "globex-fin",
        "Globex Wire Settlement Cutoff Schedule",
        (
            "Same-day Fedwire settlements for Globex Treasury close at 16:30 EST. "
            "Transfers submitted after 16:30 EST queue for the next business day settlement window. "
            "Reconciliation reports export in ISO 20022 XML format at 19:00 EST."
        ),
        doc_id="globex-wire-01",
        tags=["treasury", "wire", "settlement"],
    )
    store.ingest_document(
        "globex-fin",
        "Globex Audit Retention & Vault Policy",
        (
            "Globex compliance requires 7-year immutable WORM retention for all ledger exports. "
            "Access keys must rotate quarterly; never paste live credentials into support tickets."
        ),
        doc_id="globex-audit-02",
        tags=["compliance", "audit", "retention"],
    )
