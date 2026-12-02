import os
from google import genai
from google.genai import types
from pydantic import BaseModel, Field


class ComplexityFeedback(BaseModel):
    time_complexity: str = Field(description="Big-O time complexity, e.g. O(n) or O(n log n)")
    space_complexity: str = Field(description="Big-O auxiliary space complexity, e.g. O(1) or O(n)")
    is_optimal: bool = Field(description="True if this achieves the optimal asymptotic complexity")
    summary: str = Field(description="1-2 sentence explanation of why the code has this complexity")
    optimization_tip: str = Field(description="Concrete hint to improve time/space or code quality without giving away full code")


def analyze_submission_complexity(problem_title: str, problem_statement: str, language: str, user_code: str) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "error": "AI Complexity Coach is not configured (missing GEMINI_API_KEY)."
        }

    try:
        client = genai.Client(api_key=api_key)

        prompt = (
            f"You are a senior competitive programming coach reviewing a player's solution after a 1v1 coding match.\n"
            f"Analyze the submitted {language} code for the problem below and determine its exact Big-O time and auxiliary space complexity.\n\n"
            f"Problem: {problem_title}\n"
            f"Statement: {problem_statement[:1500]}\n\n"
            f"Submitted Code ({language}):\n"
            f"{user_code[:6000]}"
        )

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ComplexityFeedback,
                temperature=0.2,
            ),
        )
        parsed = ComplexityFeedback.model_validate_json(response.text)
        return parsed.model_dump()
    except Exception as exc:
        return {
            "error": f"AI Complexity Coach temporarily unavailable: {exc}"
        }