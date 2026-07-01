# api/app/core/llm.py

import os
import instructor

llm_client = instructor.from_provider(
    "google/gemini-2.5-flash",
    api_key=os.getenv("GEMINI_API_KEY"),
    async_client=True,
)