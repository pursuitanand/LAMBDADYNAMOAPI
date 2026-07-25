import os

AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
TABLE_NAME = os.environ.get("TABLE_NAME", "employee-details")
PRIMARY_KEY = os.environ.get("PRIMARY_KEY", "employee_id")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

# Only used for local development against DynamoDB Local.
# Must stay unset in Lambda so boto3 talks to real AWS DynamoDB.
DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL")
