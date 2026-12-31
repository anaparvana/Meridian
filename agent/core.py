import os

import httpx


class MeridianAgent:

    def __init__(self):
        self.model = "gpt-6-luna"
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
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
            json={"model": self.model, "instructions": self.instructions,
                  "input": messages, "reasoning": {"effort": "none"},
                  "max_output_tokens": 800, "store": False},
            timeout=60)
        response.raise_for_status()
        data = response.json()

        answer = "".join(part.get("text", "")
                         for item in data["output"] if item["type"] == "message"
                         for part in item["content"])

        if not answer or not answer.strip():
            answer = "I couldn't generate a response. Please try again."

        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})

        # Keep the latest 10 conversation exchanges.
        self.history = self.history[-20:]

        if data.get("status") == "incomplete":
            answer += "\n\n(Reply hit the length limit. Type 'continue' for more.)"

        return answer

    def clear_history(self):
        self.history = []
        return "Conversation cleared. Let's start fresh."
