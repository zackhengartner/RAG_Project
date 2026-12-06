import os
import re
from dataclasses import dataclass
from functools import lru_cache

import httpx

from backend.rag.keyword import BM25, rank_hybrid
from backend.services.cloudflare_client import CloudflareClient, CloudflareConfigurationError
from ingestion.index_catalog import CATALOG_PATH, read_catalog

COURSE_CODE = re.compile(r"\bEECS[\s-]*(\d{4})\b", re.IGNORECASE) # match codes with or without spaces or dashes
CATALOG_YEAR = re.compile(r"\b(20\d{2})\s*[-–—]\s*(20\d{2})\b") # capture both years in a range
QUERY_PREFIX = "Represent this sentence for searching relevant passages: " # tell the embedding model this text is a search query
HYBRID_CANDIDATES = 25
CHAT_RESULTS = 4


@dataclass(frozen=True) # give the retrieved text and its source fields names
class CatalogRecord:
    title: str
    url: str
    catalog_year: str
    content: str


@lru_cache(maxsize=1)
def load_keyword_catalog(year):
    try:
        records = read_catalog(CATALOG_PATH, year)
    except (OSError, ValueError) as error:
        raise CloudflareConfigurationError("Generate ingestion/catalog.jsonl before enabling hybrid retrieval.") from error
    return records, BM25(records) # build the keyword index once per process


def hybrid_matches(client, question, course_ids):
    records, keyword_index = load_keyword_catalog(client.catalog_year)
    for course_id in course_ids:
        if course_id not in records:
            return [] # keep abstaining on unknown eecs codes

    vector = client.embed([f"{QUERY_PREFIX}{question}"])[0]
    matches = client.query(vector, top_k=HYBRID_CANDIDATES, return_metadata="none")
    semantic_ids = [match["id"] for match in matches if match["id"] in records]
    keyword_ids = keyword_index.search(question, top_k=HYBRID_CANDIDATES)
    ranked_ids = rank_hybrid(question, semantic_ids, keyword_ids, records, client.catalog_year, keyword_index)
    top_ids = ranked_ids[:CHAT_RESULTS]
    if not top_ids:
        return []

    by_id = {}
    for match in client.get_by_ids(top_ids):
        by_id[match["id"]] = match
    return [by_id[record_id] for record_id in top_ids if record_id in by_id] # keep the ranking when fetching source text


def retrieve_catalog_records(question):
    with httpx.Client(timeout=20.0) as http:
        client = CloudflareClient(http)
        for start, end in CATALOG_YEAR.findall(question): # check any catalog year the student names
            if f"{start}-{end}" != client.catalog_year:
                return [] # the configured index covers one catalog year

        ids = []
        for code in COURSE_CODE.findall(question): # use the same ids the catalog exporter made
            record_id = f"{client.catalog_year}:course:eecs-{code}"
            if record_id not in ids: # a question can repeat the same code
                ids.append(record_id)

        if os.getenv("ROCKETBOT_RETRIEVAL", "semantic") == "hybrid":
            matches = hybrid_matches(client, question, ids)
        elif ids: # an exact course code can skip embedding and vector search
            matches = client.get_by_ids(ids)
            found_ids = set()
            for match in matches:
                found_ids.add(match["id"])
            if found_ids != set(ids):
                return [] # only answer when the index has every course the question names
        else:
            vectors = client.embed([f"{QUERY_PREFIX}{question}"]) # we sent one question, so use the first vector
            matches = client.query(vectors[0])

    records = []
    for match in matches:
        metadata = match["metadata"]
        if metadata["catalog_year"] == client.catalog_year: # only use records for the configured year
            record = CatalogRecord(
                title=metadata["title"],
                url=metadata["url"],
                catalog_year=metadata["catalog_year"],
                content=metadata["content"],
            )
            records.append(record)
    return records
