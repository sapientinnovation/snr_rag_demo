
from google import genai

from app.core.config import settings


class GeminiService:

    def __init__(self):
        if not settings.GOOGLE_API_KEY:
            raise ValueError("GOOGLE_API_KEY is not configured")

        self.client = genai.Client(
            api_key=settings.GOOGLE_API_KEY
        )

        self.model = settings.GEMINI_MODEL

    def generate_response(self, prompt: str) -> str:
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )

            if not response.text:
                return "Gemini returned an empty response."

            return response.text

        except Exception as e:
            raise RuntimeError(
                f"Gemini API request failed: {str(e)}"
            ) from e


gemini_service = GeminiService()
