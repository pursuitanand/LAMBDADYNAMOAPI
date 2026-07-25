import boto3

from . import config

_dynamodb_resource = None


def get_dynamodb_resource():
    """Lazily create and cache the boto3 DynamoDB resource.

    Cached at module scope so it survives across warm Lambda invocations
    instead of being rebuilt (and re-authenticated) on every request.
    """
    global _dynamodb_resource
    if _dynamodb_resource is None:
        kwargs = {"region_name": config.AWS_REGION}
        if config.DYNAMODB_ENDPOINT_URL:
            kwargs["endpoint_url"] = config.DYNAMODB_ENDPOINT_URL
        _dynamodb_resource = boto3.resource("dynamodb", **kwargs)
    return _dynamodb_resource


def get_table(table_name=None):
    return get_dynamodb_resource().Table(table_name or config.TABLE_NAME)
