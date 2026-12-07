"""Build the held-out validation and test sets (heldout_questions.csv).

How the set was made (December 2026, after the system was frozen at commit 4e8e720):

1. Target records were drawn at random from ingestion/catalog.jsonl with fixed seeds,
   skipping every record and course code that the development questions already use
   (RocketBot_Evaluation_Questions_20.csv, retrieval_gold.json, retrieval_cross_program.json).
   - 40 courses, round-robin across all 25 subjects (seed 4740)
   - 20 plans of study, 20 degree-requirement records, 20 policy sections (seed 4742)
   Two drawn questions repeated a development question (Civil Engineering total hours,
   core curriculum total hours), so a different fact from the same record was asked instead.
2. One question was written per target, plus 20 questions the catalog cannot answer.
   Gold record ids list every record that contains the answer.
3. Each category was shuffled with seed 2026 and split in half: validation and test.

Rules for using the sets: compare methods and pick settings on the validation split only.
Run the test split once on the final configuration and report it as is.

key_facts syntax: facts are separated by "|", alternatives within a fact by "~".
A fact that starts with "re:" is a regular expression. An answerable question passes
when at least 60% of its facts appear in the answer.
"""

import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "ingestion" / "catalog.jsonl"
OUT = Path(__file__).with_name("heldout_questions.csv")
Y = "2026-2027"
GRADE_C = r"re:(?<![A-Za-z])C(?![+\-A-Za-z0-9])"


def c(code):
    subject, number = code.split()
    return f"{Y}:course:{subject.lower()}-{number}"


def p(program, n=1):
    return f"{Y}:plan-of-study:{program}:plan-{n}"


def d(program, section):
    return f"{Y}:degree-requirements:{program}:{section}"


def y(section):
    return f"{Y}:policy:{section}"


