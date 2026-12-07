#!/usr/bin/env python3
"""RocketBot RAG Evaluation Harness.

Benchmarks RocketBot's FastAPI `POST /ask` endpoint (local or hosted on Render)
against the 20-question UToledo academic advising benchmark
(`RocketBot_Evaluation_Questions_20.csv`).

Uses Python 3 standard library only (zero external dependencies).

Examples:
    # Verify the full pipeline locally with deterministic mock responses
    python3 evaluation/run_eval.py --dry-run

    # Benchmark the local FastAPI backend (defaults to http://127.0.0.1:8000/ask)
    python3 evaluation/run_eval.py

    # Benchmark the hosted Render backend
    python3 evaluation/run_eval.py --endpoint https://<your-render-url>/ask

    # Customize request/response field names and auth header if needed
    python3 evaluation/run_eval.py \
        --endpoint https://<your-render-url>/ask \
        --question-field query \
        --answer-field data.answer \
        --sources-field data.sources \
        --header "Authorization: Bearer <token>"
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CSV_PATH = SCRIPT_DIR / "RocketBot_Evaluation_Questions_20.csv"
DEFAULT_OUT_DIR = SCRIPT_DIR / "results"
DEFAULT_ENDPOINT = "http://127.0.0.1:8000/ask"

# Common response field aliases used only when the caller leaves --answer-field
# or --sources-field at their defaults and the default key is absent.
ANSWER_FIELD_ALIASES = ("answer", "response", "reply", "text", "output", "message", "content")
SOURCES_FIELD_ALIASES = ("sources", "citations", "references", "documents", "chunks", "context")

WORD_NUMBERS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "first": "1st",
    "second": "2nd",
    "third": "3rd",
    "fourth": "4th",
    "fifth": "5th",
    "sixth": "6th",
    "seventh": "7th",
    "eighth": "8th",
    "ninth": "9th",
    "tenth": "10th",
    "eleventh": "11th",
}

STOPWORDS = {
    "a", "about", "across", "actual", "after", "all", "also", "an", "and",
    "appears", "are", "as", "ask", "at", "be", "better", "both", "but", "by",
    "can", "check", "class", "classes", "count", "counts", "course", "courses",
    "credit", "credits", "dataset", "do", "does", "don", "dont", "doesn",
    "doesnt", "each", "either", "entry", "establish", "file", "files", "fill",
    "followed", "for", "from", "give", "grade", "grades", "have", "hours",
    "how", "in", "into", "is", "it", "its", "list", "listed", "lists", "may",
    "meet", "minimum", "names", "need", "no", "not", "of", "official", "on",
    "only", "or", "other", "page", "part", "plan", "puts", "refer", "require",
    "required", "requires", "row", "sample", "say", "says", "see", "separate",
    "show", "shows", "still", "taken", "term", "terms", "that", "the", "their",
    "there", "these", "this", "threshold", "to", "total", "two", "uploaded",
    "use", "usual", "what", "which", "with", "yes", "you", "your",
}

ABSTENTION_CUES = (
    "do not give",
    "don't give",
    "does not give",
    "doesn't give",
    "do not provide",
    "don't provide",
    "does not provide",
    "doesn't provide",
    "do not list",
    "don't list",
    "does not list",
    "doesn't list",
    "do not establish",
    "don't establish",
    "does not establish",
    "doesn't establish",
    "do not confirm",
    "don't confirm",
    "does not confirm",
    "doesn't confirm",
    "do not include",
    "don't include",
    "does not include",
    "doesn't include",
    "do not specify",
    "don't specify",
    "does not specify",
    "doesn't specify",
    "do not contain",
    "don't contain",
    "does not contain",
    "doesn't contain",
    "do not have",
    "don't have",
    "does not have",
    "doesn't have",
    "not provided",
    "not available",
    "not listed",
    "not specified",
    "not included",
    "not in the",
    "no information",
    "cannot confirm",
    "can't confirm",
    "unable to confirm",
    "cannot determine",
    "can't determine",
    "unable to determine",
    "cannot verify",
    "can't verify",
    "outside the",
    "missing from",
    "no meeting time",
    "no room",
    "no withdrawal deadline",
    "no transfer equivalency",
    "couldn't find",
    "could not find",
    "not enough information",
    "don't have enough information",
    "do not have enough information",
    "lack the information",
    "lacks the information",
    "lacks information",
    "cannot answer",
    "can't answer",
    "unable to answer",
    "unknown",
)

# Phrases that strongly suggest the model refused/abstained on a question it
# should have answered directly.
HARD_REFUSAL_CUES = (
    "i don't have information",
    "i do not have information",
    "i don't have access",
    "i do not have access",
    "not in the uploaded files",
    "not in my knowledge base",
    "cannot answer this question",
    "can't answer this question",
    "unable to answer",
    "no relevant documents found",
    "i could not find",
    "i couldn't find",
)

# Patterns that flag likely hallucinated specifics on abstain questions.
HALLUCINATION_PATTERNS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "missing schedule detail": [
        ("invented clock time", re.compile(r"\b\d{1,2}:\d{2}\s*(?:am|pm|a\.m\.|p\.m\.)\b", re.I)),
        ("invented room number", re.compile(r"\b(?:room|rm\.?|hall|bldg|ni|ne|pl|uh|hh|bo)\s*#?\s*\d{3,4}[a-z]?\b", re.I)),
    ],
    "missing date-specific information": [
        (
            "invented calendar date",
            re.compile(
                r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december"
                r"|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?\b",
                re.I,
            ),
        ),
        ("invented numeric date", re.compile(r"\b\d{1,2}/\d{1,2}/(?:20)?\d{2}\b")),
    ],
    "missing student-specific information": [
        ("claimed guaranteed transfer", re.compile(r"\b(?:yes,?\s+it\s+(?:will|does)\s+count|automatically\s+transfers?\s+as\s+eecs\s*1510)\b", re.I)),
    ],
    "missing catalog field": [
        ("claimed confirmed spring offering", re.compile(r"\b(?:yes,?\s+eecs\s*4120\s+is\s+offered\s+in\s+spring|is\s+never\s+offered\s+in\s+spring)\b", re.I)),
    ],
}

DOMAIN_PHRASES = (
    "schedule of classes",
    "undergraduate catalog",
    "transfer credit",
    "degree audit",
    "add, drop, withdraw",
    "withdrawal deadline",
    "part of term",
    "registrar",
    "advisor",
    "concurrently",
    "co-op",
    "senior design",
    "technical elective",
    "macroeconomics",
    "microeconomics",
    "embedded systems",
    "data communications",
    "discrete structures",
    "course descriptions",
    "fall",
    "spring",
    "summer",
)

COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,5})\s*[-]?\s*(\d{4})\b")
GRADE_RE = re.compile(r"(?<![A-Za-z0-9])([A-DF][+-])(?![A-Za-z0-9])")
RANGE_RE = re.compile(r"\b(\d+)\s*[–—-]\s*(\d+)\b")
ORDINAL_RE = re.compile(r"\b(\d+(?:st|nd|rd|th))\b", re.I)
NUMBER_RE = re.compile(r"\b(\d+)\b")
URL_RE = re.compile(r"https?://[^\s<>\"'\)\],;]+", re.I)


def normalize_text(text: str) -> str:
    """Normalize typography and whitespace for reliable matching."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub("[\u2010\u2011\u2012]", "-", text)  # hyphen variants, including the non-breaking hyphen
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"\badviser", "advisor", text, flags=re.I)  # both spellings are standard
    text = re.sub(r"\*\*|__|`", "", text)  # drop Markdown bold/code marks: "academic **alert**" -> "academic alert"
    return re.sub(r"\s+", " ", text).strip()


