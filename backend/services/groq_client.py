import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parents[1] / ".env") # read settings from backend/.env


def answer_question(question, records):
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
If the retrieved records only cover part of the question, say which part you can answer before listing it. Present a complete list only when the records cover it. If the records lack the information entirely, say so. Use the catalog year in the records when it matters.
The app displays the source links separately. Leave links and a sources section out of the answer.

CATALOG RECORDS:
{catalog_text}"""

    with Groq(api_key=api_key, timeout=20.0, max_retries=0) as client: # close the client when the call finishes
        response = client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            messages=[
                {"role": "system", "content": prompt}, # send the instructions and catalog evidence
                {"role": "user", "content": question}, # send the student's question separately
            ],
            temperature=0.2,
            max_completion_tokens=1200,
        )

    answer = response.choices[0].message.content # read the first answer groq returned
    answer = (answer or "").strip()
    if not answer: # show an error in the chat when the model sends nothing
        raise RuntimeError("Groq returned an empty answer.")
    return answer
