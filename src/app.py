"""Lambda entry point.

API Gateway (proxy integration) invokes `lambda_handler` for every request.
The request path tells us which operation to run against DynamoDB:

    POST   /create  -> put_item      (JSON body = the item)
    GET    /read     -> get_item / scan (query string params)
    PUT    /update  -> update_item   (query string = key, JSON body = fields to change)
    DELETE /delete  -> delete_item   (query string = key)
"""

import base64
import json
from decimal import Decimal

from . import crud
from .logger import get_logger

logger = get_logger(__name__)


class ApiError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _decimal_default(obj):
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=_decimal_default),
    }


def _parse_body(event):
    raw_body = event.get("body")
    if not raw_body:
        return {}
    if event.get("isBase64Encoded"):
        raw_body = base64.b64decode(raw_body).decode("utf-8")
    try:
        return json.loads(raw_body, parse_float=Decimal)
    except json.JSONDecodeError as exc:
        raise ApiError(f"Invalid JSON body: {exc}")


def _extract_path(event):
    # REST API (v1) proxy events use "path"; HTTP API (v2) events use "rawPath".
    return (event.get("path") or event.get("rawPath") or "").rstrip("/").lower()


def _extract_method(event):
    if "httpMethod" in event:
        return event["httpMethod"]
    return event.get("requestContext", {}).get("http", {}).get("method", "")


def lambda_handler(event, context):
    request_id = getattr(context, "aws_request_id", "local")
    path = _extract_path(event)
    method = _extract_method(event)
    query_params = event.get("queryStringParameters") or {}

    logger.info("Incoming request | request_id=%s method=%s path=%s", request_id, method, path)

    try:
        if path.endswith("/create"):
            result = crud.create_item(_parse_body(event))
        elif path.endswith("/read"):
            result = crud.read_item(query_params)
        elif path.endswith("/update"):
            result = crud.update_item(query_params, _parse_body(event))
        elif path.endswith("/delete"):
            result = crud.delete_item(query_params)
        else:
            raise ApiError(f"Unsupported route: {path or '/'}", status_code=404)

        logger.info("Request completed | request_id=%s status=200", request_id)
        return _response(200, {"success": True, "data": result})

    except crud.ValidationError as exc:
        logger.warning("Validation error | request_id=%s error=%s", request_id, exc)
        return _response(400, {"success": False, "error": str(exc)})

    except ApiError as exc:
        logger.warning("Client error | request_id=%s status=%s error=%s", request_id, exc.status_code, exc.message)
        return _response(exc.status_code, {"success": False, "error": exc.message})

    except Exception:
        logger.exception("Unhandled error | request_id=%s", request_id)
        return _response(500, {"success": False, "error": "Internal server error"})
