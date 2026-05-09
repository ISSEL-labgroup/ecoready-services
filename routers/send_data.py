"""Data ingestion endpoint with schema validation.

This module provides the endpoint for sending data to a collection's
Kafka topic. Messages are validated against the collection's schema
before being produced to Kafka.
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Dict, List, Union

from fastapi import APIRouter, Body, Depends, HTTPException

from dependencies import (
    check_organization_exists,
    check_project_exists,
    verify_endpoint_access,
)
from utilities.collection_utils import (
    check_collection_exists,
    fetch_collection_schema,
    get_collection_by_id,
)
from utilities.kafka_connector import get_kafka_producer
from utilities.organization_utils import get_organization_by_id
from utilities.project_utils import get_project_by_id

logger = logging.getLogger(__name__)

flush_threshold = 1
router = APIRouter(
    dependencies=[Depends(check_organization_exists), Depends(check_project_exists)]
)
TAG = "Send Data"


def validate_message_against_simple_schema(
    message: dict, simple_schema: dict[str, str]
) -> tuple[bool, str]:
    """Validate message against the collection's simplified schema.

    Args:
        message: The data message to validate.
        simple_schema: Schema mapping field names to type strings.

    Returns:
        Tuple of (is_valid, error_message).
    """
    errors = []

    # Auto-generated fields are not required from the user
    auto_generated_fields = {"key", "timestamp", "day"}
    required_fields = set(simple_schema.keys()) - auto_generated_fields
    message_fields = set(message.keys()) - auto_generated_fields

    # Check for missing required fields
    missing_fields = required_fields - message_fields
    if missing_fields:
        errors.append(f"Missing required fields: {', '.join(missing_fields)}")

    # Check for extra fields not in schema
    extra_fields = message_fields - set(simple_schema.keys())
    if extra_fields:
        errors.append(f"Extra fields not allowed: {', '.join(extra_fields)}")

    # Validate field types
    for field_name, expected_type in simple_schema.items():
        if field_name in message:
            value = message[field_name]
            if value is None:
                if field_name in ("key", "timestamp"):
                    errors.append(f"Field '{field_name}' cannot be null")
                continue  # Accept None for optional fields
            if expected_type == "int" and not isinstance(value, int):
                errors.append(
                    f"Field '{field_name}' should be integer, got {type(value).__name__}"
                )
            elif expected_type == "float" and not isinstance(value, (int, float)):
                errors.append(
                    f"Field '{field_name}' should be number, got {type(value).__name__}"
                )
            elif expected_type == "text" and not isinstance(value, str):
                errors.append(
                    f"Field '{field_name}' should be string, got {type(value).__name__}"
                )
            elif expected_type == "bool" and not isinstance(value, bool):
                errors.append(
                    f"Field '{field_name}' should be boolean, got {type(value).__name__}"
                )
            elif expected_type == "date" and isinstance(value, str):
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    errors.append(
                        f"Field '{field_name}' should be valid date format (YYYY-MM-DD)"
                    )
            elif expected_type == "timestamp" and isinstance(value, str):
                try:
                    datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError:
                    errors.append(
                        f"Field '{field_name}' should be valid timestamp format (ISO 8601)"
                    )

    return len(errors) == 0, "; ".join(errors)


@router.post(
    "/organizations/{organization_id}/projects/{project_id}/collections/{collection_id}/send_data",
    tags=[TAG],
    dependencies=[Depends(check_collection_exists), Depends(verify_endpoint_access)],
)
async def send_data_to_collection(
    organization_id: uuid.UUID,
    project_id: uuid.UUID,
    collection_id: uuid.UUID,
    data: Union[Dict, List[Dict]] = Body(...),
):
    """Validate and send data to a collection's Kafka topic.

    Messages are validated against the collection's schema. If any message
    fails validation, the entire batch is rejected with detailed error info.

    Args:
        organization_id: The organization UUID.
        project_id: The project UUID.
        collection_id: The collection UUID.
        data: Single dict or list of dicts to send.

    Returns:
        Success message with processed count.

    Raises:
        HTTPException: If schema validation fails or Kafka production fails.
    """
    kafka_producer = get_kafka_producer()

    organization_name = get_organization_by_id(organization_id).organization_name
    project_name = get_project_by_id(project_id, organization_id).project_name
    collection = get_collection_by_id(collection_id, project_id, organization_id)
    collection_name = collection.collection_name
    topic_name = f"{organization_name}.{project_name}.{collection_name}"

    # Get the collection's schema for validation
    schema = await fetch_collection_schema(
        organization_name, project_name, collection_name
    )

    # Format data as a list of messages
    messages = [data] if isinstance(data, dict) else data

    valid_messages = []
    invalid_messages = []

    for i, original_message in enumerate(messages):
        message = original_message.copy()

        # STEP 1: Validate original message against schema (before auto-fields)
        if schema:
            is_valid, error_msg = validate_message_against_simple_schema(
                original_message, schema
            )
            if not is_valid:
                invalid_messages.append(
                    {
                        "message_index": i,
                        "original_message": original_message,
                        "error": error_msg,
                    }
                )
                continue

        # STEP 2: Add required auto-generated fields if missing
        if "key" not in message:
            message["key"] = "key"

        if "timestamp" not in message:
            message["timestamp"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

        # Convert timestamp and extract day
        try:
            timestamp_dt = datetime.fromisoformat(
                message["timestamp"].replace("Z", "+00:00")
            )
            message["day"] = timestamp_dt.strftime("%Y-%m-%d")
        except ValueError:
            invalid_messages.append(
                {
                    "message_index": i,
                    "original_message": original_message,
                    "error": f"Invalid timestamp format: {message.get('timestamp', 'missing')}",
                }
            )
            continue

        # STEP 3: Final validation with all fields
        if schema:
            final_is_valid, final_error = validate_message_against_simple_schema(
                message, schema
            )
            if final_is_valid:
                valid_messages.append(message)
            else:
                invalid_messages.append(
                    {
                        "message_index": i,
                        "original_message": original_message,
                        "processed_message": message,
                        "error": final_error,
                    }
                )
        else:
            valid_messages.append(message)

    # If there are invalid messages, reject the entire batch
    if invalid_messages:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Some messages failed schema validation",
                "total_messages": len(messages),
                "valid_count": len(valid_messages),
                "invalid_count": len(invalid_messages),
                "invalid_messages": invalid_messages,
                "schema": schema,
            },
        )

    # Produce valid messages to Kafka
    for i, message_data in enumerate(valid_messages):
        message_key = message_data.pop("key")
        kafka_value = json.dumps(message_data)
        kafka_producer.produce(topic_name, key=message_key, value=kafka_value)
        if (i + 1) % flush_threshold == 0:
            kafka_producer.flush()

    kafka_producer.flush()

    return {
        "message": f"Data sent to collection '{collection_name}' successfully.",
        "processed_count": len(valid_messages),
    }
