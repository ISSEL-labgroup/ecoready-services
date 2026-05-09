# pylint: disable=too-few-public-methods
"""Data deletion endpoints.

This module provides API endpoints for deleting data from collections
based on time ranges and specific keys. Multi-tenant: organization_id
comes from the URL path.
"""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel

from dependencies import (
    check_organization_exists,
    check_project_exists,
    verify_master_access,
)
from utilities.cassandra_connector import get_cassandra_session
from utilities.collection_utils import check_collection_exists, get_collection_by_id
from utilities.organization_utils import get_organization_by_id
from utilities.project_utils import get_project_by_id

router = APIRouter(
    dependencies=[Depends(check_organization_exists), Depends(check_project_exists)]
)
TAG = "Delete Data"


class DeleteDataRequest(BaseModel):
    """Request model for deleting data from a collection.

    Attributes:
        key: Optional specific key to delete.
        timestamp_from: Optional start timestamp for deletion range.
        timestamp_to: Optional end timestamp for deletion range.
    """

    key: str | None = None
    timestamp_from: str | None = None
    timestamp_to: str | None = None


@router.delete(
    "/organizations/{organization_id}/projects/{project_id}/collections/{collection_id}/delete_data",
    tags=[TAG],
    dependencies=[Depends(check_collection_exists), Depends(verify_master_access)],
)
async def delete_data_from_collection(
    organization_id: uuid.UUID,
    project_id: uuid.UUID,
    collection_id: uuid.UUID,
    delete_request: DeleteDataRequest = Body(...),
):
    """Delete data from a collection based on various criteria.

    Deletion scenarios:
    - Delete all data for a specific key
    - Delete data for a key within a timestamp range
    - Delete all data within a timestamp range (all keys)

    Requires master API key or superadmin JWT.
    """
    session = get_cassandra_session()

    organization_name = get_organization_by_id(organization_id).organization_name
    project_name = get_project_by_id(project_id, organization_id).project_name
    collection_name = get_collection_by_id(
        collection_id, project_id, organization_id
    ).collection_name

    keyspace_name = f'"{organization_name}"'
    table_name = f'"{project_name}_{collection_name}"'

    if (
        not delete_request.key
        and not delete_request.timestamp_from
        and not delete_request.timestamp_to
    ):
        raise HTTPException(
            status_code=400,
            detail="At least one deletion criteria must be provided (key or timestamp range)",
        )

    try:
        ts_from = None
        ts_to = None
        if delete_request.timestamp_from:
            try:
                ts_from = datetime.fromisoformat(
                    delete_request.timestamp_from.replace("Z", "+00:00")
                )
            except ValueError as e:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid timestamp_from format. Use ISO format.",
                ) from e
        if delete_request.timestamp_to:
            try:
                ts_to = datetime.fromisoformat(
                    delete_request.timestamp_to.replace("Z", "+00:00")
                )
            except ValueError as e:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid timestamp_to format. Use ISO format.",
                ) from e

        if delete_request.key:
            if not ts_from and not ts_to:
                # Delete all data for this key across all days
                days_query = (
                    f'SELECT DISTINCT "day", "key" FROM {keyspace_name}.{table_name} '
                    'WHERE "key" = %s ALLOW FILTERING'
                )
                days_result = session.execute(days_query, [delete_request.key])
                days = [row.day for row in days_result]

                if not days:
                    return {
                        "message": "No data found for the specified key",
                        "criteria": {
                            "key": delete_request.key,
                            "timestamp_from": delete_request.timestamp_from,
                            "timestamp_to": delete_request.timestamp_to,
                        },
                    }

                for day in days:
                    day_delete_query = (
                        f'DELETE FROM {keyspace_name}.{table_name} '
                        f'WHERE "day" = %s AND "key" = %s'
                    )
                    session.execute(day_delete_query, [day, delete_request.key])
            else:
                # Delete data for specific key with timestamp filters
                time_conditions = []
                time_params: list[Any] = [delete_request.key]

                if ts_from and ts_to:
                    time_conditions.append('"timestamp" >= %s AND "timestamp" <= %s')
                    time_params.extend([ts_from, ts_to])
                elif ts_from:
                    time_conditions.append('"timestamp" >= %s')
                    time_params.append(ts_from)
                elif ts_to:
                    time_conditions.append('"timestamp" <= %s')
                    time_params.append(ts_to)

                time_where = " AND ".join(time_conditions)
                scan_query = (
                    f'SELECT "day", "key" FROM {keyspace_name}.{table_name} '
                    f'WHERE "key" = %s AND {time_where} ALLOW FILTERING'
                )
                scan_result = session.execute(scan_query, time_params)

                unique_days = {row.day for row in scan_result}
                days = list(unique_days)

                if not days:
                    return {
                        "message": "No data found for the specified criteria",
                        "criteria": {
                            "key": delete_request.key,
                            "timestamp_from": delete_request.timestamp_from,
                            "timestamp_to": delete_request.timestamp_to,
                        },
                    }

                for day in days:
                    day_conditions = ['"day" = %s', '"key" = %s']
                    day_params: list[Any] = [day, delete_request.key]

                    if ts_from and ts_to:
                        day_conditions.append(
                            '"timestamp" >= %s AND "timestamp" <= %s'
                        )
                        day_params.extend([ts_from, ts_to])
                    elif ts_from:
                        day_conditions.append('"timestamp" >= %s')
                        day_params.append(ts_from)
                    elif ts_to:
                        day_conditions.append('"timestamp" <= %s')
                        day_params.append(ts_to)

                    day_where_clause = " AND ".join(day_conditions)
                    day_delete_query = (
                        f"DELETE FROM {keyspace_name}.{table_name} "
                        f"WHERE {day_where_clause}"
                    )
                    session.execute(day_delete_query, day_params)
        else:
            # Delete across ALL keys within timestamp range
            if not ts_from and not ts_to:
                raise HTTPException(
                    status_code=400,
                    detail="When no key is specified, at least one timestamp filter must be provided",
                )

            time_conditions = []
            time_params = []

            if ts_from and ts_to:
                time_conditions.append('"timestamp" >= %s AND "timestamp" <= %s')
                time_params.extend([ts_from, ts_to])
            elif ts_from:
                time_conditions.append('"timestamp" >= %s')
                time_params.append(ts_from)
            elif ts_to:
                time_conditions.append('"timestamp" <= %s')
                time_params.append(ts_to)

            time_where = " AND ".join(time_conditions)
            scan_query = (
                f'SELECT "day", "key" FROM {keyspace_name}.{table_name} '
                f"WHERE {time_where} ALLOW FILTERING"
            )
            scan_result = session.execute(scan_query, time_params)

            unique_partitions = {(row.day, row.key) for row in scan_result}
            partitions = list(unique_partitions)

            if not partitions:
                return {
                    "message": "No data found for the specified time range",
                    "criteria": {
                        "key": delete_request.key,
                        "timestamp_from": delete_request.timestamp_from,
                        "timestamp_to": delete_request.timestamp_to,
                    },
                }

            for day, key in partitions:
                day_conditions = ['"day" = %s', '"key" = %s']
                day_params = [day, key]

                if ts_from and ts_to:
                    day_conditions.append(
                        '"timestamp" >= %s AND "timestamp" <= %s'
                    )
                    day_params.extend([ts_from, ts_to])
                elif ts_from:
                    day_conditions.append('"timestamp" >= %s')
                    day_params.append(ts_from)
                elif ts_to:
                    day_conditions.append('"timestamp" <= %s')
                    day_params.append(ts_to)

                day_where_clause = " AND ".join(day_conditions)
                day_delete_query = (
                    f"DELETE FROM {keyspace_name}.{table_name} "
                    f"WHERE {day_where_clause}"
                )
                session.execute(day_delete_query, day_params)

        return {
            "message": "Data deleted successfully",
            "criteria": {
                "key": delete_request.key,
                "timestamp_from": delete_request.timestamp_from,
                "timestamp_to": delete_request.timestamp_to,
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to delete data: {str(e)}"
        ) from e
