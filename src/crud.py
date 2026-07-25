from boto3.dynamodb.conditions import Attr

from . import config
from .db import get_table
from .logger import get_logger

logger = get_logger(__name__)


class ValidationError(Exception):
    """Raised for bad caller input (missing key, empty body, etc.)."""


def create_item(payload):
    if not payload:
        raise ValidationError("Request body is required for create")
    if config.PRIMARY_KEY not in payload:
        raise ValidationError(f"'{config.PRIMARY_KEY}' is required in the request body")

    table = get_table()
    table.put_item(Item=payload)
    logger.info("Created item %s=%s", config.PRIMARY_KEY, payload[config.PRIMARY_KEY])
    return payload


def read_item(params):
    params = params or {}
    table = get_table()

    if config.PRIMARY_KEY in params:
        key_value = params[config.PRIMARY_KEY]
        response = table.get_item(Key={config.PRIMARY_KEY: key_value})
        item = response.get("Item")
        logger.info("Read by key %s=%s -> %s", config.PRIMARY_KEY, key_value, "found" if item else "not found")
        return item

    # No primary key supplied: scan the table, applying any other
    # query-string params as an equality filter. Fine for a small,
    # simple table; swap for a Query + GSI if the table grows large.
    scan_kwargs = {}
    if params:
        filter_expr = None
        for attr_name, attr_value in params.items():
            condition = Attr(attr_name).eq(attr_value)
            filter_expr = condition if filter_expr is None else filter_expr & condition
        scan_kwargs["FilterExpression"] = filter_expr

    response = table.scan(**scan_kwargs)
    items = response.get("Items", [])
    logger.info("Scan returned %d item(s)", len(items))
    return items


def update_item(params, payload):
    params = params or {}
    if config.PRIMARY_KEY not in params:
        raise ValidationError(f"'{config.PRIMARY_KEY}' query parameter is required for update")
    if not payload:
        raise ValidationError("Request body with fields to update is required")

    update_parts = []
    attr_names = {}
    attr_values = {}
    for field_name, field_value in payload.items():
        name_placeholder = f"#{field_name}"
        value_placeholder = f":{field_name}"
        update_parts.append(f"{name_placeholder} = {value_placeholder}")
        attr_names[name_placeholder] = field_name
        attr_values[value_placeholder] = field_value

    table = get_table()
    response = table.update_item(
        Key={config.PRIMARY_KEY: params[config.PRIMARY_KEY]},
        UpdateExpression="SET " + ", ".join(update_parts),
        ExpressionAttributeNames=attr_names,
        ExpressionAttributeValues=attr_values,
        ReturnValues="ALL_NEW",
    )
    logger.info("Updated item %s=%s", config.PRIMARY_KEY, params[config.PRIMARY_KEY])
    return response.get("Attributes")


def delete_item(params):
    params = params or {}
    if config.PRIMARY_KEY not in params:
        raise ValidationError(f"'{config.PRIMARY_KEY}' query parameter is required for delete")

    table = get_table()
    table.delete_item(Key={config.PRIMARY_KEY: params[config.PRIMARY_KEY]})
    logger.info("Deleted item %s=%s", config.PRIMARY_KEY, params[config.PRIMARY_KEY])
    return {config.PRIMARY_KEY: params[config.PRIMARY_KEY]}
