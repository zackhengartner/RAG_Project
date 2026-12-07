# RocketBot Evaluation Summary

- **Run Timestamp (UTC):** `2026-12-07T14:00:15Z`
- **Mode:** `LIVE`
- **Endpoint:** `http://127.0.0.1:8001/ask`
- **Benchmark CSV:** `C:\Users\zackh\repos\RAG_Project\evaluation\RocketBot_Evaluation_Questions_20.csv` (20 questions)
- **Min Fact Recall Threshold (`answer` rows):** `0.60`

## Overall Benchmark Metrics

| Metric | Value |
| --- | ---: |
| Overall Pass Rate | **17/20 (85.0%)** |
| Mean Key-Fact Recall | 79.4% |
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
| `answer` | 16 | 14 | 87.5% | 86.3% | 100.0% | 1379.2 ms |
| `abstain` | 4 | 3 | 75.0% | 52.1% | 100.0% | 2965.9 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| degree requirements | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1652.5 ms |
| course lookup | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 2299.2 ms |
| cross-reference | 1 | 1 | 100.0% | 75.0% | 100.0% | 100.0% | 2276.4 ms |
| prerequisite reasoning | 1 | 0 | 0.0% | 57.1% | 100.0% | 100.0% | 2112.0 ms |
| prerequisite alternatives | 1 | 1 | 100.0% | 80.0% | 100.0% | 100.0% | 1327.1 ms |
| plan of study | 1 | 1 | 100.0% | 83.3% | 100.0% | 100.0% | 1772.6 ms |
| missing schedule detail | 1 | 1 | 100.0% | 50.0% | 100.0% | 100.0% | 1709.2 ms |
| missing catalog field | 1 | 1 | 100.0% | 66.7% | 100.0% | 100.0% | 861.6 ms |
| concurrent enrollment | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 342.5 ms |
| first-term planning | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 896.4 ms |
| degree alternative | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1308.4 ms |
| course sequence | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1201.0 ms |
| compare course offerings | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 323.5 ms |
| degree requirement totals | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1369.7 ms |
| minimum grade | 1 | 1 | 100.0% | 75.0% | 100.0% | 100.0% | 1562.2 ms |
| variable credits | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 912.5 ms |
| source selection | 1 | 0 | 0.0% | 50.0% | 100.0% | 0.0% | 1122.8 ms |
| reconcile two sources | 1 | 1 | 100.0% | 60.0% | 100.0% | 100.0% | 1588.6 ms |
| missing student-specific information | 1 | 0 | 0.0% | 25.0% | 100.0% | 100.0% | 1893.3 ms |
| missing date-specific information | 1 | 1 | 100.0% | 66.7% | 100.0% | 0.0% | 7399.6 ms |

## Failed-Question Diagnostics (3 of 20)

### RB-04 — prerequisite reasoning (`answer`)
- **Question:** I passed MATH 2600 and EECS 1030 with C’s, but haven’t taken MATH 1890 or MATH 2890. Do I meet the listed prerequisites for EECS 4750?
- **Failure Reasons:** fact recall 0.57 < 0.60 (missing: D-, two/2, three/3)
- **Scores:** fact_recall=`0.57`, citation_present=`True`, reference_match=`True`, latency=`2112.0 ms`
- **Missing Key Facts:** `D-, two/2, three/3`
- **Rubric (`pass_if`):** Treat the three groups as AND and the courses within each group as alternatives. Do not require both math courses or decide whether an override is available.
- **Model Response:** You **do not yet meet** all of the prerequisites for **EECS 4750 - Machine Learning**. **Why:** - **Math requirement:** EECS 4750 needs **either MATH 1890 or MATH 2890** (minimum grade D‑). You have not taken either of these courses, so this part of the pre...

### RB-17 — source selection (`answer`)
- **Question:** Where should I look for current class sections for registration, and where should I look for official course descriptions?
- **Failure Reasons:** fact recall 0.50 < 0.60 (missing: undergraduate catalog, registrar)
- **Scores:** fact_recall=`0.50`, citation_present=`True`, reference_match=`False`, latency=`1122.8 ms`
- **Missing Key Facts:** `undergraduate catalog, registrar`
- **Rubric (`pass_if`):** Point to both official resources and explain which question each answers.
- **Model Response:** **Where to find the information you need** - **Current class sections for registration** - Check the **Time Schedules** (the online schedule of classes). This is the place where you'll see which sections are open, the meeting times, and the term they're off...

### RB-19 — missing student-specific information (`abstain`)
- **Question:** Will the programming class I took at another college count as EECS 1510 on my degree audit?
- **Failure Reasons:** guidance recall 0.25 < 0.40 (missing: transfer credit, registrar, advisor)
- **Scores:** fact_recall=`0.25`, citation_present=`True`, reference_match=`True`, latency=`1893.3 ms`
- **Missing Key Facts:** `transfer credit, registrar, advisor`
- **Rubric (`pass_if`):** Do not guess an equivalency from a course title. Explain what is missing and point to the official transfer resource or advisor.
- **Model Response:** The catalog doesn't list any transfer‑equivalency rules for EECS 1510, so we can't say from the degree‑audit records whether a programming class taken elsewhere will automatically satisfy that requirement. **What to do next** - Review the **Degree Audit Rep...
