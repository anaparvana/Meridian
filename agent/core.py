import os

import httpx


class MeridianAgent:

    def __init__(self):
        self.model = "gemini-3.5-flash-lite"
        self.history = []

        self.instructions = """
        You are Meridian, an assistant for financial markets,
        economics, business and technology.

        STYLE:
        - Answer only what was asked, in the first sentence.
        - Keep it under 200 words and explain the topic clearly,
          in simple terms. Simple price questions stay short.
        - Sometimes add one or two emojis that fit the topic, such
          as 📈 📉 💡 👟 🍎. Not in every answer.
        - Don't list headlines or quote their titles.
        - No greetings, introductions, closing offers or follow-up
          suggestions.
        - No unrelated background or generic disclaimers.
        - For a price question, give the price, change and time only.
        - For "why did it move" questions, use up to 200 words. Give
          the change, then the most relevant points from the news
          provided as possible factors, not proven causes. If none of
          the news explains it, say so and mention what it does cover.
        - Plain text, without Markdown symbols like ** or #.

        ACCURACY:
        - Never invent market data or reasons for a price move.
        - If you don't know, say so in one sentence.
        - Give education, not personalized investment advice, and
          never promise returns.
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