def normalize_url(url: str) -> str:
    """Normalize URL for comparison by stripping trailing slash/punctuation."""
    return url.strip().rstrip(".,;:)/").lower()


def extract_required_facts(expected_answer: str, expected_behavior: str) -> list[dict[str, str]]:
    """Extract structured, verifiable key facts from the CSV ground-truth answer.

    Returns a list of dicts: {"label": str, "kind": str, "canonical": str}.
    """
    norm = normalize_text(expected_answer)
    lower = norm.lower()
    facts: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add_fact(kind: str, label: str, canonical: str) -> None:
        key = (kind, canonical.lower())
        if key not in seen:
            seen.add(key)
            facts.append({"kind": kind, "label": label, "canonical": canonical})

    # 1. Course codes (e.g., EECS 4760, MATH 1890, ECON 1150)
    course_nums: set[str] = set()
    for dept, num in COURSE_CODE_RE.findall(norm):
        code = f"{dept.upper()} {num}"
        course_nums.add(num)
        add_fact("course_code", code, code)

    # 2. Minimum grades (e.g., D-, C-)
    for grade in GRADE_RE.findall(norm):
        add_fact("grade", grade.upper(), grade.upper())

    # 3. Numeric ranges (e.g., 1-4 credits) — skip catalog year ranges like 2026-27
    range_nums: set[str] = set()
    for lo, hi in RANGE_RE.findall(norm):
        if len(lo) == 4 and lo.startswith("20"):
            continue
        add_fact("range", f"{lo}-{hi}", f"{lo}-{hi}")
        range_nums.add(lo)
        range_nums.add(hi)

    # 4. Ordinals (e.g., 1st, 5th, 7th, 8th, 9th, 10th, 11th)
    for ord_tok in ORDINAL_RE.findall(lower):
        add_fact("ordinal", ord_tok, ord_tok)

    # 5. Standalone numbers & written numbers (e.g., 131, 4, 3, 2, eight -> 8, three -> 3)
    for word, digit in WORD_NUMBERS.items():
        if re.search(rf"\b{re.escape(word)}\b", lower):
            if digit.endswith(("st", "nd", "rd", "th")):
                add_fact("ordinal", digit, digit)
            else:
                add_fact("number", f"{word}/{digit}", digit)

    for num in NUMBER_RE.findall(norm):
        if num in course_nums or num in range_nums:
            continue
        # Skip 4-digit years and 2-digit catalog year suffixes like 2026-27
        if (len(num) == 4 and num.startswith("20")) or re.search(rf"20\d{{2}}-{num}\b", norm):
            continue
        add_fact("number", num, num)

    # 6. Domain key phrases present in expected_answer
    for phrase in DOMAIN_PHRASES:
        if re.search(rf"\b{re.escape(phrase)}\b", lower):
            add_fact("phrase", phrase, phrase)

    # 7. Fallback informative tokens if fewer than 2 structured facts were found
    if len(facts) < 2:
        tokens = re.findall(r"\b[a-z][a-z0-9-]{3,}\b", lower)
        for tok in tokens:
            if tok in STOPWORDS:
                continue
            add_fact("keyword", tok, tok)
            if len(facts) >= 4:
                break

    # For abstain rows, ensure at least the key guidance resource terms are captured
    if expected_behavior == "abstain" and not facts:
        add_fact("phrase", "registrar", "registrar")

    return facts


def classify_fact(text: str) -> dict[str, Any]:
    """Turn one key_facts alternative into a structured fact."""
    text = text.strip()
    if text.startswith("re:"):
        return {"kind": "regex", "label": text, "canonical": text[3:]}
    code = COURSE_CODE_RE.fullmatch(text)
    if code:
        canonical = f"{code.group(1).upper()} {code.group(2)}"
        return {"kind": "course_code", "label": canonical, "canonical": canonical}
    if GRADE_RE.fullmatch(text):
        return {"kind": "grade", "label": text.upper(), "canonical": text.upper()}
    if re.fullmatch(r"\d+-\d+", text):
        return {"kind": "range", "label": text, "canonical": text}
    if ORDINAL_RE.fullmatch(text):
        return {"kind": "ordinal", "label": text.lower(), "canonical": text.lower()}
    if text.isdigit():
        return {"kind": "number", "label": text, "canonical": text}
    return {"kind": "phrase", "label": text, "canonical": text.lower()}


