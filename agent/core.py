import os

import httpx


class MeridianAgent:

    def __init__(self):
        self.model = "gemini-3.5-flash-lite"
        self.history = []

        self.instructions = """
        You are Meridian, an intelligent AI assistant for
        financial markets, economics, business and technology.

        PERSONALITY:
        - Professional, intelligent and approachable.
        - Clear and concise.
        - Explain complicated concepts simply.

        RESPONSE RULES:
        - Answer the user's actual question.
        - Use bullet points when helpful.
        - Write plain text without Markdown symbols like ** or #.
        - Understand follow-up questions using conversation history.
        - Never intentionally return an empty response.
        - Be transparent when information is uncertain.

        FINANCIAL RULES:
        - Never invent live market data.
        - Clearly distinguish facts from assumptions.
        - Provide educational financial information.
        - Do not promise investment returns.
        - Do not present personalized investment recommendations.
        """

    def ask(self, question):

        messages = self.history + [{"role": "user", "content": question}]

        response = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()},
            json={
                "system_instruction": {"parts": [{"text": self.instructions}]},
                "contents": [
                    {"role": "model" if m["role"] == "assistant" else "user",
                     "parts": [{"text": m["content"]}]}
                    for m in messages
                ],
                "generationConfig": {"maxOutputTokens": 2000},
            },
            timeout=60)
        response.raise_for_status()
        result = response.json()["candidates"][0]

        answer = "".join(part.get("text", "")
                         for part in result.get("content", {}).get("parts", [])
                         if not part.get("thought"))

        if not answer or not answer.strip():
            answer = "I couldn't generate a response. Please try again."

        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})

        # Keep the latest 10 conversation exchanges.
        self.history = self.history[-20:]

        if result.get("finishReason") == "MAX_TOKENS":
            answer += "\n\n(Reply hit the length limit. Type 'continue' for more.)"

        return answer

    def clear_history(self):
        self.history = []
        return "Conversation cleared. Let's start fresh."
