import re
from collections import Counter
from math import log1p


STOP_WORDS = set(
    ("a an and are as at be before but can class classes could do does for from "
     "had has have how i in is it me my of on or should so take that the them they "
     "this to was what when where which will with would you your").split()
)


def tokenize(text):
    text = re.sub(r"\b([a-z]{2,5})(\d{4})\b", r"\1 \2", text.lower()) # match eecs3540 and eecs 3540 the same way
    words = re.findall(r"[a-z0-9]+", text)
    return [word for word in words if word not in STOP_WORDS]


class BM25:
    def __init__(self, records):
        self.postings = {}
        self.lengths = {}
        for record_id, record in records.items():
            title = tokenize(record["title"])
            tokens = title + title + tokenize(record["content"]) # give course and program names in titles more weight
            self.lengths[record_id] = len(tokens)
            for term, count in Counter(tokens).items():
                if term not in self.postings:
                    self.postings[term] = []
                self.postings[term].append((record_id, count))

        total_documents = len(records)
        self.average_length = sum(self.lengths.values()) / max(total_documents, 1)
        self.idf = {}
        for term, postings in self.postings.items():
            frequency = len(postings)
            term_weight = (total_documents - frequency + 0.5) / (frequency + 0.5)
            self.idf[term] = log1p(term_weight) # give rare words more weight

    def search(self, question, top_k=25, allowed_ids=None):
        k1 = 1.5 # limit how much repeated words can help a record
        b = 0.75 # account for different record lengths
        scores = {}
        seen_terms = set()
        for term in tokenize(question):
            if term in seen_terms:
                continue
            seen_terms.add(term)
            for record_id, count in self.postings.get(term, ()):
                if allowed_ids is not None and record_id not in allowed_ids:
                    continue
                length_ratio = self.lengths[record_id] / self.average_length
                denominator = count + k1 * (1 - b + b * length_ratio)
                points = self.idf[term] * count * (k1 + 1) / denominator
                scores[record_id] = scores.get(record_id, 0.0) + points
        return sorted(scores, key=lambda record_id: (-scores[record_id], record_id))[:top_k]


def reciprocal_rank_fusion(semantic_ids, keyword_ids, top_k=25):
    scores = {}
    for ranking in (semantic_ids, keyword_ids):
        seen = set()
        for record_id in ranking:
            if record_id in seen:
                continue
            seen.add(record_id)
            points = 1 / (10 + len(seen)) # give the first few results more influence
            scores[record_id] = scores.get(record_id, 0.0) + points
    return sorted(scores, key=lambda record_id: (-scores[record_id], record_id))[:top_k]


def normalize_program_question(question):
    text = re.sub(r"\bIT\b", "information technology", question).lower()
    text = re.sub(r"\bcse\b", "computer science and engineering", text)
    text = re.sub(r"\bbsn\b", "nursing", text)
    text = re.sub(r"\bcybersecurity\b", "cyber security", text)
    text = re.sub(r"\bit(?=\s+cyber security\b)", "information technology", text)
    return re.sub(r"\bmath\b(?![\s-]*\d{4}\b)", "mathematics", text) # leave math course codes alone


def find_program(question, records):
    names = {}
    for record_id, record in records.items():
        if record["category"] in ("plan_of_study", "degree_requirements"):
            slug = record_id.split(":")[2]
            if slug not in names:
                name = record["title"].split(" - ", 1)[0].lower()
                name = re.sub(r"^(bs in |b\.a\. in |bba |bachelor of science in )", "", name)
                names[slug] = name.split(" (", 1)[0]

    text = normalize_program_question(question)
    matches = []
    for slug, name in names.items():
        for match in re.finditer(rf"\b{re.escape(name)}\b", text):
            matches.append((slug, match.start(), match.end()))

    programs = set()
    for slug, start, end in matches:
        is_track = text[end:].startswith(" concentration")
        keep_name = True
        for _, other_start, other_end in matches:
            if other_start <= start and end <= other_end and other_end - other_start > end - start:
                keep_name = False # use the longer name when two program names overlap
                break
            if is_track and other_end <= start:
                keep_name = False # a concentration name can also be the name of another program
                break
        if keep_name:
            programs.add(slug)
    if len(programs) == 1:
        return next(iter(programs))