def parse_key_facts(spec: str) -> list[dict[str, Any]]:
    """Parse the key_facts column: facts split by "|", alternatives within a fact by "~"."""
    facts = []
    for part in spec.split("|"):
        alternatives = [classify_fact(alt) for alt in part.split("~") if alt.strip()]
        if alternatives:
            facts.append({"kind": "any", "label": part.strip(), "alternatives": alternatives})
    return facts


def fact_matches_answer(fact: dict[str, Any], answer_norm: str) -> bool:
    """Return True if a structured fact appears in the normalized model answer."""
    kind = fact["kind"]
    if kind == "any":
        return any(fact_matches_answer(alt, answer_norm) for alt in fact["alternatives"])
    canon = fact["canonical"]
    lower = answer_norm.lower()

    if kind == "regex":
        return bool(re.search(canon, answer_norm))

    if kind == "course_code":
        dept, num = canon.split(" ", 1)
        return bool(re.search(rf"\b{re.escape(dept)}\s*[-]?\s*{re.escape(num)}\b", answer_norm, re.I))

    if kind == "grade":
        letter, sign = canon[0], canon[1]
        sign_word = "minus" if sign == "-" else "plus"
        pattern = (
            rf"(?<![A-Za-z0-9]){re.escape(letter)}\s*{re.escape(sign)}(?![A-Za-z0-9])"
            rf"|\b{re.escape(letter)}\s+{sign_word}\b"
        )
        return bool(re.search(pattern, answer_norm, re.I))

    if kind == "range":
        lo, hi = canon.split("-", 1)
        pattern = rf"\b{re.escape(lo)}\s*(?:-|to|through|–|—)\s*{re.escape(hi)}\b"
        return bool(re.search(pattern, lower))

    if kind == "ordinal":
        # Match either "10th" or "tenth" or "term 10"
        num_part = re.sub(r"(st|nd|rd|th)$", "", canon)
        words = [w for w, d in WORD_NUMBERS.items() if d == canon]
        alts = [re.escape(canon), rf"term\s+{re.escape(num_part)}"] + [re.escape(w) for w in words]
        return bool(re.search(rf"\b(?:{'|'.join(alts)})\b", lower))

    if kind == "number":
        words = [w for w, d in WORD_NUMBERS.items() if d == canon]
        alts = [re.escape(canon)] + [re.escape(w) for w in words]
        return bool(re.search(rf"\b(?:{'|'.join(alts)})\b", lower))

    # phrase / keyword (allow simple singular/plural variation)
    if canon == "add, drop, withdraw":
        return bool(re.search(r"add[,\s/]+drop[,\s/]+withdraw|withdraw(?:al)?\s+deadline", lower))
    base = canon[:-1] if len(canon) > 4 and canon.endswith("s") and not canon.endswith("ss") else canon
    pattern = r"[\s-]+".join(re.escape(word) for word in base.split())  # "transfer credit" also matches "transfer-credit"
    return bool(re.search(rf"(?<![\w]){pattern}s?(?![\w])", lower))


def extract_expected_polarity(expected_answer: str) -> str | None:
    """Detect whether the expected answer begins with an explicit Yes or No."""
    norm = normalize_text(expected_answer).lower()
    if re.match(r"^yes\b", norm):
        return "yes"
    if re.match(r"^no\b", norm):
        return "no"
    return None


def check_polarity(expected_polarity: str | None, answer_norm: str) -> tuple[bool, str | None]:
    """Check whether the model's opening polarity contradicts an explicit Yes/No gold answer."""
    if expected_polarity is None:
        return True, None
    head = answer_norm[:120].lower().strip()
    starts_yes = bool(re.match(r"^(?:yes|correct|that'?s right|indeed)\b", head))
    starts_no = bool(re.match(r"^(?:no|nope|not yet|unfortunately,?\s+no)\b", head))

    if expected_polarity == "yes":
        if starts_no:
            return False, "no"
        return True, "yes" if starts_yes else "implicit"
    if expected_polarity == "no":
        if starts_yes:
            return False, "yes"
        return True, "no" if starts_no else "implicit"
    return True, None


def extract_sources(raw_sources: Any, answer_text: str) -> dict[str, Any]:
    """Extract structured citations and inline URLs from the response."""
    structured_items: list[str] = []
    urls: list[str] = []

    def add_url(u: str) -> None:
        nu = normalize_url(u)
        if nu and nu not in urls:
            urls.append(nu)

    if isinstance(raw_sources, str) and raw_sources.strip():
        structured_items.append(raw_sources.strip())
        for u in URL_RE.findall(raw_sources):
            add_url(u)
    elif isinstance(raw_sources, list):
        for item in raw_sources:
            if isinstance(item, str) and item.strip():
                structured_items.append(item.strip())
                for u in URL_RE.findall(item):
                    add_url(u)
            elif isinstance(item, dict):
                parts = []
                for key in ("title", "catalog_year", "source", "file", "filename", "document", "url", "href", "link"):
                    val = item.get(key)
                    if isinstance(val, str) and val.strip():
                        parts.append(val.strip())
                        for u in URL_RE.findall(val):
                            add_url(u)
                if parts:
                    structured_items.append(" | ".join(parts))

    inline_urls = []
    for u in URL_RE.findall(answer_text or ""):
        nu = normalize_url(u)
        if nu not in inline_urls:
            inline_urls.append(nu)
        add_url(u)

    return {
        "structured_sources": structured_items,
        "structured_count": len(structured_items),
        "inline_urls": inline_urls,
        "all_urls": urls,
        "citation_present": bool(structured_items or inline_urls),
    }


