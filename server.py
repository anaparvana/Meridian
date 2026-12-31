"""Backend for Meridian Markets. Run: uvicorn server:app --reload"""
import os
import time
from typing import Literal
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agent.core import MeridianAgent

load_dotenv()
FINNHUB_KEY = os.getenv("FINNHUB_API_KEY", "").strip()
TWELVE_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
PAGE = Path(__file__).with_name("index.html")

app = FastAPI(title="Meridian Markets")
# Lets your GitHub page ask this server for data.
app.add_middleware(CORSMiddleware, allow_origins=["https://anaparvana.github.io"],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

# ---------- market data, with a small cache to respect rate limits ----------

cache = {}
# Finnhub path -> seconds to reuse an answer
FINNHUB_PATHS = {"quote": 55, "search": 3600, "stock/profile2": 86400,
                 "stock/metric": 3600, "company-news": 900}


def fetch(url, params, seconds, headers=None):
    key = (url, tuple(sorted(params.items())))
    hit = cache.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        response = httpx.get(url, params=params, headers=headers, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(502, "Market data service is unreachable.")
    if response.status_code != 200:
        raise HTTPException(response.status_code, "Market data request failed.")
    data = response.json()
    if not (isinstance(data, dict) and data.get("status") == "error"):
        if len(cache) > 1000:
            cache.clear()
        cache[key] = (time.time() + seconds, data)
    return data


@app.get("/api/fh/{path:path}")
def finnhub(path: str, request: Request):
    if path not in FINNHUB_PATHS or not FINNHUB_KEY:
        raise HTTPException(404, "Not available.")
    params = {k: v for k, v in request.query_params.items() if k != "token"}
    return fetch(f"https://finnhub.io/api/v1/{path}", params,
                 FINNHUB_PATHS[path], {"X-Finnhub-Token": FINNHUB_KEY})


@app.get("/api/history")
def history(symbol: str, interval: str, outputsize: int):
    if not TWELVE_KEY:
        raise HTTPException(404, "Not available.")
    params = {"symbol": symbol, "interval": interval,
              "outputsize": min(outputsize, 500), "apikey": TWELVE_KEY}
    seconds = 3600 if interval in ("1day", "1week") else 120
    return fetch("https://api.twelvedata.com/time_series", params, seconds)


# ---------- Meridian AI ----------

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()
PER_VISITOR_PER_DAY = 20
EVERYONE_PER_DAY = 200
usage = {"day": None, "total": 0, "visitors": {}}


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class Chat(BaseModel):
    messages: list[Turn] = Field(min_length=1, max_length=11)


def check_limits(visitor):
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if usage["day"] != today:
        usage.update(day=today, total=0, visitors={})
    used = usage["visitors"].get(visitor, 0)
    if used >= PER_VISITOR_PER_DAY or usage["total"] >= EVERYONE_PER_DAY:
        raise HTTPException(429, "Meridian has reached today's limit. Try again tomorrow.")
    usage["visitors"][visitor] = used + 1
    usage["total"] += 1


@app.post("/api/chat")
def chat(body: Chat, request: Request):
    if not GEMINI_KEY:
        raise HTTPException(503, "The AI isn't set up yet.")
    forwarded = request.headers.get("x-forwarded-for", "")
    check_limits(forwarded.split(",")[0].strip() or request.client.host)
    try:
        agent = MeridianAgent()  # your agent, from the agent folder
        agent.history = [turn.model_dump() for turn in body.messages[:-1]]
        return {"answer": agent.ask(body.messages[-1].content)}
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
        print("Gemini error:", getattr(getattr(error, "response", None), "text", error))
        raise HTTPException(502, "Meridian couldn't answer. Please try again.")


# ---------- the website ----------

@app.get("/")
def home():
    return FileResponse(PAGE)
