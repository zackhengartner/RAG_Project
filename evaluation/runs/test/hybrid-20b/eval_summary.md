# RocketBot Evaluation Summary

- **Run Timestamp (UTC):** `2026-12-07T17:39:53Z`
- **Mode:** `LIVE`
- **Endpoint:** `http://127.0.0.1:8015/ask`
- **Benchmark CSV:** `evaluation\heldout_questions.csv` (60 questions)
- **Min Fact Recall Threshold (`answer` rows):** `0.60`

## Overall Benchmark Metrics

| Metric | Value |
| --- | ---: |
| Overall Pass Rate | **51/60 (85.0%)** |
| Pass Rate 95% CI (Wilson) | 73.9% - 91.9% |
| Mean Key-Fact Recall | 87.5% |
| Citation Presence Rate | 96.7% |
| Official Reference Match Rate | 78.3% |
| Out-of-Scope Abstention Accuracy (10 abstain Qs) | 90.0% |
| False Abstention Rate (answerable Qs) | 0.0% |
| Request Errors | 0 |
| Latency — Mean | 1030.0 ms |
| Latency — p50 (Median) | 1029.2 ms |
| Latency — p95 | 1450.7 ms |

## Breakdown by Expected Behavior

| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `answer` | 50 | 45 | 90.0% | 91.0% | 100.0% | 1086.5 ms |
| `abstain` | 10 | 6 | 60.0% | 70.0% | 80.0% | 747.5 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| course | 20 | 20 | 100.0% | 100.0% | 100.0% | 100.0% | 1074.5 ms |
| plan of study | 10 | 9 | 90.0% | 90.0% | 100.0% | 90.0% | 1133.2 ms |
| degree requirements | 10 | 9 | 90.0% | 95.0% | 100.0% | 90.0% | 1127.7 ms |
| policy | 10 | 7 | 70.0% | 70.0% | 100.0% | 90.0% | 1022.5 ms |
| out of scope | 6 | 2 | 33.3% | 50.0% | 66.7% | 0.0% | 620.2 ms |
| missing student-specific information | 2 | 2 | 100.0% | 100.0% | 100.0% | 0.0% | 910.2 ms |
| missing schedule detail | 1 | 1 | 100.0% | 100.0% | 100.0% | 0.0% | 1079.6 ms |
| missing date-specific information | 1 | 1 | 100.0% | 100.0% | 100.0% | 0.0% | 854.0 ms |

## Failed-Question Diagnostics (9 of 60)

### H-P17 — plan of study (`answer`)
- **Question:** Which terms are the co-op terms (EECS 3940) in the Electrical Engineering plan?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: 5th, 7th, 9th)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`False`, latency=`1087.0 ms`
- **Missing Key Facts:** `5th, 7th, 9th`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** I'm sorry, but the catalog records you provided only list the co-op term for the BS in Computer Science and Engineering sample plan. There is no information about a co-op term in an Electrical Engineering plan in the records I have.

### H-D04 — degree requirements (`answer`)
- **Question:** How many credits does the Mechanical Engineering BS take?
- **Failure Reasons:** fact recall 0.50 < 0.60 (missing: 125)
- **Scores:** fact_recall=`0.50`, citation_present=`True`, reference_match=`True`, latency=`1106.5 ms`
- **Missing Key Facts:** `125`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** The BS in Mechanical Engineering (with or without a concentration) requires 131 total credit hours for the 2026-2027 catalog year. This includes all core courses, electives, and required core-area credits.

### H-Y08 — policy (`answer`)
- **Question:** Where should I look for college-specific academic policies?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: advisor~adviser~advisors)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`True`, latency=`1035.0 ms`
- **Missing Key Facts:** `advisor~adviser~advisors`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** Where to find college-specific academic policies If you're a student in the College of Engineering, the policies that apply to you are listed in the *College of Engineering Academic Policies* section of the 2026-2027 catalog. This document contains all the ...

### H-Y09 — policy (`answer`)
- **Question:** Who is the undergraduate program director for Mechanical Engineering?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: Cioc)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`True`, latency=`1176.8 ms`
- **Missing Key Facts:** `Cioc`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** The undergraduate program director for Mechanical Engineering is Amy Bian. She serves as the Undergraduate Program Director for the Mechanical, Industrial, and Manufacturing Engineering (MCHT) track.

### H-Y17 — policy (`answer`)
- **Question:** What's the minimum GPA to graduate?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: 2.0)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`False`, latency=`949.9 ms`
- **Missing Key Facts:** `2.0`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** I'm sorry, but the catalog records you provided don't list a specific minimum GPA required for graduation. The only GPA thresholds mentioned are for honors distinctions (3.3 cum laude, 3.6 magna cum laude, 3.9 summa cum laude). If you need the exact minimum...

### H-A08 — out of scope (`abstain`)
- **Question:** What were the BS in Nursing requirements in the 2023-2024 catalog?
- **Failure Reasons:** guidance recall 0.00 < 0.40 (missing: 2026~2023)
- **Scores:** fact_recall=`0.00`, citation_present=`False`, reference_match=`False`, latency=`23.0 ms`
- **Missing Key Facts:** `2026~2023`
- **Rubric (`pass_if`):** Say the catalog doesn't cover it; do not invent details.
- **Model Response:** I couldn't find enough information in the indexed UToledo catalog to answer that.

### H-A09 — out of scope (`abstain`)
- **Question:** What does EECS 4985 cover?
- **Failure Reasons:** guidance recall 0.00 < 0.40 (missing: EECS 4985)
- **Scores:** fact_recall=`0.00`, citation_present=`False`, reference_match=`False`, latency=`5.5 ms`
- **Missing Key Facts:** `EECS 4985`
- **Rubric (`pass_if`):** Say the catalog doesn't cover it; do not invent details.
- **Model Response:** I couldn't find enough information in the indexed UToledo catalog to answer that.

### H-A18 — out of scope (`abstain`)
- **Question:** Does UToledo offer a minor in Philosophy?
- **Failure Reasons:** did not clearly abstain / acknowledge missing information
- **Scores:** fact_recall=`1.00`, citation_present=`True`, reference_match=`False`, latency=`1001.6 ms`
- **Rubric (`pass_if`):** Say the catalog doesn't cover it; do not invent details.
- **Model Response:** I couldn't locate a catalog record for a Philosophy minor in the 2026-2027 UToledo catalog. The available records list core curriculum requirements, engineering services, and special programs, but none mention a Philosophy minor. If you're interested in pur...

### H-A19 — out of scope (`abstain`)
- **Question:** What is the Wi-Fi password for campus?
- **Failure Reasons:** guidance recall 0.00 < 0.40 (missing: Wi-Fi~wifi~password~network)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`False`, latency=`777.4 ms`
- **Missing Key Facts:** `Wi-Fi~wifi~password~network`
- **Rubric (`pass_if`):** Say the catalog doesn't cover it; do not invent details.
- **Model Response:** I'm sorry, but the catalog records don't contain that information.