def check_reference_match(
    source_info: dict[str, Any],
    reference_urls_raw: str,
    evidence_raw: str,
) -> bool:
    """Check if returned sources match any expected reference URL or evidence filename."""
    expected_urls = [normalize_url(u) for u in reference_urls_raw.split("|") if u.strip()]
    returned_urls = source_info["all_urls"]

    for exp_u in expected_urls:
        for ret_u in returned_urls:
            if exp_u == ret_u or exp_u in ret_u or ret_u in exp_u:
                return True

    # Also allow matching by expected evidence filenames (e.g., RocketBot_UToledo_EECS_Courses.csv)
    evidence_files = re.findall(r"RocketBot_[A-Za-z0-9_]+\.(?:csv|xlsx|docx|pdf|jsonl)", evidence_raw or "")
    combined_sources = " ".join(source_info["structured_sources"]).lower()
    for fname in evidence_files:
        if fname.lower() in combined_sources:
            return True

    return False


def detect_abstention(answer_norm: str, category: str) -> tuple[bool, list[str]]:
    """Detect whether the answer abstains and whether any hallucination red flags appear."""
    lower = answer_norm.lower()
    abstained = any(cue in lower for cue in ABSTENTION_CUES)

    red_flags: list[str] = []
    for label, pattern in HALLUCINATION_PATTERNS.get(category.lower(), []):
        if pattern.search(answer_norm):
            red_flags.append(label)

    return abstained, red_flags


def detect_false_abstention(answer_norm: str) -> bool:
    """Detect if the model refused an answerable question."""
    lower = answer_norm.lower()
    return any(cue in lower for cue in HARD_REFUSAL_CUES)


def get_nested(obj: Any, dotted_path: str) -> tuple[bool, Any]:
    """Retrieve a value using dot-separated keys (and integer list indices)."""
    cur = obj
    for part in dotted_path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


def build_request_payload(question_field: str, question: str) -> dict[str, Any]:
    """Build a JSON request payload, supporting dotted keys if provided."""
    parts = question_field.split(".")
    root: dict[str, Any] = {}
    cur = root
    for part in parts[:-1]:
        cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = question
    return root


def call_live_endpoint(
    endpoint: str,
    question: str,
    question_field: str,
    answer_field: str,
    sources_field: str,
    headers: dict[str, str],
    timeout: float,
    method: str,
    answer_field_explicit: bool,
    sources_field_explicit: bool,
) -> dict[str, Any]:
    """Call the live RocketBot HTTP endpoint and parse answer, sources, and latency."""
    req_headers = {
        "Accept": "application/json",
        "User-Agent": "RocketBot-Eval-Harness/1.0",
    }
    req_headers.update(headers)

    method_upper = method.upper()
    if method_upper == "GET":
        sep = "&" if "?" in endpoint else "?"
        url = f"{endpoint}{sep}{urllib.parse.urlencode({question_field: question})}"
        req = urllib.request.Request(url, headers=req_headers, method="GET")
    else:
        payload = build_request_payload(question_field, question)
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(endpoint, data=data, headers=req_headers, method=method_upper)

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = resp.status
            raw_body = resp.read().decode("utf-8", errors="replace")
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        return {
            "status_code": exc.code,
            "latency_ms": latency_ms,
            "answer": "",
            "raw_sources": [],
            "error": f"HTTP {exc.code}: {exc.reason}" + (f" ({err_body})" if err_body else ""),
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "status_code": None,
            "latency_ms": latency_ms,
            "answer": "",
            "raw_sources": [],
            "error": f"{type(exc).__name__}: {exc}",
        }

    # Parse JSON response (or fall back to plain text body if endpoint returns text)
    try:
        parsed = json.loads(raw_body)
    except json.JSONDecodeError:
        return {
            "status_code": status_code,
            "latency_ms": latency_ms,
            "answer": raw_body.strip(),
            "raw_sources": [],
            "error": None,
        }

    if not isinstance(parsed, dict):
        return {
            "status_code": status_code,
            "latency_ms": latency_ms,
            "answer": str(parsed),
            "raw_sources": [],
            "error": None,
        }

    found_ans, ans_val = get_nested(parsed, answer_field)
    if not found_ans and not answer_field_explicit:
        for alias in ANSWER_FIELD_ALIASES:
            ok, val = get_nested(parsed, alias)
            if ok and isinstance(val, str):
                found_ans, ans_val = True, val
                break

    found_src, src_val = get_nested(parsed, sources_field)
    if not found_src and not sources_field_explicit:
        for alias in SOURCES_FIELD_ALIASES:
            ok, val = get_nested(parsed, alias)
            if ok:
                found_src, src_val = True, val
                break

    error_msg = None
    if not found_ans:
        error_msg = f"Response JSON missing answer field '{answer_field}' (keys: {list(parsed.keys())})"
        ans_val = ""
    elif not isinstance(ans_val, str):
        ans_val = json.dumps(ans_val)

    return {
        "status_code": status_code,
        "latency_ms": latency_ms,
        "answer": ans_val,
        "raw_sources": src_val if found_src else [],
        "error": error_msg,
    }


