
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError



# Load environment variables
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")




MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemma-4-31b-it"
)


# Validate API key
if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")


# Fallback models (in priority order)
FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemma-4-31b-it"
]


# Request configuration
http_options = types.HttpOptions(
    timeout=180000,  # 45 seconds
    retry_options=types.HttpRetryOptions(
        attempts=1
    )
)


# Initialize Gemini client
client = genai.Client(
    api_key=API_KEY,
    http_options=http_options
)

def ask_gemini(prompt: str) -> str:
    """
    Generate content using Gemini.

    Primary model is attempted first.
    If it encounters a temporary capacity or quota error,
    the next fallback model is attempted.
    """

    models = [MODEL] + [
        model for model in FALLBACK_MODELS
        if model != MODEL
    ]

    last_error = None

    for model_name in models:

        print(f"\n[GEMINI] Trying model: {model_name}")

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )

            if not response.text:
                raise ValueError(
                    f"Model {model_name} returned an empty response."
                )

            print(
                f"[GEMINI] Response received from {model_name}."
            )

            return response.text

        except APIError as error:

            print(
                f"[GEMINI] API error from {model_name}: "
                f"{error.code} - {error}"
            )

            last_error = error

            # Fallback only for temporary availability/quota errors.
            if error.code in (429, 503, 504):
                print("[GEMINI] Switching to fallback model...")
                continue

            raise

        except Exception as error:
            print(
                f"[GEMINI] Request failed for {model_name}: {error}"
            )
            raise

    raise RuntimeError(
        "All Gemini models failed. Last error: "
        f"{last_error}"
    )
