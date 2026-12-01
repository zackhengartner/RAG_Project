import argparse
import json
from pathlib import Path
from time import monotonic, sleep

import httpx

from backend.services.cloudflare_client import CloudflareClient, CloudflareConfigurationError, CloudflareError, MODEL, POOLING

CATALOG_PATH = Path(__file__).with_name("catalog.jsonl")
BATCH_SIZE = 16 # check and embed a few records at a time
UPLOAD_BATCH_SIZE = 256 # group uploads so the index has fewer requests to process


def read_catalog(path, catalog_year): # read and validate the catalog before sending anything to cloudflare
    required = ["id", "category", "title", "catalog_year", "url", "content"]
    records = {}
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip(): # let the file contain empty lines
                continue

            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError(f"Missing catalog fields on line {line_number}.")
            for key in required:
                value = record.get(key)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Missing catalog fields on line {line_number}.")
            if record["catalog_year"] != catalog_year: # keep the index limited to its configured year
                raise ValueError(f"Catalog year on line {line_number} must be {catalog_year}.")

            record_id = record.pop("id") # vectorize takes the id separately from the metadata
            if len(record_id.encode("utf-8")) > 64 or record_id in records:
                raise ValueError(f"Duplicate or oversized record ID on line {line_number}: {record_id}")

            record["embedding_model"] = MODEL # save enough information to tell when a vector can be reused
            record["embedding_pooling"] = POOLING
            metadata_bytes = json.dumps(record, ensure_ascii=False).encode("utf-8")
            if len(metadata_bytes) > 10 * 1024: # check the byte limit before uploading the record
                raise ValueError(f"Record {record_id} exceeds Vectorize's 10 KiB metadata limit.")
            records[record_id] = record

    if not records:
        raise ValueError(f"No records found in {path}.")
    return records


def wait_until_visible(client, pending):
    deadline = monotonic() + 180 # give cloudflare up to three minutes to make the updates visible
    while pending and monotonic() < deadline:
        ids = list(pending) # make a copy so we can remove finished ids from the dictionary
        for start in range(0, len(ids), BATCH_SIZE):
            for item in client.get_by_ids(ids[start:start + BATCH_SIZE]):
                if item["metadata"] == pending[item["id"]]: # make sure we see the new metadata, not the old record
                    del pending[item["id"]]
        if pending:
            sleep(5) # give vectorize time to process the uploads before checking again

    if pending:
        raise CloudflareError(f"Vectorize still has {len(pending)} vectors pending. Rerun the command to check them.")


def vector_is_reusable(previous, metadata):
    if not previous.get("values"):
        return False # there is no stored vector to reuse

    old_metadata = previous.get("metadata", {})
    for key in ("title", "content", "embedding_model", "embedding_pooling"):
        if old_metadata.get(key) != metadata[key]:
            return False # changing the text or how it was embedded requires a new vector
    return True # citation changes can use the existing vector


def index_catalog(client, records):
    ids = list(records)
    embedded = 0
    uploads = []
    for start in range(0, len(ids), BATCH_SIZE): # check the current index in small batches
        batch_ids = ids[start:start + BATCH_SIZE]
        existing = {}
        for item in client.get_by_ids(batch_ids):
            existing[item["id"]] = item # make each existing record easy to find by id

        texts = []
        needs_vector = []
        for record_id in batch_ids:
            metadata = records[record_id]
            previous = existing.get(record_id, {})
            if previous.get("metadata") == metadata:
                continue # the index already has this exact version

            upload = {"id": record_id, "metadata": metadata}
            if vector_is_reusable(previous, metadata):
                upload["values"] = previous["values"]
            else:
                texts.append(f"{metadata['title']}\n{metadata['content']}")
                needs_vector.append(upload) # remember which record needs each vector
            uploads.append(upload)

        if texts:
            vectors = client.embed(texts)
            for upload, vector in zip(needs_vector, vectors, strict=True): # pair each record with its new vector
                upload["values"] = vector
            embedded += len(texts)

    for start in range(0, len(uploads), UPLOAD_BATCH_SIZE): # send the finished records to vectorize
        client.upsert(uploads[start:start + UPLOAD_BATCH_SIZE])
    if uploads:
        print(f"Cloudflare accepted {len(uploads)} vectors. Waiting for the index to make them searchable.", flush=True)
        pending = {}
        for item in uploads:
            pending[item["id"]] = item["metadata"]
        wait_until_visible(client, pending)
    return embedded, len(uploads)


def main():
    parser = argparse.ArgumentParser(description="Embed the RocketBot catalog and add it to Cloudflare Vectorize.")
    parser.add_argument("--input", type=Path, default=CATALOG_PATH)
    parser.add_argument("--create-index", action="store_true", help="Create the configured index if it does not exist.")
    args = parser.parse_args()

    try:
        with httpx.Client(timeout=30.0) as http:
            client = CloudflareClient(http, indexing=True)
            records = read_catalog(args.input, client.catalog_year)
            client.ensure_index(create=args.create_index) # create the index only when requested
            embedded, updated = index_catalog(client, records)
    except (CloudflareConfigurationError, CloudflareError, OSError, ValueError) as error:
        parser.exit(1, f"Indexing failed: {error}\n")

    print(f"{client.index_name}: {embedded} embedded, {updated} uploaded, {len(records) - updated} unchanged.")


if __name__ == "__main__":
    main()