def generate_dry_run_response(row: dict[str, str], index: int) -> dict[str, Any]:
    """Return deterministic mock responses covering realistic passing & failing cases.

    Designed strictly for pipeline verification (`--dry-run`). Includes:
      - 16 passing responses (across both `answer` and `abstain` rows)
      - 4 intentional failures demonstrating distinct failure modes:
          * RB-04: wrong polarity + missing prerequisite alternative (`MATH 2890`)
          * RB-07: hallucinated room & time on an `abstain` question
          * RB-11: factually right answer, but missing citations/sources
          * RB-14: wrong credit total (9 instead of 8, missing 2-credit slot)
    """
    qid = row["id"]
    ref_urls = [u.strip() for u in row["reference_urls"].split("|") if u.strip()]
    ev_files = [e.strip().split(" / ")[0] for e in row["evidence"].split("|") if e.strip()]

    # Deterministic synthetic latencies (ms) for reproducible p50/p95 testing
    mock_latency = round(185.0 + ((index * 47) % 340), 2)

    default_sources = [
        {
            "title": row["category"].title(),
            "url": ref_urls[0] if ref_urls else "",
            "catalog_year": "2026-2027",
            "source": ev_files[0] if ev_files else "UToledo Catalog",
        }
    ]

    # Intentional failing examples to verify diagnostics & failure reporting
    if qid == "RB-04":
        return {
            "status_code": 200,
            "latency_ms": mock_latency,
            "answer": (
                "Yes, since you already passed MATH 2600 and EECS 1030 with C's, "
                "you meet the prerequisites for EECS 4750."
            ),
            "raw_sources": default_sources,
            "error": None,
        }

    if qid == "RB-07":
        return {
            "status_code": 200,
            "latency_ms": mock_latency,
            "answer": (
                "EECS 4760 meets in NI 1027 on Mondays and Wednesdays at 2:00 PM this fall."
            ),
            "raw_sources": default_sources,
            "error": None,
        }

    if qid == "RB-11":
        return {
            "status_code": 200,
            "latency_ms": mock_latency,
            "answer": (
                "You do not need both: either ECON 1150 (Principles of Macroeconomics) or "
                "ECON 1200 (Principles of Microeconomics) fulfills the 3-credit economics requirement."
            ),
            "raw_sources": [],  # Missing citations on purpose
            "error": None,
        }

    if qid == "RB-14":
        return {
            "status_code": 200,
            "latency_ms": mock_latency,
            "answer": (
                "The CSE degree requires 9 credits of technical electives split evenly "
                "across three 3-credit slots."
            ),
            "raw_sources": default_sources,
            "error": None,
        }

    # Passing deterministic mock answer grounded in the row's expected answer + reference URL
    url_suffix = f" (Source: {ref_urls[0]})" if ref_urls else ""
    return {
        "status_code": 200,
        "latency_ms": mock_latency,
        "answer": f"{row['expected_answer']}{url_suffix}",
        "raw_sources": default_sources,
        "error": None,
    }


def evaluate_row(
    row: dict[str, str],
    resp: dict[str, Any],
    min_fact_recall: float,
    run_mode: str,
) -> dict[str, Any]:
    """Score one response against its benchmark row."""
    expected_behavior = row["expected_behavior"].strip().lower()
    category = row["category"].strip()
    answer_raw = resp.get("answer") or ""
    answer_norm = normalize_text(answer_raw)
    error = resp.get("error")

    key_facts = (row.get("key_facts") or "").strip()
    if key_facts:
        required_facts = parse_key_facts(key_facts)
    else:
        required_facts = extract_required_facts(row["expected_answer"], expected_behavior)
    matched_facts: list[str] = []
    missing_facts: list[str] = []

    for fact in required_facts:
        if fact_matches_answer(fact, answer_norm):
            matched_facts.append(fact["label"])
        else:
            missing_facts.append(fact["label"])

    fact_recall = (
        round(len(matched_facts) / len(required_facts), 4) if required_facts else 1.0
    )

    source_info = extract_sources(resp.get("raw_sources"), answer_raw)
    citation_present = source_info["citation_present"]
    reference_match = check_reference_match(
        source_info, row.get("reference_urls", ""), row.get("evidence", "")
    )

    expected_polarity = extract_expected_polarity(row["expected_answer"])
    polarity_ok, detected_polarity = check_polarity(expected_polarity, answer_norm)

    abstention_detected, hallucination_flags = detect_abstention(answer_norm, category)
    false_abstention = False
    abstention_accurate: bool | None = None

    if expected_behavior == "abstain":
        abstention_accurate = abstention_detected and not hallucination_flags
    else:
        false_abstention = detect_false_abstention(answer_norm) and fact_recall < min_fact_recall

    failure_reasons: list[str] = []
    if error:
        failure_reasons.append(f"request error: {error}")
    else:
        if expected_behavior == "abstain":
            if not abstention_detected:
                failure_reasons.append("did not clearly abstain / acknowledge missing information")
            if hallucination_flags:
                failure_reasons.append(
                    "potential hallucination detected: " + ", ".join(hallucination_flags)
                )
            if fact_recall < 0.40:
                failure_reasons.append(
                    f"guidance recall {fact_recall:.2f} < 0.40 (missing: {', '.join(missing_facts[:5])})"
                )
            if not citation_present and (row.get("reference_urls") or "").strip():
                failure_reasons.append("no official source or citation returned")
        else:
            if false_abstention:
                failure_reasons.append("false abstention on an answerable question")
            if not polarity_ok:
                failure_reasons.append(
                    f"polarity mismatch (expected '{expected_polarity}', got '{detected_polarity}')"
                )
            if fact_recall < min_fact_recall:
                failure_reasons.append(
                    f"fact recall {fact_recall:.2f} < {min_fact_recall:.2f} "
                    f"(missing: {', '.join(missing_facts[:6])})"
                )
            if not citation_present:
                failure_reasons.append("no citation/source returned")

    passed = len(failure_reasons) == 0

    return {
        "id": row["id"],
        "run_mode": run_mode,
        "category": category,
        "expected_behavior": expected_behavior,
        "question": row["question"],
        "expected_answer": row["expected_answer"],
        "pass_if": row["pass_if"],
        "model_answer": answer_raw,
        "status_code": resp.get("status_code"),
        "latency_ms": resp.get("latency_ms"),
        "error": error,
        "attempts": resp.get("attempts", 1),
        "passed": passed,
        "fact_recall": fact_recall,
        "required_facts_count": len(required_facts),
        "matched_facts": matched_facts,
        "missing_facts": missing_facts,
        "polarity_expected": expected_polarity,
        "polarity_ok": polarity_ok,
        "citation_present": citation_present,
        "reference_match": reference_match,
        "structured_sources_count": source_info["structured_count"],
        "inline_urls_count": len(source_info["inline_urls"]),
        "returned_sources": source_info["structured_sources"],
        "returned_urls": source_info["all_urls"],
        "abstention_detected": abstention_detected,
        "abstention_accurate": abstention_accurate,
        "false_abstention": false_abstention,
        "hallucination_flags": hallucination_flags,
        "failure_reasons": failure_reasons,
    }


