"""Compare every retrieval method on the development, validation, and test question sets.

Methods
- semantic: Cloudflare Vectorize cosine search (bge-small-en-v1.5)
- bm25: keyword search over the local catalog export
- rrf: plain reciprocal rank fusion of semantic + bm25
- hybrid: the production ranking (rrf + named course/program/plan matching)
- hybrid_rerank: hybrid, then bge-reranker-base reorders the top 10
- hybrid_small_chunks: hybrid over the catalog plus one extra record per plan term
  (semantic scores for the term chunks are computed locally with the same embedding model;
  a retrieved chunk counts as its parent plan, which is the generous way to score it)

Recall@K counts every labeled record; Hit@K asks whether at least one labeled record
(any record that contains the answer) is in the top K.
Scores are averaged per question with 95% bootstrap intervals. The paired comparison
resamples questions to give an interval for hybrid minus each other method.
Pick methods on the validation set. Report the test set without changing anything.

Run from the repo root with the Cloudflare credentials in backend/.env:
    uv run --with-requirements backend/requirements.txt python -m evaluation.compare_retrieval
"""

import argparse
import csv
import json
import math
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import httpx

from backend.rag.keyword import BM25, rank_hybrid, reciprocal_rank_fusion
from backend.rag.retrieval import CHAT_RESULTS, HYBRID_CANDIDATES, QUERY_PREFIX
from backend.services.cloudflare_client import CloudflareClient
from evaluation.run_eval import DEFAULT_CSV_PATH
from ingestion.index_catalog import CATALOG_PATH, read_catalog

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "runs" / "retrieval"
METHODS = ("semantic", "bm25", "rrf", "hybrid", "hybrid_rerank", "hybrid_small_chunks")
CUTOFFS = (1, 4, 10, 25)
RERANK_MODEL = "@cf/baai/bge-reranker-base"
RERANK_DEPTH = 10
CHUNK_MARK = ":chunk:"
BOOTSTRAP = 2000


def load_sets():
    sets = {}
    gold = json.loads((HERE / "retrieval_gold.json").read_text(encoding="utf-8"))
    with DEFAULT_CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    sets["development"] = [(r["id"], r["question"], gold[r["id"]]) for r in rows if r["id"] in gold]
    cross = json.loads((HERE / "retrieval_cross_program.json").read_text(encoding="utf-8"))
    sets["development"] += [(r["id"], r["question"], r["relevant_ids"]) for r in cross]
    with (HERE / "heldout_questions.csv").open(encoding="utf-8", newline="") as file:
        heldout = [r for r in csv.DictReader(file) if r["relevant_ids"].strip()]
    for split in ("validation", "test"):
        sets[split] = [(r["id"], r["question"], r["relevant_ids"].split()) for r in heldout if r["split"] == split]
    return sets


def plan_chunks(records):
    """Split every full plan of study into one record per term."""
    chunks = {}
    for record_id, record in records.items():
        if record["category"] != "plan_of_study" or not re.search(r":plan-\d+$", record_id):
            continue
        content = record["content"].replace("\r\n", "\n")
        header = content.split("\n", 1)[0]
        for match in re.finditer(r"(Term (\d+) \([^)]*\) \(\d+ credit hours\):\n(?:- .*\n?)+)", content):
            chunk_id = f"{record_id}{CHUNK_MARK}term-{match.group(2)}"
            chunks[chunk_id] = {
                **record,
                "id": chunk_id,
                "title": f"{record['title']} - Term {match.group(2)}",
                "content": f"{header}\n{match.group(1).strip()}",
            }
    return chunks


def parent_id(record_id):
    return record_id.split(CHUNK_MARK, 1)[0]


def dedupe_parents(ranking):
    return list(dict.fromkeys(parent_id(record_id) for record_id in ranking))


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def rerank(client, question, ranking, records):
    head = ranking[:RERANK_DEPTH]
    contexts = [{"text": f"{records[i]['title']}\n{records[i]['content']}"[:1500]} for i in head]
    result = client._request("POST", f"/ai/run/{RERANK_MODEL}",
                             json={"query": question, "contexts": contexts, "top_k": len(head)})
    order = [item["id"] for item in sorted(result["response"], key=lambda item: -item["score"])]
    return [head[i] for i in order] + ranking[RERANK_DEPTH:]


def score(ranking, relevant, k):
    top = ranking[:k]
    hits = [record_id for record_id in top if record_id in relevant]
    rr = 0.0
    for rank, record_id in enumerate(top, start=1):
        if record_id in relevant:
            rr = 1 / rank
            break
    return {"recall": len(hits) / len(relevant), "hit": 1.0 if hits else 0.0, "precision": len(hits) / k, "mrr": rr}


def bootstrap_ci(values, rng):
    if len(values) < 2:
        return None
    means = []
    for _ in range(BOOTSTRAP):
        sample = [values[rng.randrange(len(values))] for _ in values]
        means.append(mean(sample))
    means.sort()
    return round(means[int(0.025 * BOOTSTRAP)], 4), round(means[int(0.975 * BOOTSTRAP) - 1], 4)


