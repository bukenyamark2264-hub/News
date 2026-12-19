from flask import Flask, jsonify, request
import requests
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

GUARDIAN_API_KEY = os.getenv("GUARDIAN_API_KEY")
GUARDIAN_URL = "https://content.guardianapis.com/search"

THINGSPEAK_URL = "https://api.thingspeak.com/update"
TS_WRITE_KEY = os.getenv("TS_NEWS_WRITE_KEY")
PUSH_SECRET = os.getenv("PUSH_SECRET")


def fetch_articles(page_size):
    """Returns a list of article dicts. Raises requests exceptions on failure."""
    params = {
        "api-key": GUARDIAN_API_KEY,
        "page-size": page_size,
        "order-by": "newest",
        "show-fields": "byline"
    }
    response = requests.get(GUARDIAN_URL, params=params, timeout=15)
    response.raise_for_status()
    results = response.json().get("response", {}).get("results", [])

    return [
        {
            "title": a.get("webTitle"),
            "section": a.get("sectionName"),
            "date": a.get("webPublicationDate"),
            "byline": a.get("fields", {}).get("byline"),
        }
        for a in results
    ]


@app.route("/")
def home():
    return jsonify({
        "device": "SIPI Deck",
        "service": "Guardian News Service",
        "status": "Online"
    })


@app.route("/news")
def get_news():
    if not GUARDIAN_API_KEY:
        return jsonify({
            "error": "API key not configured. Set GUARDIAN_API_KEY in .env or environment variables."
        }), 500

    try:
        articles = fetch_articles(3)
        return jsonify({
            "device": "SIPI Deck",
            "source": "The Guardian",
            "total": len(articles),
            "articles": articles
        })

    except requests.HTTPError as error:
        status_code = error.response.status_code if error.response is not None else 502
        return jsonify({
            "error": "Guardian API returned an HTTP error",
            "status_code": status_code,
            "details": str(error)
        }), 502
    except requests.RequestException as error:
        return jsonify({
            "error": "Guardian API request failed",
            "details": str(error)
        }), 502


@app.route("/push")
def push_to_thingspeak():
    # Only your scheduler should be able to call this
    if not PUSH_SECRET or request.args.get("secret") != PUSH_SECRET:
        return jsonify({"error": "forbidden"}), 403
    if not GUARDIAN_API_KEY or not TS_WRITE_KEY:
        return jsonify({"error": "GUARDIAN_API_KEY or TS_NEWS_WRITE_KEY not set"}), 500

    try:
        articles = fetch_articles(5)

        data = {"api_key": TS_WRITE_KEY}
        for i, a in enumerate(articles, 1):
            section = a["section"] or "News"
            title = a["title"] or ""
            data[f"field{i}"] = f"{section}|{title}"[:250]

        r = requests.post(THINGSPEAK_URL, data=data, timeout=15)
        entry_id = r.text.strip()

        # ThingSpeak answers "0" when the update was rejected
        return jsonify({
            "pushed": len(articles),
            "entry_id": entry_id,
            "ok": entry_id != "0"
        }), (200 if entry_id != "0" else 502)

    except requests.RequestException as error:
        return jsonify({"error": "push failed", "details": str(error)}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
