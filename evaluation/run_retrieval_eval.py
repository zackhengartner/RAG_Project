"""Compare keyword, semantic, and hybrid rankings on labeled catalog records."""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import httpx

from backend.rag.keyword import BM25, keep_requested_sources, reciprocal_rank_fusion
from backend.rag.retrieval import QUERY_PREFIX
from backend.services.cloudflare_client import CloudflareClient, CloudflareConfigurationError, CloudflareError
from evaluation.run_eval import DEFAULT_CSV_PATH
from ingestion.index_catalog import CATALOG_PATH, read_catalog


GOLD_PATH = Path(__file__).with_name("retrieval_gold.json")
CROSS_PROGRAM_PATH = GOLD_PATH.with_name("retrieval_cross_program.json")
RESULTS_DIR = GOLD_PATH.parent / "results" / "retrieval"
CANDIDATE_DEPTH = 25
METHODS = ("semantic", "bm25", "hybrid")


def score_ranking(ranked_ids, relevant_ids, k):
    top_ids = list(dict.fromkeys(ranked_ids))[:k] # count each retrieved record once
    hits = 0
    reciprocal_rank = 0.0
    for rank, record_id in enumerate(top_ids, start=1):
        if record_id in relevant_ids:
            hits += 1
            if hits == 1:
                reciprocal_rank = 1 / rank # only the first relevant result counts for this score
    return {
        "recall": hits / len(relevant_ids),
        "precision": hits / k, # missing slots still count toward the requested cutoff
        "reciprocal_rank": reciprocal_rank,
    }


def evaluate(client, records, questions, gold, cutoffs):
    keyword_index = BM25(records) # build once for the full benchmark
    skipped = []
    results = []
    for row in questions:
        question_id = row["id"]
        question = row["question"]
        if question_id not in gold:
            skipped.append(question_id)
            continue
        relevant_ids = set(gold[question_id])
        if not relevant_ids or relevant_ids.difference(records):
            raise ValueError(f"Missing catalog records for relevance labels on {question_id}.")

        vector = client.embed([f"{QUERY_PREFIX}{question}"])[0] # use the same query prefix as the chatbot
        matches = client.query(vector, top_k=CANDIDATE_DEPTH, return_metadata="none") # rankings only need record ids
        semantic = [match["id"] for match in matches if match["id"] in records] # skip any old records outside the current export
        keyword = keyword_index.search(question, top_k=CANDIDATE_DEPTH)
        hybrid = reciprocal_rank_fusion(semantic, keyword, top_k=CANDIDATE_DEPTH)
        rankings = {
            "semantic": semantic,
            "bm25": keyword,
            "hybrid": keep_requested_sources(question, hybrid, records, client.catalog_year, keyword_index),
        }
        scores = {}
        for method, ranking in rankings.items():
            scores[method] = {}
            for k in cutoffs:
                scores[method][k] = score_ranking(ranking, relevant_ids, k)
        results.append({
            "id": question_id,
            "question": question,
            "category": row["category"],
            "relevant_ids": sorted(relevant_ids),
            "rankings": rankings,
            "scores": scores,
        })

    if not results:
        raise ValueError("No benchmark questions have relevance labels.")

    precision_ceiling = {}
    for k in cutoffs:
        best_per_question = []
        for result in results:
            best_per_question.append(min(k, len(result["relevant_ids"])) / k)
        precision_ceiling[k] = mean(best_per_question)

    summary = []
    for method in METHODS:
        for k in cutoffs:
            scores = [result["scores"][method][k] for result in results]
            precision = mean(score["precision"] for score in scores)
            summary.append({
                "method": method,
                "k": k,
                "recall": mean(score["recall"] for score in scores),
                "precision": precision,
                "precision_of_max": precision / precision_ceiling[k],
                "mrr": mean(score["reciprocal_rank"] for score in scores),
            })
    return {
        "index": client.index_name,
        "catalog_year": client.catalog_year,
        "catalog_records": len(records),
        "candidate_depth": CANDIDATE_DEPTH,
        "skipped_questions": skipped,
        "summary": summary,
        "precision_ceiling": precision_ceiling,
        "questions": results,
    }


