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

These scores measure retrieval in the evaluator. Answer correctness and citation quality still need an end-to-end check. The [evaluation guide](evaluation/README.md#retrieval-comparison) shows how to reproduce the results.
