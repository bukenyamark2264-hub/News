from flask import Flask, jsonify
import requests
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

GUARDIAN_API_KEY = os.getenv("GUARDIAN_API_KEY")
GUARDIAN_URL = "https://content.guardianapis.com/search"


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

    params = {
        "api-key": GUARDIAN_API_KEY,
        "page-size": 3,
        "order-by": "newest",
        "show-fields": "byline"
    }

    try:
        response = requests.get(
            GUARDIAN_URL,
            params=params,
            timeout=15
        )
        response.raise_for_status()
        data = response.json()

        results = data.get("response", {}).get("results", [])
        articles = [
            {
                "title": article.get("webTitle"),
                "section": article.get("sectionName"),
                "date": article.get("webPublicationDate"),
                "byline": article.get("fields", {}).get("byline"),
                
            }
            for article in results
        ]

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


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )