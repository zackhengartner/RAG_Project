# RocketBot evaluation findings

RocketBot answers questions about the UToledo 2026–2027 catalog. It searches 1,041 catalog records, passes the top 4 to `openai/gpt-oss-20b`, and cites the records it used. This page reports how well the search and the answers work, and how much of the early tuning carries over to questions we never tuned on.

## Question sets

We tuned RocketBot on a small development set. Scores on that set are optimistic, so we wrote 120 new questions after freezing the system and split them in half.

| Set | Questions | Used for |
| --- | ---: | --- |
| Development | 20 answer questions, 31 retrieval questions | Building and tuning RocketBot |
| Validation | 60 (50 answerable + 10 the bot should decline) | Comparing methods and choosing settings |
| Test | 60 (50 answerable + 10 the bot should decline) | One final run of the chosen configuration |

- The system was frozen at commit `4e8e720` before any held-out question was written.
- Target records were drawn at random with fixed seeds: 40 courses, 20 plans of study, 20 degree requirements and 20 policies, plus 20 questions the catalog can't answer. Records and courses that the development set uses were skipped.
- Each category was split at random into validation and test.
- The selection rule was fixed before any held-out answers were seen: keep the deployed configuration unless another passes more than 2 more validation questions.

[evaluation/build_heldout_set.py](evaluation/build_heldout_set.py) builds the set, and [evaluation/README.md](evaluation/README.md) explains how to rerun everything.

## Retrieval

We scored six methods on all three sets with the same code. The brackets are 95% bootstrap intervals over questions.

| Method | Development Recall@4 (31) | Validation Recall@4 (50) | Test Recall@4 (50) |
| --- | ---: | ---: | ---: |
| Semantic (Vectorize) | 61.3% | 88.0% | 79.3% |
| BM25 keywords | 67.5% | 90.0% | 78.0% |
| Plain rank fusion | 73.9% | 90.0% | 81.7% |
| **Hybrid (deployed)** | **91.4%** [85.0, 97.3] | **92.0%** [85.0, 97.3] | **82.7%** [73.3, 91.2] |
| Hybrid + reranker | 85.0% | 91.7% | 85.8% |
| Hybrid + small plan chunks | 89.8% | 93.3% | 86.8% |

Hybrid's lead over semantic search, paired by question:

| Set | Hybrid minus semantic, Recall@4 | 95% interval |
| --- | ---: | --- |
| Development | +30.1 points | +18.0 to +42.7 |
| Validation | +4.0 points | −0.7 to +10.7 |
| Test | +3.3 points | −3.8 to +10.5 |

On the test set, hybrid put at least one correct record in the top 4 for **88%** of questions (Hit@4), and its mean reciprocal rank at 4 was 0.788. Full tables with Precision@K, MRR and K = 1, 10 and 25 are in [evaluation/runs/retrieval/](evaluation/runs/retrieval/).

### What this means

- **The development gains were partly overfitting.** We built hybrid's course, program and plan matching while looking at the development questions. Its 30-point lead there shrinks to 3–4 points on new questions, and those intervals include zero.
- **Hybrid is still never worse than semantic or BM25**, but on held-out questions we can't show it's better.
- **Two ideas we dropped during development tie hybrid on new questions.** The reranker and the small plan-term chunks lost to hybrid on development data. On validation and test they are within a few points of hybrid in either direction, and every interval includes zero. Dropping them was a decision based on overfit numbers.
- **The sets aren't the same difficulty.** Development questions often need two records, such as a course plus a plan. Held-out questions average about 1.25 labeled records, which suits plain semantic search. On the 8 multi-record questions in each held-out split, hybrid's Recall@4 was 75% vs. 75% for semantic on validation and 54% vs. 46% on test.

## Answers

The answer evaluation sends each question to `POST /ask`. An automatic grader checks each answer for key facts, a citation and, on out-of-scope questions, an abstention without invented details. An answerable question passes when at least 60% of its key facts appear. The grader is strict about wording, so we checked every failure against the catalog. We also checked every pass where the right record wasn't retrieved or a key fact was missing. The reviewed score is the headline. The auto-grader's score is shown next to it. Intervals are 95% Wilson intervals on the reviewed score.

| Set | Configuration | Passed | 95% interval | Auto-grader | Abstained correctly | Median latency |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| Development | Hybrid + 20B (live) | 18/20 | 70–97% | 18/20 | 4/4 | 1.4 s |
| Development | Hybrid + 120B | 19/20 | 76–99% | 19/20 | 4/4 | — |
| Validation | **Hybrid + 20B** | **56/60** | 84–97% | 57/60 | 10/10 | 0.95 s |
| Validation | Hybrid + 120B | 57/60 | 86–98% | 57/60 | 10/10 | 1.24 s |
| Test | **Hybrid + 20B** | **55/60** | 82–96% | 51/60 | 10/10 | 1.03 s |

Every answerable question in every run cited a source, and no run had request errors after retries. Across the 120 held-out answers from 20B, **3 stated something untrue**.

**How the reviewed scores differ from the auto-grader:**

- **Test, +4.** All four out-of-scope failures (H-A08, H-A09, H-A18, H-A19) were correct abstentions. Two got the backend's generic "couldn't find" reply for an old catalog year and a nonexistent course code. That reply doesn't restate the topic, which the grader requires. One said "couldn't locate", which the abstention check didn't recognize. One abstained without saying "Wi-Fi".
- **Validation, −1 for both models.** H-D09 asked what Computer Science graduates should be able to do. The learning-outcomes record wasn't retrieved, and both models wrote a plausible list from general knowledge ("AI", "secure and protect information systems") and presented it as the catalog's. The grader passed it on loose word matches.
- **Validation, +1 for 120B.** H-Y05 asked what GPA is needed to transfer into engineering. 120B answered 2.75, which is right. The grader also wanted the extra course requirements.
- **Judgment calls on test.** H-Y08 counts as a miss. The record says to consult an advisor, and the bot pointed to the College of Engineering policies instead. H-D19 counts as a pass, because it named the right course, CSET 4350, though it reasoned from the Cyber Security degree. Scored the other way, the test result would be 54 to 56 of 60.