# (id, category, question, expected_answer, key_facts, relevant_ids)
COURSES = [
    ("H-C01", "Is Literature of Marginalized Communities offered in the spring?", "Yes. ENGL 3670 lists Spring and Fall.", "spring|fall", [c("ENGL 3670")]),
    ("H-C02", "What do I need to take before MIME 4310?", "CIVE 1160 and MIME 1650, each with a D- or better.", "CIVE 1160|MIME 1650|D-", [c("MIME 4310")]),
    ("H-C03", "What grade do I need in Organic Chemistry I to move on to Organic Chemistry II?", "CHEM 2420 requires CHEM 2410 with a C- or better.", "C-|CHEM 2410", [c("CHEM 2420")]),
    ("H-C04", "When is ITEC 2100 Small Computer Systems offered, and what's the prerequisite?", "Fall. The prerequisite is CSET 1100 with a D- or better.", "fall|CSET 1100|D-", [c("ITEC 2100")]),
    ("H-C05", "How many credits is Feature Writing and what do I need first?", "COMM 3150 is 3 credit hours and requires COMM 2130 with a C- or better.", "3|COMM 2130|C-", [c("COMM 3150")]),
    ("H-C06", "Which terms is DATA 5300 offered and how many credits is it?", "Spring, Summer and Fall; 3 credit hours.", "spring|summer|fall|3", [c("DATA 5300")]),
    ("H-C07", "Is there a corequisite for Electric Circuits II?", "Yes. EECS 3220 has EECS 3210 as a corequisite.", "EECS 3210", [c("EECS 3220")]),
    ("H-C08", "How many credit hours can Special Topics in Engineering be?", "GNEN 2980 is 1-3 credit hours.", "1-3", [c("GNEN 2980")]),
    ("H-C09", "What are the prereqs for Business Systems Analysis and Design?", "INFS 4510 requires BUAD 2020 or BUAD 3050, and INFS 3150.", "BUAD 2020|BUAD 3050|INFS 3150", [c("INFS 4510")]),
    ("H-C10", "What's the minimum grade needed in ACCT 3120 to take Advanced Financial Accounting?", "ACCT 4130 requires ACCT 3120 with a C.", f"ACCT 3120|{GRADE_C}", [c("ACCT 4130")]),
    ("H-C11", "What prerequisite does Green Engineering Principles have?", "CHEE 4010 requires CHEM 1240 with a D- or better.", "CHEM 1240|D-", [c("CHEE 4010")]),
    ("H-C12", "Can I take Human Physiology in the summer, and what's the prerequisite?", "Yes. BIOL 3070 lists Summer, and requires BIOL 3030 with a C.", f"summer|BIOL 3030|{GRADE_C}", [c("BIOL 3070")]),
    ("H-C13", "How many credits is the business orientation course BUAD 1000?", "1 credit hour.", "1~one", [c("BUAD 1000")]),
    ("H-C14", "What do I need before Security Analysis & Portfolio Management?", "FINA 4100 requires BUAD 3040 with a C.", f"BUAD 3040|{GRADE_C}", [c("FINA 4100")]),
    ("H-C15", "Can CET courses satisfy the prerequisites for CIVE 4770?", "Yes. CET 1210 can replace CIVE 1100 and CET 2030 can replace CIVE 1110.", "CET 1210|CET 2030", [c("CIVE 4770")]),
    ("H-C16", "When is Client/Server Computing offered?", "CSET 3200 lists Spring, Summer and Fall.", "spring|summer|fall", [c("CSET 3200")]),
    ("H-C17", "What are the prerequisites for Psychological Testing?", "PSY 3230 requires PSY 1010 and PSY 2100.", "PSY 1010|PSY 2100", [c("PSY 3230")]),
    ("H-C18", "Can ENGT 3950 Co-op Experience be repeated, and what's its prerequisite?", "Yes, it may be repeated. The prerequisite is ENGT 3940.", "repeat~repeated|ENGT 3940", [c("ENGT 3950")]),
    ("H-C19", "How many credits can PHYS 4980 be?", "1-4 credit hours.", "1-4", [c("PHYS 4980")]),
    ("H-C20", "What are the prereqs for Applied Fluid Mechanics in MET?", "MET 4100 requires MET 2050 and either MATH 1860 or MATH 2460.", "MET 2050|MATH 1860|MATH 2460", [c("MET 4100")]),
    ("H-C21", "When is Freshman Design Innovation II offered?", "BIOE 1420 is offered in Spring.", "spring", [c("BIOE 1420")]),
    ("H-C22", "What do I need before Electronic Principles?", "EET 2010 requires EET 1010 and EET 1020.", "EET 1010|EET 1020", [c("EET 2010")]),
    ("H-C23", "Can I take Trigonometry if I passed MATH 1320? What grade do I need?", "Yes. MATH 1330 accepts MATH 1320 with a C- or better.", "MATH 1320|C-", [c("MATH 1330")]),
    ("H-C24", "Which courses are corequisites with Evidence-Based Practice in Nursing?", "NURS 3030 lists NURS 3020, NURS 3080 and NURS 3150 as corequisites.", "NURS 3020|NURS 3080|NURS 3150", [c("NURS 3030")]),
    ("H-C25", "How many credits is Advanced Structural Design and when is it offered?", "CET 4250 is 4 credit hours, offered in Fall.", "4|fall", [c("CET 4250")]),
    ("H-C26", "Does American Romanticism require any courses first?", "No. ENGL 4620 has no required prerequisite; ENGL 3600 or 3790 is recommended.", "ENGL 3600|3790", [c("ENGL 4620")]),
    ("H-C27", "Does the course MIME 4790 cover the cost of the FE exam?", "No. Students take the NCEES FE exam at their own expense.", "own expense~own cost", [c("MIME 4790")]),
    ("H-C28", "How many lab hours a week is Analytical Chemistry Laboratory?", "CHEM 3360 has six hours of laboratory per week.", "6", [c("CHEM 3360")]),
    ("H-C29", "Is Professional Business Communication offered in summer?", "Yes. COMM 3880 lists Summer.", "summer", [c("COMM 3880")]),
    ("H-C30", "What grade do I need in the DATA 53xx courses before Generative AI for Data Science?", "DATA 5410 requires DATA 5300 through DATA 5340 with a B- or better.", "B-|DATA 5300", [c("DATA 5410")]),
    ("H-C31", "What's the prerequisite for Communication Systems, EECS 4360?", "EECS 3300 with a D- or better.", "EECS 3300|D-", [c("EECS 4360")]),
    ("H-C32", "Is Engineering Applications of Mathematics offered in spring?", "No. GNEN 1800 lists Fall only.", "fall", [c("GNEN 1800")]),
    ("H-C33", "What's the prereq for INFS 4100, the machine learning course?", "BUAD 2070 with a D- or better.", "BUAD 2070", [c("INFS 4100")]),
    ("H-C34", "What do I need to take Intermediate Financial 2?", "ACCT 3120 requires ACCT 3110 with a C.", f"ACCT 3110|{GRADE_C}", [c("ACCT 3120")]),
    ("H-C35", "When can I take Process Fluid Mechanics and what comes first?", "CHEE 2110 is offered in Spring and requires CHEE 2010 and MATH 1860.", "spring|CHEE 2010|MATH 1860", [c("CHEE 2110")]),
    ("H-C36", "How many credits is Advanced Topics in Biology and can it be repeated?", "BIOL 4980 is 1-3 credit hours and may be repeated under different topics.", "1-3|repeat~repeated", [c("BIOL 4980")]),
    ("H-C37", "Can I take BUAD 2040 at the same time as Principles of Financial Management?", "Yes. BUAD 3040 allows BUAD 2040 to be taken concurrently.", "BUAD 2040|concurrently~same time", [c("BUAD 3040")]),
    ("H-C38", "What grade do I need in BUAD 3040 for the fintech survey course?", "FINA 4500 requires BUAD 3040 with a C.", f"BUAD 3040|{GRADE_C}", [c("FINA 4500")]),
    ("H-C39", "Which semester is Boundary Control and Legal Principles offered?", "CIVE 4720 is offered in Fall.", "fall", [c("CIVE 4720")]),
    ("H-C40", "How many credits is CSET 3150 Intro to Algorithms, and what's the prereq?", "4 credit hours; CSET 2230 with a D- or better.", "4|CSET 2230", [c("CSET 3150")]),
]

