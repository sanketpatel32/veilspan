"""Flask app for local testing."""

from flask import Flask, request

from .common import HEADERS, LIMIT, check_headers, mask

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = LIMIT


@app.post("/v1/redactions")
def redactions():
    status = check_headers(
        request.headers.get("content-type", ""),
        request.headers.get("content-length", ""),
    )
    if status:
        return {"error": "invalid_request"}, status, HEADERS
    data, status = mask(request.get_data(cache=False))
    return data, status, HEADERS
