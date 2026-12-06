import os
import re
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parents[1] / ".env") # read settings from backend/.env


def courses_in_question(text, records):
    courses = []
    for record in records:
        code, separator, title = record.title.partition(" - ")
        if not separator or not re.fullmatch(r"[A-Z]{2,5} \d{4}", code):
            continue
        subject, number = code.lower().split()
        if not re.search(rf"\b{subject}[\s-]*{number}\b", text) and not re.search(rf"\b{re.escape(title.lower())}\b", text):
            continue
        courses.append((code, title, record.content))
    return courses


def course_prerequisites(content):
    match = re.search(r"Prerequisites:\s*(.+?)(?:\s+(?:Corequisites|Term Offered):|$)", content)
    if match:
        return match[1].strip()


def answer_course_offerings(question, records):
    text = question.lower()
    if not re.search(r"\b(normally|usually|typically|catalog)\b", text):
        return None
    if not re.search(r"\b(list|listed|lists|offered|offerings)\b", text):
        return None
    if re.search(r"\b(room|section|meeting|time|schedule|sample plan|plan of study)\b", text):
        return None # a catalog offering cannot confirm a specific class section

    courses = []
    for code, title, content in courses_in_question(text, records):
        offerings = re.search(r"Term Offered:\s*([^.!?\n]+)", content)
        if offerings:
            terms = [term.strip() for term in offerings[1].split(",")]
            courses.append((code, title, terms, content))

    seasons = set(re.findall(r"\b(spring|summer|fall|winter)\b", text))
    asks_about_both = bool(re.search(r"\bboth\b", text))
    if len(courses) == 2 and len(seasons) == 1 and asks_about_both:
        first_title, second_title = courses[0][1].lower(), courses[1][1].lower()
        if first_title in second_title or second_title in first_title:
            return None # avoid treating part of a longer title as a separate course
        term = seasons.pop().capitalize()
        offered = [code for code, _, terms, _ in courses if term in terms]
        if len(offered) == 2:
            opening = f"Yes. Both courses list {term} as a usual offering."
        elif offered:
            opening = f"No. Only {offered[0]} lists {term} as a usual offering."
        else:
            opening = f"No. Neither course lists {term} as a usual offering."
        details = [f"- **{code} — {title}** lists {', '.join(terms)}." for code, title, terms, _ in courses]
        return opening + "\n\n" + "\n".join(details) + "\n\nCheck the Schedule of Classes for actual sections."

    if len(courses) == 1 and not asks_about_both and re.search(r"\b(prerequisites?|before)\b", text):
        code, title, terms, content = courses[0]
        prerequisites = course_prerequisites(content)
        if prerequisites:
            return (f"**{code} — {title}** normally lists {', '.join(terms)}.\n\n"
                    f"**Prerequisites**\n\n{prerequisites}")
    return None


def answer_concurrent_enrollment(question, records):
    text = question.lower()
    if not re.search(r"\b(same semester|same term|concurrently|at the same time)\b", text):
        return None
    if not re.search(r"\b(can|may|allowed|possible)\b", text):
        return None

    courses = courses_in_question(text, records)
    answers = []
    for code, _, content in courses:
        prerequisites = course_prerequisites(content)
        if not prerequisites:
            continue
        for other_code, other_title, _ in courses:
            if other_code != code and f"{other_code} (may be taken concurrently)" in prerequisites:
                answers.append(
                    f"Yes. The catalog allows **{other_code} — {other_title}** alongside **{code}**.\n\n"
                    f"**{code} prerequisites**\n\n{prerequisites}"
                )
    if len(answers) == 1:
        return answers[0]


def answer_question(question, records):
    catalog_answer = answer_course_offerings(question, records) or answer_concurrent_enrollment(question, records)
    if catalog_answer:
        return catalog_answer # use the catalog fields directly when they answer the whole question

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None # let the backend start before a key is configured

    passages = []
    for record in records: # collect the catalog text groq can use as evidence
        passages.append(f"{record.title}\nCatalog year: {record.catalog_year}\n{record.content}")
    catalog_text = "\n\n".join(passages) # leave a blank line between records
    prompt = f"""Answer like a friendly UToledo catalog guide. Use the catalog records below as evidence.
Start with a short paragraph that answers the question and introduces any list that follows. Add useful details from the records, such as credit hours, the term, or how prerequisite choices work. Avoid guessing why a requirement exists.
Write in Markdown. If the question calls for several courses, requirements, or options, introduce the list in a short sentence and put each item on its own bullet. Include course codes and titles when available. Use short headings if the answer has multiple sections, and keep a simple answer to a paragraph.
For prerequisites, keep AND/OR relationships and minimum grades intact. If there are alternative groups, list them separately and explain whether the student needs one group or all items in a group.
Use a prerequisite's title only when a catalog record explicitly pairs that title with its course code. Otherwise list the code by itself. Keep any allowed concurrent courses separate from courses that must be completed before enrollment.
When a question asks when a course appears in a sample plan, give the listed term. Keep sample-plan terms separate from usual course offerings. Leave out order within a term, total program length, and other details the question did not ask for.
For questions about course offerings, match each course by code or exact title. Use only that course's own Term Offered field. When comparing courses, list each course's usual terms separately and then answer the comparison. A usual offering is not a guarantee that a section will run.
If the retrieved records only cover part of the question, say which part you can answer before listing it. Present a complete list only when the records cover it. If the records lack the information entirely, say so. Use the catalog year in the records when it matters.
The app displays the source links separately. Leave links and a sources section out of the answer.

CATALOG RECORDS:
{catalog_text}"""

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    completion_options = {"max_completion_tokens": 1200}
    if model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
        completion_options["max_completion_tokens"] = 4000 # leave room for reasoning and the visible answer
        completion_options["reasoning_effort"] = "low"

    with Groq(api_key=api_key, timeout=20.0, max_retries=0) as client: # close the client when the call finishes
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": prompt}, # send the instructions and catalog evidence
                {"role": "user", "content": question}, # send the student's question separately
            ],
            temperature=0.2,
            **completion_options,
        )

    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise RuntimeError("Groq reached the completion limit before finishing the answer.")
    answer = choice.message.content # read the first answer groq returned
    answer = (answer or "").strip()
    if not answer: # show an error in the chat when the model sends nothing
        raise RuntimeError("Groq returned an empty answer.")
    return answer