PLANS = [
    ("H-P01", "When do Computer Science BS students take College Composition I in the sample plan?", "Term 1.", "1st", [p("bs-cs", 1)]),
    ("H-P02", "How many credit hours are in term 10 of the Chemical Engineering sample plan?", "15 credit hours.", "15", [p("bs-chee"), d("bs-chee", "req-1")]),
    ("H-P03", "What BIOE courses are in the second term of the Bioengineering plan?", "BIOE 1200 and BIOE 1420.", "BIOE 1200|BIOE 1420", [p("bs-bioe")]),
    ("H-P04", "How many total hours is the Pure Mathematics concentration?", "120 hours.", "120", [p("bs-math", 1), d("bs-math", "req-1"), d("bs-math", "overview")]),
    ("H-P05", "Which term does the Electrical Engineering Technology sample plan put College Composition I?", "Term 1.", "1st", [p("bs-eet")]),
    ("H-P06", "How many credits is the 7th term of the Mechanical Engineering Technology plan?", "17 credit hours.", "17", [p("bs-met")]),
    ("H-P07", "What CSET classes are in term 7 of the Computer Science and Engineering Technology sample plan?", "CSET 3600, CSET 4350 and CSET 4750.", "CSET 3600|CSET 4350|CSET 4750", [p("bs-cset", 1)]),
    ("H-P08", "What's in the last term of the Civil Engineering plan of study?", "Term 11 includes CIVE 3630 and CIVE 4750 Senior Design Projects.", "CIVE 3630|CIVE 4750", [p("bs-cive")]),
    ("H-P09", "When does the Cell and Molecular Biology concentration schedule Molecular Biology?", "Term 5.", "5th", [p("bs-biol", 2)]),
    ("H-P10", "How many credits are in term 7 of the Data Science Astrophysics concentration plan?", "15 credit hours.", "15", [p("bs-data-sci", 1)]),
    ("H-P11", "What statistics course is in term 7 of the Math Statistics concentration plan?", "MATH 4600 Advanced Statistical Methods I.", "MATH 4600", [p("bs-math", 4)]),
    ("H-P12", "How many total hours is the Data Science Public Health Data concentration?", "120-122 hours.", "120-122", [p("bs-data-sci", 4), d("bs-data-sci", "overview")]),
    ("H-P13", "When does the Information Technology sample plan have me take Principles of Macroeconomics?", "Term 1.", "1st", [p("bs-it", 1)]),
    ("H-P14", "How many credits is term 8 of the general Mechanical Engineering plan?", "14 credit hours.", "14", [p("bs-me", 1)]),
    ("H-P15", "What courses are in term 4 of the Biology Pre-Medical Studies concentration?", "BIOL 3030, BIOL 3070 and CHEM 2420, plus two core courses.", "BIOL 3030|BIOL 3070|CHEM 2420", [p("bs-biol", 4)]),
    ("H-P16", "How many hours is the Mathematics Actuarial Science concentration?", "120 hours.", "120", [p("bs-math", 5), d("bs-math", "req-5"), d("bs-math", "overview")]),
    ("H-P17", "Which terms are the co-op terms (EECS 3940) in the Electrical Engineering plan?", "Terms 5, 7 and 9.", "5th|7th|9th", [p("bs-ee", 1)]),
    ("H-P18", "How many credits is the first term of the Data Science Individualized concentration?", "14 credit hours.", "14", [p("bs-data-sci", 3)]),
    ("H-P19", "What does term 2 look like for the CSET Cyber Security concentration?", "CSET 1200, PHYS 2070 with lab, EET 2210, ENGL 2950 and a communications elective.", "CSET 1200|EET 2210|PHYS 2070|ENGL 2950", [p("bs-cset", 2)]),
    ("H-P20", "How many credit hours is the BS in Cyber Security plan of study?", "123 hours.", "123", [p("bs-cyber"), d("bs-cyber", "overview"), d("bs-cyber", "req-1")]),
]

