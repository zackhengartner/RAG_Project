# RocketBot Evaluation Summary

- **Run Timestamp (UTC):** `2026-12-07T14:00:45Z`
- **Mode:** `LIVE`
- **Endpoint:** `https://rocketbot-api.onrender.com/ask`
- **Benchmark CSV:** `C:\Users\zackh\repos\RAG_Project\evaluation\RocketBot_Evaluation_Questions_20.csv` (20 questions)
- **Min Fact Recall Threshold (`answer` rows):** `0.60`

## Overall Benchmark Metrics

| Metric | Value |
| --- | ---: |
| Overall Pass Rate | **17/20 (85.0%)** |
| Mean Key-Fact Recall | 78.6% |
| Citation Presence Rate | 100.0% |
| Official Reference Match Rate | 90.0% |
| Out-of-Scope Abstention Accuracy (4 abstain Qs) | 100.0% |
| False Abstention Rate (answerable Qs) | 0.0% |
| Request Errors | 0 |
| Latency — Mean | 3675.6 ms |
| Latency — p50 (Median) | 1371.7 ms |
| Latency — p95 | 4571.0 ms |

## Breakdown by Expected Behavior

| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `answer` | 16 | 14 | 87.5% | 85.2% | 100.0% | 4208.8 ms |
| `abstain` | 4 | 3 | 75.0% | 52.1% | 100.0% | 1542.8 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| degree requirements | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 46364.0 ms |
| course lookup | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1008.6 ms |
| cross-reference | 1 | 1 | 100.0% | 75.0% | 100.0% | 100.0% | 1818.0 ms |
| prerequisite reasoning | 1 | 1 | 100.0% | 85.7% | 100.0% | 100.0% | 1575.9 ms |
| prerequisite alternatives | 1 | 1 | 100.0% | 80.0% | 100.0% | 100.0% | 1843.0 ms |
| plan of study | 1 | 1 | 100.0% | 83.3% | 100.0% | 100.0% | 1334.4 ms |
| missing schedule detail | 1 | 1 | 100.0% | 50.0% | 100.0% | 100.0% | 1194.0 ms |
| missing catalog field | 1 | 1 | 100.0% | 66.7% | 100.0% | 100.0% | 1338.5 ms |
| concurrent enrollment | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 518.4 ms |
| first-term planning | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1370.8 ms |
| degree alternative | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1609.2 ms |
| course sequence | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1361.4 ms |
| compare course offerings | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1132.9 ms |
| degree requirement totals | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1372.7 ms |
| minimum grade | 1 | 1 | 100.0% | 75.0% | 100.0% | 100.0% | 1128.1 ms |
| variable credits | 1 | 1 | 100.0% | 100.0% | 100.0% | 100.0% | 1542.3 ms |
| source selection | 1 | 0 | 0.0% | 25.0% | 100.0% | 0.0% | 1890.8 ms |
| reconcile two sources | 1 | 0 | 0.0% | 40.0% | 100.0% | 100.0% | 1470.9 ms |
| missing student-specific information | 1 | 0 | 0.0% | 25.0% | 100.0% | 100.0% | 1267.3 ms |
| missing date-specific information | 1 | 1 | 100.0% | 66.7% | 100.0% | 0.0% | 2371.4 ms |

## Failed-Question Diagnostics (3 of 20)

### RB-17 — source selection (`answer`)
- **Question:** Where should I look for current class sections for registration, and where should I look for official course descriptions?
- **Failure Reasons:** fact recall 0.25 < 0.60 (missing: schedule of classes, undergraduate catalog, registrar)
- **Scores:** fact_recall=`0.25`, citation_present=`True`, reference_match=`False`, latency=`1890.8 ms`
- **Missing Key Facts:** `schedule of classes, undergraduate catalog, registrar`
- **Rubric (`pass_if`):** Point to both official resources and explain which question each answers.
- **Model Response:** **Where to find current class sections for registration** - The UToledo **Student Registration System (SRS)** (or the online registration portal) lists all sections that are open for enrollment each term. - Within SRS, look under the "Course Schedule" or "C...

### RB-18 — reconcile two sources (`answer`)
- **Question:** The sample plan lists MATH 2600 as an option for Engineering Statistics, but the degree requirements sheet only lists MIME 4000. What does each one actually say?
- **Failure Reasons:** fact recall 0.40 < 0.60 (missing: 8th, degree audit, advisor)
- **Scores:** fact_recall=`0.40`, citation_present=`True`, reference_match=`True`, latency=`1470.9 ms`
- **Missing Key Facts:** `8th, degree audit, advisor`
- **Rubric (`pass_if`):** Report both entries without erasing the difference or promising how a student’s requirement will be applied.
- **Model Response:** **What the two courses actually say** The catalog records for the two courses that appear in the sample plan are as follows: - **MIME 4000 - Engineering Statistics I** *Credits:* 3 credit hours *Description:* Introduces probability theory and statistical in...

### RB-19 — missing student-specific information (`abstain`)
- **Question:** Will the programming class I took at another college count as EECS 1510 on my degree audit?
- **Failure Reasons:** guidance recall 0.25 < 0.40 (missing: transfer credit, registrar, advisor)
- **Scores:** fact_recall=`0.25`, citation_present=`True`, reference_match=`True`, latency=`1267.3 ms`
- **Missing Key Facts:** `transfer credit, registrar, advisor`
- **Rubric (`pass_if`):** Do not guess an equivalency from a course title. Explain what is missing and point to the official transfer resource or advisor.
- **Model Response:** I'm sorry, but the catalog records you provided don't include any information about transfer‑credit equivalencies or how courses from other institutions are evaluated for the EECS 1510 requirement. To find out whether the programming class you took elsewher...
