import json
import os
import re
from pathlib import Path
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env") # load the same settings for the app and indexer

MODEL = "@cf/baai/bge-small-en-v1.5"
POOLING = "cls"
DIMENSIONS = 384 # the embedding model returns 384 numbers per text
METRIC = "cosine" # compare vectors by the direction they point


class CloudflareConfigurationError(RuntimeError):
    pass


class CloudflareError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status # keep the status so the indexer can recognize a missing index


class CloudflareClient:
    def __init__(self, http, *, indexing=False):
        self.http = http
        account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
        token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
        if indexing: # only the indexing command can use the separate write token
            index_token = os.getenv("CLOUDFLARE_INDEX_TOKEN", "").strip()
            if index_token:
                token = index_token
        if not account_id or not token:
            raise CloudflareConfigurationError("Set CLOUDFLARE_ACCOUNT_ID and a Cloudflare API token in backend/.env.")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account_id): # catch a copied id with extra characters before calling the api
            raise CloudflareConfigurationError("CLOUDFLARE_ACCOUNT_ID must be the 32-character hex ID copied from Cloudflare.")

        self.account_url = f"https://api.cloudflare.com/client/v4/accounts/{quote(account_id, safe='')}"
        self.headers = {"Authorization": f"Bearer {token}"} # keep the token in request headers
        self.catalog_year = os.getenv("ROCKETBOT_CATALOG_YEAR", "2026-2027")
        self.index_name = os.getenv("CLOUDFLARE_VECTORIZE_INDEX", "rocketbot-catalog")
        self.indexes_url = "/vectorize/v2/indexes"
        self.index_url = f"{self.indexes_url}/{quote(self.index_name, safe='')}" # add the index name to the shared path

    def _request(self, method, path, **kwargs): # send cloudflare requests with the same auth and error handling
        try:
            response = self.http.request(method, f"{self.account_url}{path}", headers=self.headers, **kwargs)
        except httpx.RequestError as error:
            raise CloudflareError("Could not reach Cloudflare.") from error

        if response.is_error: # keep the status code without exposing the token or response body
            raise CloudflareError(f"Cloudflare {method} {path} returned HTTP {response.status_code}.", response.status_code)

        try:
            payload = response.json()
            if payload["success"] is True:
                return payload["result"]
        except (KeyError, TypeError, ValueError) as error:
            raise CloudflareError(f"Cloudflare {method} {path} returned an invalid response.") from error
        raise CloudflareError(f"Cloudflare {method} {path} reported a failure.")

    def embed(self, texts): # turn a list of texts into a list of vectors in the same order
        result = self._request("POST", f"/ai/run/{MODEL}", json={"text": texts, "pooling": POOLING})
        vectors = None
        if isinstance(result, dict):
            vectors = result.get("data")
        if not isinstance(vectors, list) or len(vectors) != len(texts): # each text needs one vector
            raise CloudflareError("Cloudflare returned an unexpected embedding count.")
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != DIMENSIONS: # a vector must fit the index
                raise CloudflareError("Cloudflare returned an unexpected embedding dimension.")
        return vectors

    def query(self, vector, *, top_k=4, return_metadata="all"): # let the evaluation request more matches
        body = {
            "vector": vector,
            "topK": top_k,
            "returnMetadata": return_metadata,
        }
        result = self._request("POST", f"{self.index_url}/query", json=body)
        matches = result.get("matches") if isinstance(result, dict) else None
        if not isinstance(matches, list):
            raise CloudflareError("Vectorize returned an unexpected search result.")
        return matches

    def get_by_ids(self, ids): # look up known record ids directly
        return self._request("POST", f"{self.index_url}/get_by_ids", json={"ids": ids})

    def ensure_index(self, *, create=False): # check that the index can store vectors from this model
        config = {"dimensions": DIMENSIONS, "metric": METRIC}
        try:
            index = self._request("GET", self.index_url)
        except CloudflareError as error:
            if error.status != 404 or not create: # only create the index when the caller asked and it is missing
                raise
            index = self._request(
                "POST", self.indexes_url, json={"name": self.index_name, "config": config}
            )

        index_config = index.get("config", {})
        for key, value in config.items():
            if index_config.get(key) != value:
                raise CloudflareError(f"Vectorize index {self.index_name} must use {DIMENSIONS} dimensions and {METRIC} similarity.")

    def upsert(self, vectors): # add new ids and replace existing ones with the same id
        lines = []
        for vector in vectors:
            lines.append(json.dumps(vector, ensure_ascii=False)) # cloudflare expects one object per line
        ndjson = "\n".join(lines)
        result = self._request(
            "POST",
            f"{self.index_url}/upsert",
            params={"unparsable-behavior": "error"},
            files={"vectors": ("vectors.ndjson", ndjson.encode("utf-8"), "application/x-ndjson")},
        )
        return result["mutationId"]