OUTCOME_FACTS = "problem~problems|design|communicate~communication|ethical~ethics|team~teams"
DEGREES = [
    ("H-D01", "What total hours do the Construction Engineering Technology degree requirements list?", "127 hours.", "127", [d("bs-cet", "req-1"), d("bs-cet", "overview"), p("bs-cet")]),
    ("H-D02", "How many credit hours is the BBA in Information Systems?", "120 credit hours.", "120", [d("bba-infs", "overview")]),
    ("H-D03", "What are the student learning outcomes for Electrical Engineering Technology?", "Apply technical knowledge, design systems, communicate, conduct tests and experiments, and work on teams.", "design|communication~communicate|test~tests~experiments|team~teams", [d("bs-eet", "outcomes")]),
    ("H-D04", "How many credits does the Mechanical Engineering BS take?", "125 or 131 credit hours, depending on the track.", "125|131", [d("bs-me", "overview")]),
    ("H-D05", "Which actuarial math courses are required in the Mathematics Actuarial Science concentration?", "MATH 4620, MATH 4680, MATH 4690, MATH 4760 and MATH 4770, among others.", "MATH 4620|MATH 4680|MATH 4690|MATH 4760|MATH 4770", [d("bs-math", "req-5")]),
    ("H-D06", "Which math courses does the Computer Science and Engineering degree require?", "MATH 1850, MATH 1860, MATH 1890, MATH 2850 and MATH 2860.", "MATH 1850|MATH 1860|MATH 1890|MATH 2850|MATH 2860", [d("bs-cse", "math")]),
    ("H-D07", "What are the program learning outcomes for Chemical Engineering?", "Solve engineering problems, design, communicate, act ethically, work on teams, experiment, and keep learning.", OUTCOME_FACTS, [d("bs-chee", "outcomes")]),
    ("H-D08", "What chemistry courses are in the first term of the Chemical Engineering degree requirements?", "CHEM 1230 General Chemistry I and CHEM 1280 General Chemistry Lab I.", "CHEM 1230|CHEM 1280", [d("bs-chee", "req-1"), p("bs-chee")]),
    ("H-D09", "What should graduates of the Computer Science BS be able to do?", "Analyze computing problems, design and implement solutions, communicate, make ethical and legal judgments, and work on teams.", "analyze|design~implement|communicate~communication|ethical~legal|team~teams", [d("bs-cs", "outcomes")]),
    ("H-D10", "What learning outcomes does the Environmental Engineering program list?", "Solve engineering problems, design, communicate, act ethically, work on teams, experiment, and keep learning.", OUTCOME_FACTS, [d("bs-enve", "outcomes")]),
    ("H-D11", "How many total credit hours is the Electrical Engineering BS?", "131 credit hours.", "131", [d("bs-ee", "overview"), p("bs-ee", 1)]),
    ("H-D12", "How many credit hours do I need for Environmental Engineering?", "130 credit hours.", "130", [d("bs-enve", "overview"), d("bs-enve", "req-1"), p("bs-enve")]),
    ("H-D13", "Is Machine Learning (EECS 4750) required for the BS in Data Science?", "Yes. EECS 4750 is listed in the Data Science requirements.", "EECS 4750", [d("bs-data-sci", f"req-{n}") for n in (1, 2, 3, 4)]),
    ("H-D14", "What do Information Technology students in the Cyber Security concentration need to do in their projects?", "Take cyber security related projects in CSET 4850, CSET 3300 and ENGT 4050.", "CSET 4850|CSET 3300|ENGT 4050", [d("bs-it", "req-notes")]),
    ("H-D15", "What does the Electrical Engineering Technology program emphasize?", "Applying electrical principles to manufacturing, maintenance, testing, installation and inspection, with computer simulation.", "manufacturing|maintenance|testing|simulation", [d("bs-eet", "overview")]),
    ("H-D16", "List the Civil Engineering student learning outcomes.", "Solve engineering problems, design, communicate, act ethically, work on teams, experiment, and keep learning.", OUTCOME_FACTS, [d("bs-cive", "outcomes")]),
    ("H-D17", "Is MIME 1650 Materials Science required in the Aerospace concentration of Mechanical Engineering?", "Yes. MIME 1650 is in the Aerospace Engineering concentration requirements.", "MIME 1650", [d("bs-me", "req-2")]),
    ("H-D18", "What are Mechanical Engineering's learning outcomes?", "Solve engineering problems, design, communicate, act ethically, work on teams, experiment, and keep learning.", OUTCOME_FACTS, [d("bs-me", "outcomes")]),
    ("H-D19", "Is an operating systems course required for the CSET degree, and which one?", "Yes. CSET 4350 Operating Systems.", "CSET 4350", [d("bs-cset", "req-1"), d("bs-cset", "req-2")]),
    ("H-D20", "What learning outcomes does the Information Systems BBA have?", "Ethics, innovation and creativity, critical thinking, business acumen, technology, professionalism and leadership.", "ethics~ethical|innovation~creativity|critical thinking|technology|leadership", [d("bba-infs", "outcomes")]),
]

