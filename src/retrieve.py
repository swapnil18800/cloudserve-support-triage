"""Retrieve: find the documentation passages that bear on a ticket.

Chunking decision. Every article has the same four sections (Symptoms,
Common causes, Resolution, Notes). Each section is one passage, prefixed with
the article title, and the numbered resolution steps are never split. Measured
on the development tickets this found the right article first 89% of the time,
against 87% for whole articles, and it lets a citation point at the exact
section a claim came from. See docs/decisions.md.

Passage ids look like DOC-DEPLOY-001#resolution and always resolve back to
the corpus through `get_passage`.
"""

import json
import re
from functools import lru_cache
from typing import Optional

from pydantic import BaseModel

from src import config
from src.embedder import embed

COLLECTION = "cloudserve_docs"


class Passage(BaseModel):
    passage_id: str
    doc_id: str
    title: str
    section: str
    text: str
    score: float = 0.0
    expanded: bool = False  # added for context, did not itself clear the threshold


def chunk_document(doc: dict) -> list[Passage]:
    """One passage per '## ' section. An article with no sections is one passage."""
    doc_id = str(doc.get("doc_id", "")).strip()
    title = str(doc.get("title", "")).strip()
    content = str(doc.get("content", ""))
    parts = re.split(r"^## ", content, flags=re.MULTILINE)[1:]
    if not parts:
        return [Passage(passage_id=f"{doc_id}#full", doc_id=doc_id, title=title, section="full", text=content.strip())]
    passages = []
    for part in parts:
        name, _, body = part.partition("\n")
        section = name.strip().lower().replace(" ", "_")
        passages.append(
            Passage(
                passage_id=f"{doc_id}#{section}",
                doc_id=doc_id,
                title=title,
                section=section,
                text=body.strip(),
            )
        )
    return passages


@lru_cache(maxsize=1)
def load_passages() -> dict[str, Passage]:
    docs = json.loads(config.DOCS_PATH.read_text(encoding="utf-8"))
    passages = [p for doc in docs for p in chunk_document(doc)]
    return {p.passage_id: p for p in passages}


def get_passage(passage_id: str) -> Optional[Passage]:
    """Resolve a citation back to the real corpus. None if it does not exist."""
    return load_passages().get(passage_id)


def _embedding_text(p: Passage) -> str:
    return f"{p.title}\n{p.section.replace('_', ' ')}: {p.text}"


@lru_cache(maxsize=1)
def _collection():
    """Open the Chroma collection, building it if it is missing or out of date."""
    import chromadb

    config.CHROMA_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(config.CHROMA_PATH))
    collection = client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    passages = load_passages()
    if collection.count() != len(passages):
        client.delete_collection(COLLECTION)
        collection = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
        items = list(passages.values())
        collection.add(
            ids=[p.passage_id for p in items],
            embeddings=embed([_embedding_text(p) for p in items]).tolist(),
            metadatas=[{"doc_id": p.doc_id, "section": p.section} for p in items],
        )
    return collection


def build_index() -> int:
    """Build the index now rather than on the first ticket. Returns passage count."""
    return _collection().count()


def search(text: str, top_k: Optional[int] = None, min_score: Optional[float] = None) -> list[Passage]:
    """Ranked passages with scores between 0 and 1.

    Anything under the relevance threshold is dropped, so the result can be
    empty. Empty is a valid answer: it means "nothing in the documentation is
    close enough", and the router escalates on it.
    """
    top_k = config.RETRIEVAL_TOP_K if top_k is None else top_k
    min_score = config.RELEVANCE_THRESHOLD if min_score is None else min_score
    if not text or not text.strip():
        return []

    result = _collection().query(query_embeddings=embed([text]).tolist(), n_results=max(top_k, 1))
    passages = load_passages()
    found = []
    for passage_id, distance in zip(result["ids"][0], result["distances"][0]):
        score = round(1.0 - float(distance), 4)  # cosine distance -> similarity
        if score < min_score or passage_id not in passages:
            continue
        found.append(passages[passage_id].model_copy(update={"score": score}))
    return found


def query_for(text: str, channel: str = "", intent: str = "") -> str:
    """The search query. Short chat tickets have no subject, so the predicted topic is added.

    Cross-validated on the development tickets this recovered two answerable tickets
    and widened no fairness gap by more than a point (evaluation/cv.py, variant short_query).
    """
    if channel == "chat" and intent and len((text or "").split()) < 20:
        return f"{text}\n{intent.replace('_', ' ')}"
    return text


def doc_ids(passages: list[Passage]) -> list[str]:
    """Article ids in ranked order, without repeats."""
    seen: list[str] = []
    for p in passages:
        if p.doc_id not in seen:
            seen.append(p.doc_id)
    return seen


def expand_to_articles(passages: list[Passage], max_articles: Optional[int] = None) -> list[Passage]:
    """The context the model sees: the matched sections, then the rest of their articles.

    The threshold decides whether there is documentation for a ticket. Once it
    has, the model needs the whole article: a ticket that matched only an
    article's Notes or Symptoms section was otherwise drafted without the
    Resolution steps, and the model rightly said it could not answer. Articles
    are about 1,100 characters, so this costs little. Only the top
    `max_articles` articles are expanded.
    """
    max_articles = config.CONTEXT_ARTICLES if max_articles is None else max_articles
    context = list(passages)
    have = {p.passage_id for p in passages}
    for doc_id in doc_ids(passages)[:max_articles]:
        for passage in load_passages().values():
            if passage.doc_id == doc_id and passage.passage_id not in have:
                context.append(passage.model_copy(update={"score": 0.0, "expanded": True}))
                have.add(passage.passage_id)
    return context
