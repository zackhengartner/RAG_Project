# RocketBot Evaluation Summary

- **Run Timestamp (UTC):** `2026-12-07T17:23:44Z`
- **Mode:** `LIVE`
- **Endpoint:** `http://127.0.0.1:8000/ask`
- **Benchmark CSV:** `evaluation\heldout_questions.csv` (60 questions)
- **Min Fact Recall Threshold (`answer` rows):** `0.60`

## Overall Benchmark Metrics

| Metric | Value |
| --- | ---: |
| Overall Pass Rate | **57/60 (95.0%)** |
| Pass Rate 95% CI (Wilson) | 86.3% - 98.3% |
| Mean Key-Fact Recall | 95.0% |
| Citation Presence Rate | 100.0% |
| Official Reference Match Rate | 81.7% |
| Out-of-Scope Abstention Accuracy (10 abstain Qs) | 100.0% |
| False Abstention Rate (answerable Qs) | 0.0% |
| Request Errors | 0 |
| Latency — Mean | 1005.0 ms |
| Latency — p50 (Median) | 954.0 ms |
| Latency — p95 | 1564.2 ms |

## Breakdown by Expected Behavior

| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `answer` | 50 | 47 | 94.0% | 94.0% | 100.0% | 1019.1 ms |
| `abstain` | 10 | 10 | 100.0% | 100.0% | 100.0% | 934.7 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| course | 20 | 20 | 100.0% | 100.0% | 100.0% | 100.0% | 850.4 ms |
| plan of study | 10 | 9 | 90.0% | 90.0% | 100.0% | 90.0% | 952.5 ms |
| degree requirements | 10 | 8 | 80.0% | 80.0% | 100.0% | 100.0% | 1277.7 ms |
| policy | 10 | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 1164.4 ms |
| missing schedule detail | 2 | 2 | 100.0% | 100.0% | 100.0% | 0.0% | 1059.5 ms |
| out of scope | 6 | 6 | 100.0% | 100.0% | 100.0% | 0.0% | 921.1 ms |
| missing date-specific information | 2 | 2 | 100.0% | 100.0% | 100.0% | 0.0% | 850.6 ms |

## Failed-Question Diagnostics (3 of 60)

### H-P03 — plan of study (`answer`)
- **Question:** What BIOE courses are in the second term of the Bioengineering plan?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: BIOE 1200, BIOE 1420)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`False`, latency=`968.5 ms`
- **Missing Key Facts:** `BIOE 1200, BIOE 1420`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** I'm sorry, but the catalog records you provided don't include the specific course list for the second term of the Bioengineering plan. If you have the plan's table of contents or a link to the sample plan, I can help identify which BIOE courses appear in th...

### H-D05 — degree requirements (`answer`)
- **Question:** Which actuarial math courses are required in the Mathematics Actuarial Science concentration?
- **Failure Reasons:** fact recall 0.40 < 0.60 (missing: MATH 4620, MATH 4680, MATH 4690)
- **Scores:** fact_recall=`0.40`, citation_present=`True`, reference_match=`True`, latency=`1115.3 ms`
- **Missing Key Facts:** `MATH 4620, MATH 4680, MATH 4690`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** The Actuarial Mathematics courses that are mandatory for the Mathematics - Actuarial Science concentration are: - MATH 4760 Actuarial Mathematics I (3 cr) - MATH 4770 Actuarial Mathematics II (3 cr) These two courses are listed under the "Actuarial Science ...

### H-D06 — degree requirements (`answer`)
- **Question:** Which math courses does the Computer Science and Engineering degree require?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: MATH 1850, MATH 1860, MATH 1890, MATH 2850, MATH 2860)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`True`, latency=`1170.7 ms`
- **Missing Key Facts:** `MATH 1850, MATH 1860, MATH 1890, MATH 2850, MATH 2860`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** I'm sorry, but the catalog records you provided do not list any specific mathematics courses required for the BS in Computer Science and Engineering program. The only math requirements that appear in the records are those for the BS in Mathematics - Mathema...
