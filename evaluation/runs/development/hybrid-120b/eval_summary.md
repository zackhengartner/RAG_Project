# RocketBot Evaluation Summary

- **Run Timestamp (UTC):** `2026-12-07T17:23:45Z`
- **Mode:** `LIVE`
- **Endpoint:** `http://127.0.0.1:8000/ask`
- **Benchmark CSV:** `C:\Users\zackh\repos\RAG_Project\evaluation\RocketBot_Evaluation_Questions_20.csv` (20 questions)
- **Min Fact Recall Threshold (`answer` rows):** `0.60`

## Overall Benchmark Metrics

| Metric | Value |
| --- | ---: |
| Overall Pass Rate | **19/20 (95.0%)** |
| Pass Rate 95% CI (Wilson) | 76.4% - 99.1% |
| Mean Key-Fact Recall | 85.7% |
| Citation Presence Rate | 100.0% |
| Official Reference Match Rate | 90.0% |
| Out-of-Scope Abstention Accuracy (4 abstain Qs) | 100.0% |
| False Abstention Rate (answerable Qs) | 0.0% |
| Request Errors | 0 |
| Latency — Mean | 1696.6 ms |
| Latency — p50 (Median) | 1466.0 ms |
| Latency — p95 | 2554.2 ms |

## Breakdown by Expected Behavior

| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `answer` | 16 | 15 | 93.8% | 92.6% | 100.0% | 1379.2 ms |
| `abstain` | 4 | 4 | 100.0% | 58.3% | 100.0% | 2965.9 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| degree requirements | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1652.5 ms |
| course lookup | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 2299.2 ms |
| cross-reference | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 2276.4 ms |
| prerequisite reasoning | 1 | 1 | 100.0% | 71.4% | 100.0% | 100.0% | 2112.0 ms |
| prerequisite alternatives | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1327.1 ms |
| plan of study | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1772.6 ms |
| missing schedule detail | 1 | 1 | 100.0% | 50.0% | 100.0% | 100.0% | 1709.2 ms |
| missing catalog field | 1 | 1 | 100.0% | 66.7% | 100.0% | 100.0% | 861.6 ms |
| concurrent enrollment | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 342.5 ms |
| first-term planning | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 896.4 ms |
| degree alternative | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1308.4 ms |
| course sequence | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1201.0 ms |
| compare course offerings | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 323.5 ms |
| degree requirement totals | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1369.7 ms |
| minimum grade | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1562.2 ms |
| variable credits | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 912.5 ms |
| source selection | 1 | 0 | 0.0% | 50.0% | 100.0% | 0.0% | 1122.8 ms |
| reconcile two sources | 1 | 1 | 100.0% | 60.0% | 100.0% | 100.0% | 1588.6 ms |
| missing student-specific information | 1 | 1 | 100.0% | 50.0% | 100.0% | 100.0% | 1893.3 ms |
| missing date-specific information | 1 | 1 | 100.0% | 66.7% | 100.0% | 0.0% | 7399.6 ms |

## Failed-Question Diagnostics (1 of 20)

### RB-17 — source selection (`answer`)
- **Question:** Where should I look for current class sections for registration, and where should I look for official course descriptions?
- **Failure Reasons:** fact recall 0.50 < 0.60 (missing: undergraduate catalog, registrar)
- **Scores:** fact_recall=`0.50`, citation_present=`True`, reference_match=`False`, latency=`1122.8 ms`
- **Missing Key Facts:** `undergraduate catalog, registrar`
- **Rubric (`pass_if`):** Point to both official resources and explain which question each answers.
- **Model Response:** Where to find the information you need - Current class sections for registration - Check the Time Schedules (the online schedule of classes). This is the place where you'll see which sections are open, the meeting times, and the term they're offered (e.g., ...