def rank_all(client, records, chunk_records, chunk_vectors, keyword_index, chunk_index, question):
    vector = client.embed([f"{QUERY_PREFIX}{question}"])[0]
    matches = client.query(vector, top_k=HYBRID_CANDIDATES, return_metadata="none")
    semantic = [m["id"] for m in matches if m["id"] in records]
    keyword = keyword_index.search(question, top_k=HYBRID_CANDIDATES)
    year = client.catalog_year
    hybrid = rank_hybrid(question, semantic, keyword, records, year, keyword_index)

    scored = [(m["score"], m["id"]) for m in matches if m["id"] in records]
    scored += [(cosine(vector, v), i) for i, v in chunk_vectors.items()]
    semantic_chunks = [i for _, i in sorted(scored, reverse=True)[:HYBRID_CANDIDATES]]
    keyword_chunks = chunk_index.search(question, top_k=HYBRID_CANDIDATES)
    small = rank_hybrid(question, semantic_chunks, keyword_chunks, chunk_records, year, chunk_index)

    return {
        "semantic": semantic,
        "bm25": keyword,
        "rrf": reciprocal_rank_fusion(semantic, keyword),
        "hybrid": hybrid,
        "hybrid_rerank": rerank(client, question, hybrid, records),
        "hybrid_small_chunks": dedupe_parents(small),
    }


def summarize(per_question, rng):
    summary = {}
    for method in METHODS:
        summary[method] = {}
        for k in CUTOFFS:
            row = {}
            for metric in ("recall", "hit", "precision", "mrr"):
                values = [q["scores"][method][str(k)][metric] for q in per_question]
                row[metric] = round(mean(values), 4)
                row[f"{metric}_ci95"] = bootstrap_ci(values, rng)
            summary[method][str(k)] = row
    paired = {}
    hybrid = [q["scores"]["hybrid"][str(CHAT_RESULTS)]["recall"] for q in per_question]
    for method in METHODS:
        if method == "hybrid":
            continue
        other = [q["scores"][method][str(CHAT_RESULTS)]["recall"] for q in per_question]
        diffs = [h - o for h, o in zip(hybrid, other)]
        paired[method] = {"hybrid_minus_method_recall4": round(mean(diffs), 4), "ci95": bootstrap_ci(diffs, rng)}
    return summary, paired


def fmt(value, ci):
    if ci is None:
        return f"{value:.3f}"
    return f"{value:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def write_report(report, path):
    lines = ["# Retrieval method comparison", "", f"- Run (UTC): {report['started_at']}",
             f"- Index: `{report['index']}`, {report['catalog_records']} records, "
             f"{report['chunk_count']} extra plan-term chunks for `hybrid_small_chunks`",
             "- Brackets are 95% bootstrap intervals over questions.", ""]
    for name, data in report["sets"].items():
        lines += [f"## {name} ({data['questions']} questions)", "",
                  "| Method | Recall@1 | Recall@4 | Hit@4 | Precision@4 | MRR@4 | Recall@10 | Hit@10 | Recall@25 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for method in METHODS:
            s = data["summary"][method]
            lines.append(f"| {method} | {s['1']['recall']:.3f} | {fmt(s['4']['recall'], s['4']['recall_ci95'])} | "
                         f"{fmt(s['4']['hit'], s['4']['hit_ci95'])} | {s['4']['precision']:.3f} | "
                         f"{fmt(s['4']['mrr'], s['4']['mrr_ci95'])} | {s['10']['recall']:.3f} | {s['10']['hit']:.3f} | "
                         f"{s['25']['recall']:.3f} |")
        lines += ["", "Paired difference in Recall@4 (hybrid minus method):", ""]
        for method, diff in data["paired"].items():
            ci = diff["ci95"]
            lines.append(f"- {method}: {diff['hybrid_minus_method_recall4']:+.3f}"
                         + (f" [{ci[0]:+.3f}, {ci[1]:+.3f}]" if ci else ""))
        lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sets", nargs="+", default=["development", "validation", "test"],
                        choices=["development", "validation", "test"])
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()
    started = datetime.now(timezone.utc)
    rng = random.Random(0)
    sets = load_sets()

    with httpx.Client(timeout=60.0) as http:
        client = CloudflareClient(http)
        records = read_catalog(CATALOG_PATH, client.catalog_year)
        keyword_index = BM25(records)
        chunks = plan_chunks(records)
        chunk_ids = sorted(chunks)
        chunk_vectors = {}
        for start in range(0, len(chunk_ids), 50):
            batch = chunk_ids[start:start + 50]
            vectors = client.embed([f"{chunks[i]['title']}\n{chunks[i]['content']}" for i in batch])
            chunk_vectors.update(zip(batch, vectors))
        chunk_records = {**records, **chunks}
        chunk_index = BM25(chunk_records)

        report = {"started_at": started.isoformat(), "index": client.index_name,
                  "catalog_records": len(records), "chunk_count": len(chunks), "sets": {}}
        for name in args.sets:
            per_question = []
            for qid, question, relevant in sets[name]:
                missing = [i for i in relevant if i not in records]
                if missing:
                    raise ValueError(f"{qid}: labels not in catalog: {missing}")
                rankings = rank_all(client, records, chunk_records, chunk_vectors, keyword_index, chunk_index, question)
                scores = {m: {str(k): score(rankings[m], set(relevant), k) for k in CUTOFFS} for m in METHODS}
                per_question.append({"id": qid, "question": question, "relevant_ids": relevant,
                                     "rankings": {m: r[:10] for m, r in rankings.items()}, "scores": scores})
                print(f"{name} {qid}: " + " ".join(f"{m}={scores[m]['4']['recall']:.2f}" for m in METHODS))
            summary, paired = summarize(per_question, rng)
            report["sets"][name] = {"questions": len(per_question), "summary": summary,
                                    "paired": paired, "per_question": per_question}

    run_dir = args.out_dir / started.strftime("%Y%m%dT%H%M%SZ")
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_report(report, run_dir / "report.md")
    print(f"Saved {run_dir / 'report.md'}")


if __name__ == "__main__":
    main()
