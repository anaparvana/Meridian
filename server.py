"""Backend for Meridian Markets. Run: uvicorn server:app --reload"""
import json
import os
import re
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

load_dotenv()
FINNHUB_KEY = os.getenv("FINNHUB_API_KEY", "").strip()
TWELVE_KEY = os.getenv("TWELVE_DATA_API_KEY", "").strip()
PAGE = Path(__file__).with_name("index.html")

app = FastAPI(title="Meridian Markets")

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


# ---------- the website ----------

def swap(html, pattern, new):
    """Replace one piece of the page, and fail loudly if it isn't there."""
    html, count = re.subn(pattern, lambda m: new, html, count=1, flags=re.S)
    if count != 1:
        raise HTTPException(500, f"index.html has changed; can't find: {pattern}")
    return html


@app.get("/", response_class=HTMLResponse)
def home():
    html = PAGE.read_text(encoding="utf-8")
    keys = {"fh": "server" if FINNHUB_KEY else "",
            "td": "server" if TWELVE_KEY else ""}
    # The page only learns whether keys exist, never the keys themselves.
    html = swap(html, re.escape("const [keys,setKeys]=useStore('keys',{fh:'',td:''});"),
                f"const keys={json.dumps(keys)};")
    html = swap(html, re.escape("getJSON('https://finnhub.io/api/v1/'+path+'&token='+encodeURIComponent(key))"),
                "getJSON('/api/fh/'+path)")
    html = swap(html, r"https://api\.twelvedata\.com/time_series\?.*?encodeURIComponent\(tdKey\)\}",
                "/api/history?symbol=${s}&interval=${iv}&outputsize=${n}")
    html = swap(html, r'<form className="grid gap-2" onSubmit.*?</form>', "")
    html = swap(html, r"Keys stay in this browser\. Save empty fields to return to demo mode\.",
                "API keys are set on the server.")
    html = swap(html, r"Add API keys in Settings\.", "Add API keys to the server .env file.")
    return html