def named_tracks(question, record_ids, records):
    words = set(tokenize(question))
    tracks = []
    for record_id in record_ids:
        program, _, track = records[record_id]["title"].partition(" - ")
        if "concentration" not in track.lower():
            continue
        track_words = set(tokenize(track)) - set(tokenize(program))
        track_words -= {"bachelor", "bs", "concentration", "no", "science"}
        if words.intersection(track_words):
            tracks.append(record_id)
    return tracks


def find_course_id(question, records, year):
    matches = set()
    for subject, number in re.findall(r"\b([a-z]{2,5})[\s-]*(\d{4})\b", question, re.I):
        record_id = f"{year}:course:{subject.lower()}-{number}"
        if record_id in records:
            matches.add(record_id)
    if len(matches) == 1:
        return matches.pop()


def find_source_candidates(question, ranked_ids, records, category, program, code, keyword_index):
    candidates = []
    for record_id in ranked_ids:
        if records[record_id]["category"] == category:
            candidates.append(record_id)

    if program:
        program_ids = set()
        for record_id, record in records.items():
            if record["category"] == category and record_id.split(":")[2] == program:
                program_ids.add(record_id)
        if program_ids:
            if category == "plan_of_study":
                program_ids = choose_plan_ids(question, program_ids, records, code)
            candidates = [record_id for record_id in candidates if record_id in program_ids]
            program_question = normalize_program_question(question)
            keyword_matches = keyword_index.search(program_question, allowed_ids=program_ids)
            for record_id in keyword_matches:
                if record_id not in candidates:
                    candidates.append(record_id)
            if category == "plan_of_study":
                tracks = named_tracks(program_question, keyword_matches, records)
                if tracks:
                    candidates = tracks[:1] # prefer the concentration named in the question

    if code and category == "plan_of_study":
        matching_plans = [record_id for record_id in candidates if code in records[record_id]["content"].upper()]
        if matching_plans:
            candidates = matching_plans
    return candidates


def choose_plan_ids(question, program_ids, records, code):
    if code:
        matching = set()
        for record_id in program_ids:
            if code in records[record_id]["content"].upper():
                matching.add(record_id)
        if matching:
            return matching # keep plans that list the course
        return program_ids

    if not re.search(r"\b(credits?|terms)\b", question, re.I):
        return program_ids

    full_plans = set()
    general_plans = set()
    for record_id in program_ids:
        if record_id.rsplit(":", 1)[-1].startswith("plan-"):
            full_plans.add(record_id)
            title = records[record_id]["title"].lower()
            if "concentration" not in title or "no concentration" in title:
                general_plans.add(record_id)
    if general_plans and "concentration" not in question.lower():
        return general_plans
    if full_plans:
        return full_plans
    return program_ids


def keep_requested_sources(question, ranked_ids, records, year, keyword_index=None):
    categories = []
    if re.search(r"\b(sample plan|plan of study|study plan|degree plan|semester plan|curriculum map|in the plan|cse plan)\b", question, re.I):
        categories.append("plan_of_study")
    if re.search(r"\bdegree requirements\b", question, re.I):
        categories.append("degree_requirements")
    if not categories:
        return ranked_ids

    program = None
    if keyword_index is not None:
        program = find_program(question, records)
    selected = ranked_ids[:4]
    exact_id = None
    code = None
    if "plan_of_study" in categories:
        exact_id = find_course_id(question, records, year)
        if exact_id:
            code = records[exact_id]["course_code"]
            selected = [exact_id] + [record_id for record_id in selected if record_id != exact_id]
            selected = selected[:4] # keep the exact course above the plan results

    for category in categories:
        candidates = find_source_candidates(question, ranked_ids, records, category, program, code, keyword_index)
        if not candidates or any(record_id in selected for record_id in candidates):
            continue
        for index in range(len(selected) - 1, 0, -1): # keep the first result and replace a lower one
            current_id = selected[index]
            if current_id == exact_id:
                continue
            current_category = records[current_id]["category"]
            other_categories = [records[record_id]["category"] for record_id in selected if record_id != current_id]
            required = current_category in categories and current_category != category
            if not required or current_category in other_categories:
                selected[index] = candidates[0]
                break

    remaining = [record_id for record_id in ranked_ids if record_id not in selected]
    return (selected + remaining)[:len(ranked_ids)]


def rank_hybrid(question, semantic_ids, keyword_ids, records, year, keyword_index, top_k=25):
    ranked_ids = reciprocal_rank_fusion(semantic_ids, keyword_ids, top_k=top_k)
    return keep_requested_sources(question, ranked_ids, records, year, keyword_index)