def write_report(report, records, results_dir):
    started = datetime.fromisoformat(report["started_at"])
    run_dir = results_dir / started.strftime("%Y%m%dT%H%M%S.%fZ")
    run_dir.mkdir(parents=True)
    (run_dir / "results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    skipped = ", ".join(report["skipped_questions"]) or "None"
    lines = [
        "# Retrieval evaluation",
        "",
        f"- Run started (UTC): {report['started_at']}",
        f"- Index: `{report['index']}` ({report['catalog_year']})",
        f"- Benchmark: `{report['benchmark']}`",
        f"- Catalog records: {report['catalog_records']}",
        f"- Candidates per method: {report['candidate_depth']}",
        f"- Questions scored: {len(report['questions'])}",
        f"- Skipped without retrieval labels: {skipped}",
        "",
        "## Overall scores",
        "",
        "| Method | K | Recall@K | Precision@K | Max Precision@K | Precision as % of max | MRR@K |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in report["summary"]:
        k = row["k"]
        lines.append(f"| {row['method']} | {k} | {row['recall']:.3f} | {row['precision']:.3f} | "
                     f"{report['precision_ceiling'][k]:.3f} | {row['precision_of_max']:.1%} | {row['mrr']:.3f} |")
    lines.extend([
        "",
        "Precision divides by K. A question with one labeled record can score at most 1/K.",
        "Precision as % of max divides the raw score by the highest possible score for this question set and cutoff.",
        "",
        "## Question details",
        "",
        "A dash means the record was outside the returned list.",
    ])
    for result in report["questions"]:
        rankings = result["rankings"]
        lines.extend([
            "",
            f"### {result['id']} · {result['category']}",
            "",
            result["question"],
            "",
            "| Labeled record | Semantic rank | BM25 rank | Hybrid rank |",
            "| --- | ---: | ---: | ---: |",
        ])
        for record_id in result["relevant_ids"]:
            ranks = []
            for ranking in rankings.values():
                rank = "—"
                if record_id in ranking:
                    rank = str(ranking.index(record_id) + 1)
                ranks.append(rank)
            label = records[record_id]["title"].replace("|", "\\|")
            lines.append(f"| {label} (`{record_id}`) | {' | '.join(ranks)} |")
        lines.append("")
        for method, ranking in rankings.items():
            first_title = "None"
            if ranking:
                first_title = records[ranking[0]]["title"]
            lines.append(f"- **{method} first result:** {first_title}")

    (run_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return run_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument("--cross-program", action="store_true", help="use the broader catalog question set")
    parser.add_argument("--k", type=int, nargs="+", default=[1, 4, 10, 25], metavar="K")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR, help="directory for timestamped run reports")
    parser.add_argument("--output", type=Path, help="also write a copy of the JSON results to this path")
    args = parser.parse_args()
    if any(k < 1 or k > CANDIDATE_DEPTH for k in args.k):
        parser.error(f"each cutoff must be between 1 and {CANDIDATE_DEPTH}")

    started = datetime.now(timezone.utc)
    try:
        if args.cross_program:
            questions = json.loads(CROSS_PROGRAM_PATH.read_text(encoding="utf-8"))
            gold = {}
            for row in questions:
                gold[row["id"]] = row["relevant_ids"]
        else:
            with DEFAULT_CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
                questions = list(csv.DictReader(file))
            gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
        with httpx.Client(timeout=30.0) as http:
            client = CloudflareClient(http)
            records = read_catalog(args.catalog, client.catalog_year)
            report = evaluate(client, records, questions, gold, sorted(set(args.k)))
        report["started_at"] = started.isoformat()
        report["benchmark"] = CROSS_PROGRAM_PATH.name if args.cross_program else DEFAULT_CSV_PATH.name
        run_dir = write_report(report, records, args.out_dir)
        if args.output:
            args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (CloudflareConfigurationError, CloudflareError, OSError, ValueError) as error:
        parser.exit(1, f"Retrieval evaluation failed: {error}\n")

    print(f"Scored {len(report['questions'])}/{len(questions)} questions against {len(records)} catalog records.")
    if report["skipped_questions"]:
        print(f"Skipped (no retrieval labels): {', '.join(report['skipped_questions'])}")
    print(f"{'Method':<10} {'K':>3} {'Recall@K':>10} {'Precision@K':>12} {'% of max':>10} {'MRR@K':>8}")
    for row in report["summary"]:
        print(f"{row['method']:<10} {row['k']:>3} {row['recall']:>10.3f} {row['precision']:>12.3f} "
              f"{row['precision_of_max']:>10.1%} {row['mrr']:>8.3f}")
    print(f"Saved report.md and results.json to {run_dir}")


if __name__ == "__main__":
    main()
