"""Run the RocketBot backend locally for evaluation, without editing backend code.

The per-IP limit on /ask is switched off so a full question set can run quickly.
Choose the configuration with environment variables:
    ROCKETBOT_RETRIEVAL=semantic|hybrid
    GROQ_MODEL=openai/gpt-oss-20b|openai/gpt-oss-120b
    ROCKETBOT_NO_SHORTCUTS=1   answer every question with the model, skipping the
                               catalog-field answers for course offerings and concurrent enrollment

    uv run --with-requirements backend/requirements.txt python -m evaluation.serve_variant --port 8001
"""

import argparse
import os

import uvicorn

from backend import main as app_module
from backend.services import groq_client


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    app_module.ask_rate_limiter.retry_after = lambda client_ip: None
    if os.getenv("ROCKETBOT_NO_SHORTCUTS") == "1":
        groq_client.answer_course_offerings = lambda question, records: None
        groq_client.answer_concurrent_enrollment = lambda question, records: None

    print(f"retrieval={os.getenv('ROCKETBOT_RETRIEVAL', 'semantic')} model={os.getenv('GROQ_MODEL')} "
          f"shortcuts={'off' if os.getenv('ROCKETBOT_NO_SHORTCUTS') == '1' else 'on'} rate limit=off")
    uvicorn.run(app_module.app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
