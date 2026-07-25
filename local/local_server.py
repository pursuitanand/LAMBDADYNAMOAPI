"""Run the exact same Lambda handler locally over plain HTTP.

This does NOT reimplement any logic -- it just wraps each Flask request
into the same event shape API Gateway would send, calls src.app.lambda_handler,
and returns whatever it returns. That keeps local and Lambda behavior identical.

Usage:
    pip install -r requirements-dev.txt
    python local/local_server.py

Then:
    curl -X POST http://localhost:8000/create -d "{\"employee_id\": \"1\", \"name\": \"Ada\"}"
    curl "http://localhost:8000/read?employee_id=1"
    curl -X PUT "http://localhost:8000/update?employee_id=1" -d "{\"name\": \"Ada Lovelace\"}"
    curl -X DELETE "http://localhost:8000/delete?employee_id=1"
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv

load_dotenv()

from flask import Flask, Response, request  # noqa: E402

from src.app import lambda_handler  # noqa: E402

app = Flask(__name__)


class LocalContext:
    aws_request_id = "local-debug"


def _build_event(path):
    return {
        "path": f"/{path}",
        "httpMethod": request.method,
        "queryStringParameters": request.args.to_dict() or None,
        "body": request.get_data(as_text=True) or None,
        "isBase64Encoded": False,
    }


@app.route("/<path:path>", methods=["GET", "POST", "PUT", "DELETE"])
def proxy(path):
    event = _build_event(path)
    result = lambda_handler(event, LocalContext())
    return Response(
        result["body"],
        status=result["statusCode"],
        content_type="application/json",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    # use_reloader=False: the auto-reloader forks a child process to serve
    # requests, and on Windows that child's stdout doesn't reliably inherit
    # back to a redirected/piped parent, which silently swallows our logs.
    app.run(host="0.0.0.0", port=port, debug=True, use_reloader=False)
