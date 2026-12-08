
import os
import time
import threading

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError


load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

FALLBACK_MODELS = [
    "gemini-3.1-flash-lite"
    "gemini-3.8-flash",
]

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")


http_options = types.HttpOptions(
    timeout=45000,
    retry_options=types.HttpRetryOptions(
        attempts=1
    )
)

client = genai.Client(
    api_key=API_KEY,
    http_options=http_options
)


# Remember the last model that successfully responded.
preferred_model = MODEL

# Temporarily avoid models that recently failed.
model_cooldowns = {}

state_lock = threading.Lock()


def ask_gemini(prompt: str) -> str:
    global preferred_model

    with state_lock:
        model_order = [
            preferred_model,
            MODEL,
            *FALLBACK_MODELS
        ]

        # Remove duplicates while preserving order.
        model_order = list(dict.fromkeys(model_order))

        now = time.monotonic()

        available_models = [
            model for model in model_order
            if model_cooldowns.get(model, 0) <= now
        ]

        # If every model is cooling down, try the preferred one.
        if not available_models:
            available_models = [preferred_model]

    last_error = None

    for model_name in available_models:
        print(f"\n[GEMINI] Trying model: {model_name}")

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=700
                )
            )

            if not response.text:
                raise ValueError(
                    f"{model_name} returned an empty response."
                )

            # Keep this model for the next Gemini call too.
            with state_lock:
                preferred_model = model_name
                model_cooldowns.pop(model_name, None)

            print(
                f"[GEMINI] Success. Preferred model: "
                f"{preferred_model}"
            )

            return response.text

        except APIError as error:
            last_error = error
            code = error.code

            print(
                f"[GEMINI] {model_name} failed: "
                f"{code} - {error}"
            )

            if code not in (429, 503, 504):
                raise

            # Cooldown: avoid immediately retrying this model.
            cooldown_seconds = {
                429: 60,
                503: 45,
                504: 20
            }.get(code, 30)

            with state_lock:
                model_cooldowns[model_name] = (
                    time.monotonic() + cooldown_seconds
                )

            print(
                f"[GEMINI] Cooling down {model_name} "
                f"for {cooldown_seconds}s. Switching model..."
            )

    raise RuntimeError(
        "All available Gemini models failed. "
        f"Last error: {last_error}"
    )



# # Fallback models (in priority order)
# FALLBACK_MODELS = [
#     "gemini-3.8-flash",
#     "gemini-3.1-flash-lite",
#     "gemini-3.5-flash-lite",
#     "gemini-3.8-flash",
#     "gemini-4-hydrogen",
#     "gemma-4-31b-it"
# ]

