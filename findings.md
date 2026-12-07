# RocketBot retrieval findings

We compared three ways to search the UToledo catalog. Semantic search matches meaning, BM25 matches keywords, and hybrid combines the two rankings. The original benchmark has 15 labeled questions. A second set has 16 questions across programs and policies.

## What we tried

| Attempt | What we found |
| --- | --- |
| **Compare semantic, BM25, and hybrid** | In the first run, hybrid Recall@4 was **73.9%**, ahead of semantic (**64.4%**) and BM25 (**49.4%**). Combining the rankings helped recover different useful records. |
| **Fix the technical electives chunk** | The summary already ranked first. Adding the missing **3, 3, and 2 credit** breakdown gave the bot the facts it needed in one place. |
| **Add 325 smaller plan-of-study chunks** | Hybrid Recall@4 fell from **79.2% to 65.5%** on 14 questions with identical labels. Similar term chunks likely crowded the top results. We rolled back the extra chunks, kept the electives fix, and recovered **79.2%**. |
| **Improve keyword and hybrid ranking** | We skipped filler words, weighted titles more, and gave higher-ranked results more influence when combining the two lists. BM25 Recall@4 went from **51.7% to 69.4%**. |
| **Match the course and program** | We prioritize the named course, look for the matching program or concentration, and pull in the full plan for credit or multi-term questions. Hybrid Recall@4 rose from **78.3% to 82.2%** on the original set and **96.9% to 100%** on the cross-program set. |
| **Try a cross-encoder reranker** | A second model reordered the top 10 hybrid results. Overall Recall@4 fell from **78.3% to 68.3%**. With a rule preserving both source types, recall rose from **83.3% to 91.7%** on six course-and-plan questions. We kept hybrid as the default. |
| **Compare how many results to use** | Latest hybrid recall was **52.2% at K=1**, **82.2% at K=4**, **82.2% at K=10**, and **87.8% at K=25**. Four results recovered much more evidence than one. Going from four to ten added no recall on this set. |

## Final scores at K=4

| Method | Original recall | Original precision | Original MRR | Cross-program recall | Cross-program precision | Cross-program MRR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Semantic | 66.7% | 30.0% | 0.867 | 56.3% | 23.4% | 0.594 |
| BM25 | 69.4% | 33.3% | 0.806 | 65.6% | 26.6% | 0.693 |
| Hybrid | **82.2%** | **41.7%** | **0.967** | **100%** | **43.8%** | **1.000** |

On the original set, hybrid ranked a relevant record first on **14 of 15** questions. Its **41.7%** precision reached **75.8% of the 55.0% maximum** allowed by the labels.

These scores measure retrieval in the evaluator. The [evaluation guide](evaluation/README.md#retrieval-comparison) shows how to reproduce the results.

## Answer evaluation

We sent the 20 benchmark questions to the live app's `POST /ask`, which runs hybrid retrieval with `openai/gpt-oss-20b`. RocketBot passed **17 of 20**. Every answer cited a source. It declined all **4 of 4** out-of-scope questions without inventing details. Mean key-fact recall was **78.6%**, and the median response took **1.4 s**. The saved run is in [evaluation/runs/final/](evaluation/runs/final/).

| Question | Result | What was missing |
| --- | --- | --- |
| RB-17: where to find class sections vs. course descriptions | Fail | Didn't name the Schedule of Classes, the Undergraduate Catalog, or the Registrar |
| RB-18: MATH 2600 vs. MIME 4000 for Engineering Statistics | Fail | Left out the 8th-term placement and the advice to check the degree audit with an advisor |
| RB-19: will a transfer course count as EECS 1510 | Fail | Declined correctly and pointed to "an academic adviser" and the degree-audit office. The grader looks for the exact words "advisor", "transfer credit" and "Registrar", so it failed on wording. |

All three misses involve pointing students to offices or tools that aren't in the indexed catalog records. None of the misses were wrong facts.

### 20B vs. 120B

We ran the same 20 questions with `openai/gpt-oss-120b` on a local backend that used the same hybrid retrieval. Only the model changed.

| Model | Passed | Mean fact recall | Refusals | Misses |
| --- | ---: | ---: | ---: | --- |
| gpt-oss-20b (live) | **17/20** | 78.6% | 4/4 | RB-17, RB-18, RB-19 |
| gpt-oss-120b | **17/20** | 79.4% | 4/4 | RB-04, RB-17, RB-19 |

The larger model didn't improve the pass rate. It fixed RB-18 but missed RB-04, a prerequisite question. We kept the 20B model because it's smaller and faster and scored the same. Each model was run once, and LLM output varies between runs. The 120B run is in [evaluation/runs/gpt-oss-120b/](evaluation/runs/gpt-oss-120b/).
