import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from groq import APIError
from pydantic import BaseModel, Field

from backend.rag.retrieval import retrieve_catalog_records
from backend.rate_limit import AskRateLimiter, get_client_ip
from backend.services.cloudflare_client import CloudflareConfigurationError, CloudflareError
from backend.services.groq_client import answer_question

app = FastAPI() # create the backend application
ask_rate_limiter = AskRateLimiter()

app.add_middleware(
    CORSMiddleware, # let the frontend send requests to the backend from another origin
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"), # allow the hosted frontend too
    ],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


class AskRequest(BaseModel): # fastapi checks that the browser sends a question
    question: str = Field(min_length=1, max_length=2000)


class Source(BaseModel): # each source gives the browser a catalog link and year
    title: str
    url: str
    catalog_year: str


class AskResponse(BaseModel): # this is the response shape the frontend expects
    answer: str
    sources: list[Source]


@app.post("/ask", response_model=AskResponse)
def ask(data: AskRequest, request: Request): # answer one question from the chat form
    question = data.question.strip() # remove whitespace around the question
    if not question: # reject questions made up of just spaces
        raise HTTPException(status_code=422, detail="Enter a question for RocketBot.")

    retry_after = ask_rate_limiter.retry_after(get_client_ip(request)) # limit requests before using paid services
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Too many questions. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        records = retrieve_catalog_records(question) # find catalog evidence before calling groq
    except CloudflareConfigurationError as error:
        raise HTTPException(status_code=503, detail="Catalog search is not configured yet.") from error
    except CloudflareError as error:
        raise HTTPException(status_code=502, detail="RocketBot couldn't reach catalog search. Try again shortly.") from error

    if not records: # skip the model call when search finds nothing
        return AskResponse(
            answer="I couldn't find enough information in the indexed UToledo catalog to answer that.",
            sources=[],
        )

    try:
        answer = answer_question(question, records) # send the question and the matching records to groq
    except (APIError, RuntimeError) as error:
        raise HTTPException(status_code=502, detail="RocketBot couldn't get an answer right now.") from error

    if answer is None: # the groq client returns none when its key is missing
        raise HTTPException(status_code=503, detail="Set GROQ_API_KEY in backend/.env to enable answers.")

    sources = []
    for record in records: # build links from the catalog records we actually retrieved
        source = Source(
            title=record.title,
            url=record.url,
            catalog_year=record.catalog_year,
        )
        sources.append(source)
    return AskResponse(answer=answer, sources=sources)