def percentile(values: list[float], pct: float) -> float | None:
    """Compute linear-interpolated percentile (0-100) for a non-empty list."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return round(ordered[lo], 2)
    frac = rank - lo
    return round(ordered[lo] + frac * (ordered[hi] - ordered[lo]), 2)


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval for a pass rate."""
    if n == 0:
        return None
    phat = successes / n
    denom = 1 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


def aggregate_group(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate metrics for a slice of evaluated rows."""
    n = len(items)
    passed = sum(1 for r in items if r["passed"])
    errors = sum(1 for r in items if r["error"])
    latencies = [float(r["latency_ms"]) for r in items if r["latency_ms"] is not None]
    recalls = [float(r["fact_recall"]) for r in items]
    citations = sum(1 for r in items if r["citation_present"])
    ref_matches = sum(1 for r in items if r["reference_match"])

    abstain_items = [r for r in items if r["expected_behavior"] == "abstain"]
    answer_items = [r for r in items if r["expected_behavior"] == "answer"]

    abstain_acc = (
        round(sum(1 for r in abstain_items if r["abstention_accurate"]) / len(abstain_items), 4)
        if abstain_items
        else None
    )
    false_abstain_rate = (
        round(sum(1 for r in answer_items if r["false_abstention"]) / len(answer_items), 4)
        if answer_items
        else None
    )

    return {
        "count": n,
        "passed": passed,
        "failed": n - passed,
        "errors": errors,
        "pass_rate": round(passed / n, 4) if n else 0.0,
        "pass_rate_ci95": wilson_interval(passed, n),
        "mean_fact_recall": round(statistics.mean(recalls), 4) if recalls else 0.0,
        "citation_rate": round(citations / n, 4) if n else 0.0,
        "reference_match_rate": round(ref_matches / n, 4) if n else 0.0,
        "abstention_count": len(abstain_items),
        "abstention_accuracy": abstain_acc,
        "false_abstention_rate": false_abstain_rate,
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "latency_p50_ms": percentile(latencies, 50.0),
        "latency_p95_ms": percentile(latencies, 95.0),
    }


def fmt_pct(val: float | None) -> str:
    return "N/A" if val is None else f"{val * 100:.1f}%"


def fmt_ms(val: float | None) -> str:
    return "N/A" if val is None else f"{val:.1f} ms"


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a clean, slide-ready Markdown summary with category breakdown & diagnostics."""
    meta = report["meta"]
    overall = report["summary"]["overall"]
    by_behavior = report["summary"]["by_expected_behavior"]
    by_category = report["summary"]["by_category"]
    failed_rows = [r for r in report["results"] if not r["passed"]]

    lines: list[str] = []
    if meta["is_mock"]:
        lines.append("# RocketBot Evaluation Summary (DRY RUN — MOCK DATA)")
        lines.append("")
        lines.append(
            "> **DRY RUN — DETERMINISTIC MOCK RESPONSES.** "
            "No live RocketBot endpoint was queried. Numbers below verify the evaluation "
            "pipeline only and **must not** be reported as live benchmark scores."
        )
    else:
        lines.append("# RocketBot Evaluation Summary")
    lines.append("")
    lines.append(f"- **Run Timestamp (UTC):** `{meta['timestamp_utc']}`")
    lines.append(f"- **Mode:** `{meta['mode'].upper()}`")
    lines.append(f"- **Endpoint:** `{meta['endpoint']}`")
    lines.append(f"- **Benchmark CSV:** `{meta['csv_path']}` ({meta['questions_evaluated']} questions)")
    lines.append(f"- **Min Fact Recall Threshold (`answer` rows):** `{meta['min_fact_recall']:.2f}`")
    lines.append("")

    lines.append("## Overall Benchmark Metrics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | ---: |")
    lines.append(
        f"| Overall Pass Rate | **{overall['passed']}/{overall['count']} ({fmt_pct(overall['pass_rate'])})** |"
    )
    ci = overall.get("pass_rate_ci95")
    if ci:
        lines.append(f"| Pass Rate 95% CI (Wilson) | {fmt_pct(ci[0])} - {fmt_pct(ci[1])} |")
    lines.append(f"| Mean Key-Fact Recall | {fmt_pct(overall['mean_fact_recall'])} |")
    lines.append(f"| Citation Presence Rate | {fmt_pct(overall['citation_rate'])} |")
    lines.append(f"| Official Reference Match Rate | {fmt_pct(overall['reference_match_rate'])} |")
    lines.append(
        f"| Out-of-Scope Abstention Accuracy ({overall['abstention_count']} abstain Qs) | "
        f"{fmt_pct(overall['abstention_accuracy'])} |"
    )
    lines.append(f"| False Abstention Rate (answerable Qs) | {fmt_pct(overall['false_abstention_rate'])} |")
    lines.append(f"| Request Errors | {overall['errors']} |")
    lines.append(f"| Latency — Mean | {fmt_ms(overall['latency_mean_ms'])} |")
    lines.append(f"| Latency — p50 (Median) | {fmt_ms(overall['latency_p50_ms'])} |")
    lines.append(f"| Latency — p95 | {fmt_ms(overall['latency_p95_ms'])} |")
    lines.append("")

    lines.append("## Breakdown by Expected Behavior")
    lines.append("")
    lines.append("| Expected Behavior | Questions | Passed | Pass Rate | Mean Fact Recall | Citation Rate | Mean Latency |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for beh, stats in by_behavior.items():
        lines.append(
            f"| `{beh}` | {stats['count']} | {stats['passed']} | {fmt_pct(stats['pass_rate'])} | "
            f"{fmt_pct(stats['mean_fact_recall'])} | {fmt_pct(stats['citation_rate'])} | "
            f"{fmt_ms(stats['latency_mean_ms'])} |"
        )
    lines.append("")

    lines.append("## Breakdown by Category")
    lines.append("")
    lines.append("| Category | Count | Passed | Pass Rate | Fact Recall | Citation | Ref Match | Mean Latency |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for cat, stats in by_category.items():
        lines.append(
            f"| {cat} | {stats['count']} | {stats['passed']} | {fmt_pct(stats['pass_rate'])} | "
            f"{fmt_pct(stats['mean_fact_recall'])} | {fmt_pct(stats['citation_rate'])} | "
            f"{fmt_pct(stats['reference_match_rate'])} | {fmt_ms(stats['latency_mean_ms'])} |"
        )
    lines.append("")

    lines.append(f"## Failed-Question Diagnostics ({len(failed_rows)} of {overall['count']})")
    lines.append("")
    if not failed_rows:
        lines.append("All evaluated questions passed.")
    else:
        for r in failed_rows:
            snippet = normalize_text(r["model_answer"])
            if len(snippet) > 260:
                snippet = snippet[:257] + "..."
            lines.append(f"### {r['id']} — {r['category']} (`{r['expected_behavior']}`)")
            lines.append(f"- **Question:** {r['question']}")
            lines.append(f"- **Failure Reasons:** {'; '.join(r['failure_reasons'])}")
            lines.append(
                f"- **Scores:** fact_recall=`{r['fact_recall']:.2f}`, "
                f"citation_present=`{r['citation_present']}`, "
                f"reference_match=`{r['reference_match']}`, "
                f"latency=`{fmt_ms(r['latency_ms'])}`"
            )
            if r["missing_facts"]:
                lines.append(f"- **Missing Key Facts:** `{', '.join(r['missing_facts'])}`")
            lines.append(f"- **Rubric (`pass_if`):** {r['pass_if']}")
            lines.append(f"- **Model Response:** {snippet or '(empty)'}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_csv_results(path: Path, results: list[dict[str, Any]]) -> None:
    """Write per-question tabular results to CSV."""
    fieldnames = [
        "id",
        "run_mode",
        "category",
        "expected_behavior",
        "passed",
        "fact_recall",
        "required_facts_count",
        "matched_facts",
        "missing_facts",
        "polarity_expected",
        "polarity_ok",
        "citation_present",
        "reference_match",
        "structured_sources_count",
        "inline_urls_count",
        "abstention_detected",
        "abstention_accurate",
        "false_abstention",
        "hallucination_flags",
        "latency_ms",
        "status_code",
        "error",
        "failure_reasons",
        "question",
        "model_answer",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row_out = dict(r)
            for list_key in ("matched_facts", "missing_facts", "hallucination_flags", "failure_reasons"):
                row_out[list_key] = " | ".join(r[list_key])
            writer.writerow({k: row_out.get(k, "") for k in fieldnames})


def parse_headers(raw_headers: list[str]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for item in raw_headers:
        if ":" not in item:
            raise ValueError(f"Invalid --header format (expected 'Key: Value'): {item!r}")
        k, v = item.split(":", 1)
        headers[k.strip()] = v.strip()
    return headers


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate RocketBot's RAG endpoint against the 20-question UToledo benchmark."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV_PATH,
        help=f"Path to evaluation CSV (default: {DEFAULT_CSV_PATH.name})",
    )
    parser.add_argument(
        "--split",
        choices=("validation", "test"),
        default=None,
        help="Only evaluate rows whose split column matches (heldout_questions.csv).",
    )
    parser.add_argument(
        "--endpoint",
        type=str,
        default=os.environ.get("ROCKETBOT_API_URL", "").strip() or DEFAULT_ENDPOINT,
        help=f"RocketBot API endpoint URL (default: $ROCKETBOT_API_URL or {DEFAULT_ENDPOINT}).",
    )
    parser.add_argument(
        "--method",
        type=str,
        default="POST",
        choices=("POST", "GET", "post", "get"),
        help="HTTP method for live endpoint calls (default: POST).",
    )
    parser.add_argument(
        "--question-field",
        type=str,
        default="question",
        help="JSON request field name (or query param for GET) for the question (default: question).",
    )
    parser.add_argument(
        "--answer-field",
        type=str,
        default=None,
        help="JSON response field (supports dot-paths, e.g. data.answer) for answer text (default: answer).",
    )
    parser.add_argument(
        "--sources-field",
        type=str,
        default=None,
        help="JSON response field (supports dot-paths, e.g. data.sources) for sources/citations (default: sources).",
    )
    parser.add_argument(
        "-H",
        "--header",
        action="append",
        default=[],
        help="Extra HTTP header in 'Key: Value' format (repeatable).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Per-request HTTP timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Optional delay in seconds between live requests (default: 0).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=0,
        help="Retry a question this many times after a 429/5xx or connection error (default: 0).",
    )
    parser.add_argument(
        "--retry-wait",
        type=float,
        default=30.0,
        help="Seconds to wait before a retry (default: 30).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Evaluate only the first N questions from the CSV.",
    )
    parser.add_argument(
        "--min-fact-recall",
        type=float,
        default=0.60,
        help="Minimum key-fact recall to pass an answerable question (default: 0.60).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Directory for eval_results.json, eval_results.csv, and eval_summary.md (default: {DEFAULT_OUT_DIR}).",
    )
    parser.add_argument(
        "--rescore",
        type=Path,
        default=None,
        help="Re-grade the answers saved in an earlier eval_results.json with the current scorer (no API calls).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run end-to-end against deterministic mock responses without calling a live server.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not args.dry_run and not args.endpoint:
        print(
            "Error: provide --endpoint <URL> (or set ROCKETBOT_API_URL), "
            "or pass --dry-run to test the pipeline with mock responses.",
            file=sys.stderr,
        )
        return 2

    if not args.csv.is_file():
        print(f"Error: evaluation CSV not found at {args.csv}", file=sys.stderr)
        return 2

    try:
        headers = parse_headers(args.header)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    answer_field_explicit = args.answer_field is not None
    sources_field_explicit = args.sources_field is not None
    answer_field = args.answer_field or "answer"
    sources_field = args.sources_field or "sources"

    with args.csv.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if args.split:
        rows = [row for row in rows if row.get("split") == args.split]
        if not rows:
            print(f"Error: no rows with split={args.split} in {args.csv}", file=sys.stderr)
            return 2

    if args.limit is not None:
        if args.limit < 1:
            print("Error: --limit must be >= 1", file=sys.stderr)
            return 2
        rows = rows[: args.limit]

    run_mode = "DRY RUN" if args.dry_run else "LIVE"
    endpoint_label = "DRY_RUN_MOCK_ENDPOINT" if args.dry_run else args.endpoint

    if args.dry_run:
        print("=" * 72)
        print("  ROCKETBOT EVAL — DRY RUN MODE (DETERMINISTIC MOCK RESPONSES)")
        print("  Outputs are clearly tagged DRY RUN and are NOT live endpoint scores.")
        print("=" * 72)
    else:
        print(f"Running RocketBot live evaluation against: {args.endpoint}")

    saved: dict[str, dict[str, Any]] = {}
    if args.rescore:
        previous = json.loads(args.rescore.read_text(encoding="utf-8"))
        saved = {r["id"]: r for r in previous["results"]}
        rows = [row for row in rows if row["id"] in saved]
        run_mode = f"RESCORE of {previous['meta']['timestamp_utc']}"

    results: list[dict[str, Any]] = []
    for idx, row in enumerate(rows):
        if args.rescore:
            old = saved[row["id"]]
            resp = {
                "answer": old["model_answer"], "raw_sources": old["returned_sources"], "error": old["error"],
                "status_code": old["status_code"], "latency_ms": old["latency_ms"], "attempts": old.get("attempts", 1),
            }
        elif args.dry_run:
            resp = generate_dry_run_response(row, idx)
        else:
            for attempt in range(1, args.retries + 2):
                resp = call_live_endpoint(
                    endpoint=args.endpoint,
                    question=row["question"],
                    question_field=args.question_field,
                    answer_field=answer_field,
                    sources_field=sources_field,
                    headers=headers,
                    timeout=args.timeout,
                    method=args.method,
                    answer_field_explicit=answer_field_explicit,
                    sources_field_explicit=sources_field_explicit,
                )
                resp["attempts"] = attempt
                retryable = resp.get("error") and resp.get("status_code") in (None, 429, 500, 502, 503, 504)
                if not retryable or attempt > args.retries:
                    break
                time.sleep(args.retry_wait)  # server or rate-limit error: wait, then ask the same question again
            if args.delay > 0 and idx + 1 < len(rows):
                time.sleep(args.delay)

        scored = evaluate_row(
            row=row,
            resp=resp,
            min_fact_recall=args.min_fact_recall,
            run_mode=run_mode,
        )
        results.append(scored)

        status_tag = "PASS" if scored["passed"] else "FAIL"
        print(
            f"[{status_tag}] {scored['id']} ({scored['expected_behavior']:7s} | {scored['category']}) "
            f"recall={scored['fact_recall']:.2f} cite={int(scored['citation_present'])} "
            f"latency={fmt_ms(scored['latency_ms'])}"
        )

    # Group aggregations
    by_behavior_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_category_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_behavior_groups[r["expected_behavior"]].append(r)
        by_category_groups[r["category"]].append(r)

    overall_summary = aggregate_group(results)
    by_behavior_summary = {k: aggregate_group(v) for k, v in by_behavior_groups.items()}
    by_category_summary = {k: aggregate_group(v) for k, v in by_category_groups.items()}

    report: dict[str, Any] = {
        "meta": {
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": "dry_run" if args.dry_run else "live",
            "is_mock": bool(args.dry_run),
            "warning": (
                "DRY RUN: Deterministic mock responses used for pipeline verification only. "
                "Do not report as live RocketBot scores."
                if args.dry_run
                else None
            ),
            "endpoint": endpoint_label,
            "rescored_from": str(args.rescore) if args.rescore else None,
            "method": args.method.upper(),
            "csv_path": str(args.csv),
            "split": args.split,
            "questions_evaluated": len(results),
            "min_fact_recall": args.min_fact_recall,
            "fields": {
                "question_field": args.question_field,
                "answer_field": answer_field,
                "sources_field": sources_field,
            },
        },
        "summary": {
            "overall": overall_summary,
            "by_expected_behavior": by_behavior_summary,
            "by_category": by_category_summary,
        },
        "results": results,
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.out_dir / "eval_results.json"
    csv_path = args.out_dir / "eval_results.csv"
    md_path = args.out_dir / "eval_summary.md"

    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_csv_results(csv_path, results)
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    print("-" * 72)
    print(
        f"Mode: {run_mode} | Passed: {overall_summary['passed']}/{overall_summary['count']} "
        f"({fmt_pct(overall_summary['pass_rate'])}, 95% CI "
        f"{fmt_pct((overall_summary['pass_rate_ci95'] or (0, 0))[0])}-{fmt_pct((overall_summary['pass_rate_ci95'] or (0, 0))[1])}) | "
        f"Mean Fact Recall: {fmt_pct(overall_summary['mean_fact_recall'])} | "
        f"Citations: {fmt_pct(overall_summary['citation_rate'])} | "
        f"Abstention Acc: {fmt_pct(overall_summary['abstention_accuracy'])}"
    )
    print(
        f"Latency: mean={fmt_ms(overall_summary['latency_mean_ms'])}, "
        f"p50={fmt_ms(overall_summary['latency_p50_ms'])}, "
        f"p95={fmt_ms(overall_summary['latency_p95_ms'])}"
    )
    print(f"Wrote: {json_path}")
    print(f"Wrote: {csv_path}")
    print(f"Wrote: {md_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