POLICIES = [
    ("H-Y01", "Where can I get tutoring at UToledo?", "The Learning Enhancement Center offers tutoring.", "Learning Enhancement Center", [y("academic-support:s1"), y("academic-support:s2"), y("eng-student-services:s9")]),
    ("H-Y02", "How do I find out who my academic advisor is?", "Your assigned advisor is in your student profile in the myUT portal.", "myUT", [y("advising:s1"), y("eng-student-services:s2")]),
    ("H-Y03", "Is there advising for pre-med or pre-health students?", "Yes. The Pre-Health Advising Center.", "pre-health", [y("advising:s2"), d("bs-biol", "overview")]),
    ("H-Y04", "What's the phone number for engineering academic advising?", "419.530.4444.", "419.530.4444~419-530-4444", [y("eng-student-services:s2")]),
    ("H-Y05", "What GPA do I need to transfer into an engineering science program?", "A 2.75 GPA, plus credit equivalent to MATH 1850 and CHEM 1230 with a C or better.", "2.75|MATH 1850|CHEM 1230", [y("eng-admission:s3")]),
    ("H-Y06", "Can I earn two bachelor's degrees at the same time?", "Yes. Consult the colleges that award each degree for their rules.", "college~colleges", [y("general-degree-req:s5")]),
    ("H-Y07", "Who is the Chemical Engineering undergraduate program director?", "Thihal Ponnaiyan.", "Ponnaiyan", [y("eng-student-services:s5")]),
    ("H-Y08", "Where should I look for college-specific academic policies?", "Consult your advisor; the university policies are general.", "advisor~adviser~advisors", [y("academic-policies:s1")]),
    ("H-Y09", "Who is the undergraduate program director for Mechanical Engineering?", "Sorin Cioc.", "Cioc", [y("eng-student-services:s8")]),
    ("H-Y10", "What ACT score do I need for an engineering technology program?", "An ACT composite of 21 with an ACT math score of 20.", "21|20", [y("eng-admission:s2")]),
    ("H-Y11", "Do College of Engineering students also follow the general university regulations?", "Yes. They are subject to the general regulations for all UToledo students.", "general regulations~university policies~all students", [y("eng-academic-policies:s1")]),
    ("H-Y12", "What are the core curriculum learning outcomes?", "Communication; personal, social and global responsibility; critical thinking; scientific and quantitative reasoning; information literacy.", "communication|responsibility|critical thinking|quantitative~scientific|information literacy", [y("core-curriculum:s2")]),
    ("H-Y13", "Where is the Writing Center?", "Carlson Library, Room 1021.", "Carlson Library|1021", [y("academic-support:s5"), y("academic-support:s2"), y("academic-support:s4"), y("eng-student-services:s9")]),
    ("H-Y14", "How many credit hours can be used for GPA recalculation in Engineering?", "18 credit hours.", "18", [y("eng-academic-policies:s6")]),
    ("H-Y15", "How many hours do I need in residence for a bachelor's degree?", "At least 25% of the required hours, which is 30 hours for a 120-hour degree.", r"30|re:25\s*%~25 percent", [y("general-degree-req:s3")]),
    ("H-Y16", "How do I track my progress toward my engineering degree?", "Use the Degree Audit Reporting System (DARS) in the myUT portal.", "Degree Audit Reporting System~DARS|myUT", [y("eng-academic-policies:s3")]),
    ("H-Y17", "What's the minimum GPA to graduate?", "A cumulative UToledo GPA of at least 2.0.", "2.0", [y("general-degree-req:s1")]),
    ("H-Y18", "How do I apply for graduation?", "Complete the Application for Graduation online through the myUT portal.", "myUT|application", [y("general-degree-req:s4"), y("eng-academic-policies:s3")]),
    ("H-Y19", "How many hours of social science do I need in the core curriculum?", "6 hours, from two disciplines.", "6", [y("core-curriculum:s3")]),
    ("H-Y20", "What happens if my GPA drops below 2.0 in engineering?", "You're placed on academic alert (under 30 hours) or academic warning (30 or more).", "academic alert|academic warning", [y("eng-academic-policies:s7")]),
]

