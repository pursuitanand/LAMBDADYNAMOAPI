import json

from src.app import lambda_handler


class FakeContext:
    aws_request_id = "test-request-id"


def _invoke(path, method, query=None, body=None):
    event = {
        "path": path,
        "httpMethod": method,
        "queryStringParameters": query,
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }
    result = lambda_handler(event, FakeContext())
    return result["statusCode"], json.loads(result["body"])


def test_create_then_read(dynamodb_table):
    status, resp = _invoke("/create", "POST", body={"employee_id": "1", "name": "Ada"})
    assert status == 200
    assert resp["success"] is True

    status, resp = _invoke("/read", "GET", query={"employee_id": "1"})
    assert status == 200
    assert resp["data"]["name"] == "Ada"


def test_create_missing_key_returns_400(dynamodb_table):
    status, resp = _invoke("/create", "POST", body={"name": "No Id"})
    assert status == 400
    assert resp["success"] is False


def test_read_missing_item_returns_none(dynamodb_table):
    status, resp = _invoke("/read", "GET", query={"employee_id": "does-not-exist"})
    assert status == 200
    assert resp["data"] is None


def test_update_item(dynamodb_table):
    _invoke("/create", "POST", body={"employee_id": "1", "name": "Ada", "department": "Engineering"})

    status, resp = _invoke("/update", "PUT", query={"employee_id": "1"}, body={"department": "Platform"})
    assert status == 200
    assert resp["data"]["department"] == "Platform"


def test_delete_item(dynamodb_table):
    _invoke("/create", "POST", body={"employee_id": "1", "name": "Ada"})

    status, _ = _invoke("/delete", "DELETE", query={"employee_id": "1"})
    assert status == 200

    status, resp = _invoke("/read", "GET", query={"employee_id": "1"})
    assert resp["data"] is None


def test_unknown_route_returns_404(dynamodb_table):
    status, resp = _invoke("/unknown", "GET")
    assert status == 404
    assert resp["success"] is False
