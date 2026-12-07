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
| Mean Key-Fact Recall | 95.7% |
| Citation Presence Rate | 100.0% |
| Official Reference Match Rate | 81.7% |
| Out-of-Scope Abstention Accuracy (10 abstain Qs) | 100.0% |
| False Abstention Rate (answerable Qs) | 0.0% |
| Request Errors | 0 |
| Latency — Mean | 1406.2 ms |
| Latency — p50 (Median) | 1244.0 ms |
| Latency — p95 | 2506.3 ms |

## Breakdown by Expected Behavior

| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `answer` | 50 | 47 | 94.0% | 94.9% | 100.0% | 1419.9 ms |
| `abstain` | 10 | 10 | 100.0% | 100.0% | 100.0% | 1337.5 ms |

## Breakdown by Category

| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| course | 20 | 20 | 100.0% | 100.0% | 100.0% | 100.0% | 1220.7 ms |
| plan of study | 10 | 9 | 90.0% | 95.0% | 100.0% | 90.0% | 1537.6 ms |
| degree requirements | 10 | 9 | 90.0% | 86.0% | 100.0% | 100.0% | 1648.9 ms |
| policy | 10 | 9 | 90.0% | 93.3% | 100.0% | 100.0% | 1471.7 ms |
| missing schedule detail | 2 | 2 | 100.0% | 100.0% | 100.0% | 0.0% | 923.8 ms |
| out of scope | 6 | 6 | 100.0% | 100.0% | 100.0% | 0.0% | 1511.4 ms |
| missing date-specific information | 2 | 2 | 100.0% | 100.0% | 100.0% | 0.0% | 1229.6 ms |

## Failed-Question Diagnostics (3 of 60)

### H-P03 — plan of study (`answer`)
- **Question:** What BIOE courses are in the second term of the Bioengineering plan?
- **Failure Reasons:** fact recall 0.50 < 0.60 (missing: BIOE 1420)
- **Scores:** fact_recall=`0.50`, citation_present=`True`, reference_match=`False`, latency=`2200.3 ms`
- **Missing Key Facts:** `BIOE 1420`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** BIOE courses that appear in the Spring term (the second term of the typical Bioengineering plan) - BIOE 1200 - Introduction to Bioengineering Applications - 0-2 credit hours; offered in Spring. - BIOE 4410 - Bioengineering Design Project I - 3 credit hours;...

### H-D06 — degree requirements (`answer`)
- **Question:** Which math courses does the Computer Science and Engineering degree require?
- **Failure Reasons:** fact recall 0.00 < 0.60 (missing: MATH 1850, MATH 1860, MATH 1890, MATH 2850, MATH 2860)
- **Scores:** fact_recall=`0.00`, citation_present=`True`, reference_match=`True`, latency=`1272.8 ms`
- **Missing Key Facts:** `MATH 1850, MATH 1860, MATH 1890, MATH 2850, MATH 2860`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** The catalog records you provided include a detailed list of mathematics courses for the BS in Mathematics - Computer Science Concentration, but they do not contain a specific list of required math courses for the BS in Computer Science and Engineering progr...

### H-Y05 — policy (`answer`)
- **Question:** What GPA do I need to transfer into an engineering science program?
- **Failure Reasons:** fact recall 0.33 < 0.60 (missing: MATH 1850, CHEM 1230)
- **Scores:** fact_recall=`0.33`, citation_present=`True`, reference_match=`True`, latency=`1097.4 ms`
- **Missing Key Facts:** `MATH 1850, CHEM 1230`
- **Rubric (`pass_if`):** Include the key facts from the catalog record.
- **Model Response:** Transfer GPA Requirement for Engineering Science Programs To transfer into any of the College of Engineering's Bachelor of Science (B.S.) engineering-science majors (Bioengineering, Chemical Engineering, Civil Engineering, Computer Science, Computer Science...