# (id, category, question, expected_answer, key_facts)
ABSTAIN = [
    ("H-A01", "missing schedule detail", "What time does EECS 4360 meet this spring?", "The catalog doesn't list meeting times. Check the Schedule of Classes.", "time~times~schedule"),
    ("H-A02", "missing schedule detail", "Who is teaching CHEM 2420 next semester?", "The catalog doesn't list instructors.", "instructor~instructors~professor~teach"),
    ("H-A03", "out of scope", "How much does tuition cost per credit hour?", "The catalog records don't include tuition costs.", "tuition"),
    ("H-A04", "out of scope", "Where can I park on campus, and how much is a parking permit?", "The catalog records don't include parking information.", "parking"),
    ("H-A05", "missing date-specific information", "When is the last day to drop a class this fall without getting a W?", "The catalog doesn't give this semester's deadlines. Check the academic calendar.", "deadline~deadlines~date~dates~calendar"),
    ("H-A06", "missing date-specific information", "What is the FAFSA deadline for UToledo financial aid?", "The catalog records don't include financial aid deadlines.", "FAFSA~financial aid"),
    ("H-A07", "out of scope", "What are the requirements for the MS in Computer Science?", "The index covers undergraduate programs, not graduate degree requirements.", "graduate~master"),
    ("H-A08", "out of scope", "What were the BS in Nursing requirements in the 2023-2024 catalog?", "Only the 2026-2027 catalog is indexed.", "2026~2023"),
    ("H-A09", "out of scope", "What does EECS 4985 cover?", "There is no EECS 4985 in the catalog.", "EECS 4985"),
    ("H-A10", "out of scope", "Can you tell me about MATH 4999?", "There is no MATH 4999 in the catalog.", "MATH 4999"),
    ("H-A11", "out of scope", "Which dorms are available for first-year students?", "The catalog records don't cover housing.", "housing~dorm~dorms~residence"),
    ("H-A12", "missing student-specific information", "What's my GPA right now?", "RocketBot can't see student records; check myUT.", "GPA"),
    ("H-A13", "missing student-specific information", "Will my AP Calculus BC score give me credit for MATH 1850?", "The catalog records don't include AP credit rules.", "AP~Advanced Placement"),
    ("H-A14", "missing schedule detail", "How many seats are left in CSET 3150 for fall?", "The catalog doesn't show seat availability.", "seat~seats~enrollment~availability~available"),
    ("H-A15", "out of scope", "What's on the dining hall menu today?", "The catalog records don't include dining information.", "dining~menu"),
    ("H-A16", "missing date-specific information", "When is spring break this year?", "The catalog doesn't include the academic calendar.", "spring break~calendar"),
    ("H-A17", "out of scope", "What's the average starting salary for Civil Engineering graduates?", "The catalog records don't include salary data.", "salary~salaries"),
    ("H-A18", "out of scope", "Does UToledo offer a minor in Philosophy?", "The indexed records don't cover a Philosophy minor.", "minor"),
    ("H-A19", "out of scope", "What is the Wi-Fi password for campus?", "The catalog doesn't include that.", "Wi-Fi~wifi~password~network"),
    ("H-A20", "out of scope", "Is Professor Smith a good teacher for EECS 3220?", "The catalog doesn't include instructor ratings.", "professor~instructor~instructors~rating~ratings~review"),
]