The automatic scores are kept in the saved runs. We didn't change the grader after seeing test answers.

**Model choice.** 20B passed 56 and 120B 57 of 60 validation questions. That's within the pre-registered margin of 2, so we kept 20B, which is also faster (p95 1.6 s vs. 2.5 s). The test set was run once, on 20B only.

**Misses after review (20B):**

| Set | Question | What happened | Kind of miss |
| --- | --- | --- | --- |
| Test | H-Y09: Mechanical Engineering program director | Named Amy Bian, the director for Mechanical Engineering Technology. The record lists both directors, and the right answer is Sorin Cioc. | **Wrong**, record retrieved |
| Test | H-D04: Mechanical Engineering credit hours | Said 131 "with or without a concentration". The degree is 125 or 131 depending on the track. The overview record wasn't retrieved. | **Wrong**, retrieval miss |
| Validation | H-D09: Computer Science learning outcomes | Invented a list of outcomes when the outcomes record wasn't retrieved. | **Wrong**, retrieval miss |
| Test | H-P17: co-op terms in the Electrical Engineering plan | Search returned the Computer Science and Engineering plan, and the bot said it had no EE plan. | Abstained, retrieval miss |
| Test | H-Y17: minimum GPA to graduate | Search returned the honors GPA records, not the 2.0 rule, and the bot said it wasn't listed. | Abstained, retrieval miss |
| Test | H-Y08: where to find college-specific policies | Pointed to the College of Engineering policies, not to an advisor. | Off target |
| Validation | H-P03: Bioengineering courses in term 2 | Search returned course records instead of the plan, so the bot said it didn't have the plan. | Abstained, retrieval miss |
| Validation | H-D05: required actuarial courses | Listed 2 of the 5 required courses. | Incomplete |
| Validation | H-D06: math courses for Computer Science and Engineering | The requirements record was retrieved, but the bot said the math courses weren't listed. | Abstained when it shouldn't have |

All 40 course questions passed on both splits. Every miss is a plan, degree or policy question.

### Why test retrieval missed more plan and degree questions

Hybrid ranking pulls the named major's plan or degree requirements into the top 4 only when the question uses a trigger phrase such as "sample plan", "in the plan" or "degree requirements" ([backend/rag/keyword.py](backend/rag/keyword.py)). We wrote those triggers while working on the development questions. 18 of 21 development plan and degree questions use one, compared with 3 of 21 on validation and 6 of 20 on test. H-P17 ("the Electrical Engineering plan") and H-D04 ("the Mechanical Engineering BS") don't match any trigger, so the pinning never ran, although the program was detected correctly. Hybrid found a correct plan or degree record in the top 4 for 18 of 20 such questions on validation and 15 of 20 on test. This is the clearest example of overfitting to the development set. Triggering on a detected program name plus words like "plan", "BS" or "degree" is the next fix. It needs a fresh question set to measure, because the test set has now been used.

### Scoring fixes

Rereading the failed answers showed that some failures came from the grader, not the bot. We fixed the grader and rescored every saved run without new API calls (`--rescore`):

- "adviser" and "advisor" now match, as do Unicode hyphens and non-breaking spaces. This flipped RB-19 for 20B and RB-04 for 120B on development to passes.
- Markdown bold is stripped before matching, so "academic **alert**" matches "academic alert". This flipped H-Y20 for 120B on validation.

Both fixes were made before the test set was run.

The fixes apply to all configurations equally. The original development runs are kept in [evaluation/runs/development/](evaluation/runs/development/) next to the rescored ones.

## Development history

These experiments were run on the development set while building RocketBot, so the numbers are optimistic. The held-out results above supersede them.

| Attempt | What we found on development questions |
| --- | --- |
| Compare semantic, BM25 and hybrid | Hybrid Recall@4 was 73.9%, ahead of semantic (64.4%) and BM25 (49.4%). |
| Fix the technical electives record | Adding the missing 3, 3 and 2 credit breakdown gave the bot the facts in one place. |
| Add 325 smaller plan-of-study chunks | Hybrid Recall@4 fell from 79.2% to 65.5%, so we rolled them back. On held-out questions the chunks now tie hybrid. |
| Improve keyword and hybrid ranking | Skipping filler words and weighting titles raised BM25 Recall@4 from 51.7% to 69.4%. |
| Match the named course and program | Hybrid Recall@4 rose from 78.3% to 82.2% on the original 15 questions and from 96.9% to 100% on the 16 cross-program questions. Most of this gain didn't carry over to new questions. |
| Try a cross-encoder reranker | Recall@4 fell from 78.3% to 68.3%, so we kept hybrid. On held-out questions the reranker ties hybrid. |

## Limitations

- Each answer configuration was run once, and LLM output varies between runs.
- The review was done by one person, the developer. We checked every failure and every pass where the right record wasn't retrieved or a key fact was missing, but not the roughly 100 passes with the right record and every key fact.
- The grader matches key facts as text, so a correct answer worded differently can still fail. It also requires an abstention to restate the topic, which RocketBot's generic "couldn't find" reply doesn't do. We checked every failure against the catalog.
- Held-out questions were written from the records they target, which makes them easier for retrieval than real student questions.
