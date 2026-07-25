import os

import boto3
import pytest
from moto import mock_aws

os.environ.setdefault("AWS_REGION", "us-east-1")
os.environ.setdefault("TABLE_NAME", "employee-details")
os.environ.setdefault("PRIMARY_KEY", "employee_id")
os.environ.setdefault("LOG_LEVEL", "DEBUG")
# Dummy credentials so boto3 never accidentally reaches out to real AWS during tests.
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")


@pytest.fixture
def dynamodb_table():
    with mock_aws():
        # Reset the cached resource so it picks up the mocked AWS backend.
        from src import db

        db._dynamodb_resource = None

        client = boto3.resource("dynamodb", region_name=os.environ["AWS_REGION"])
        table = client.create_table(
            TableName=os.environ["TABLE_NAME"],
            AttributeDefinitions=[{"AttributeName": "employee_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "employee_id", "KeyType": "HASH"}],
            BillingMode="PAY_PER_REQUEST",
        )
        table.wait_until_exists()
        yield table
        db._dynamodb_resource = None