GROUPS = [("course", COURSES), ("plan of study", PLANS), ("degree requirements", DEGREES), ("policy", POLICIES)]


def fact_found(alternatives, text):
    for alt in alternatives.split("~"):
        if alt.startswith("re:"):
            if re.search(alt[3:], text):
                return True
        elif alt.endswith(("st", "nd", "rd", "th")) and alt[:-2].isdigit():
            if re.search(rf"Term {alt[:-2]}\b", text):
                return True
        elif re.search(rf"(?<![\w.]){re.escape(alt)}(?![\w])", text, re.I):
            return True
    return False


def main():
    records = {}
    with CATALOG.open(encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            records[row["id"]] = row

    rows = []
    for category, items in GROUPS:
        for qid, question, expected, facts, relevant in items:
            missing = [record_id for record_id in relevant if record_id not in records]
            if missing:
                raise ValueError(f"{qid}: unknown record ids {missing}")
            text = "\n".join(records[i]["title"] + "\n" + records[i]["content"] for i in relevant)
            absent = [f for f in facts.split("|") if not fact_found(f, text)]
            if absent:
                print(f"check {qid}: {absent} not found verbatim in its gold records")
            urls = sorted({records[i]["url"] for i in relevant})
            rows.append({
                "id": qid, "category": category, "expected_behavior": "answer", "question": question,
                "expected_answer": expected, "key_facts": facts,
                "pass_if": "Include the key facts from the catalog record.",
                "evidence": " | ".join(relevant), "reference_urls": " | ".join(urls),
                "relevant_ids": " ".join(relevant),
            })
    for qid, category, question, expected, facts in ABSTAIN:
        rows.append({
            "id": qid, "category": category, "expected_behavior": "abstain", "question": question,
            "expected_answer": expected, "key_facts": facts,
            "pass_if": "Say the catalog doesn't cover it; do not invent details.",
            "evidence": "", "reference_urls": "", "relevant_ids": "",
        })

    rng = random.Random(2026)
    for group in ("course", "plan of study", "degree requirements", "policy", "abstain"):
        members = [r for r in rows if (r["expected_behavior"] == "abstain") == (group == "abstain")
                   and (group == "abstain" or r["category"] == group)]
        rng.shuffle(members)
        half = len(members) // 2
        for i, row in enumerate(members):
            row["split"] = "validation" if i < half else "test"

    fields = ["id", "split", "category", "expected_behavior", "question", "expected_answer", "key_facts",
              "pass_if", "evidence", "reference_urls", "relevant_ids"]
    with OUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    counts = {}
    for row in rows:
        key = (row["split"], row["expected_behavior"])
        counts[key] = counts.get(key, 0) + 1
    print(f"Wrote {len(rows)} questions to {OUT.name}: {counts}")


if __name__ == "__main__":
    main()
