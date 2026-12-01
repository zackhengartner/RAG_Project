import re
from dataclasses import dataclass

import httpx

from backend.services.cloudflare_client import CloudflareClient

COURSE_CODE = re.compile(r"\bEECS[\s-]*(\d{4})\b", re.IGNORECASE) # match codes with or without spaces or dashes
CATALOG_YEAR = re.compile(r"\b(20\d{2})\s*[-–—]\s*(20\d{2})\b") # capture both years in a range
QUERY_PREFIX = "Represent this sentence for searching relevant passages: " # tell the embedding model this text is a search query


@dataclass(frozen=True) # give the retrieved text and its source fields names
class CatalogRecord:
    title: str
    url: str
    catalog_year: str
    content: str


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

        if ids: # an exact course code can skip embedding and vector search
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
