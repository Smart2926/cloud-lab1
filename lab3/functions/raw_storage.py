import os
import logging
from threading import Lock
from datetime import datetime, timezone

from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosResourceExistsError


client = None
container = None
lock = Lock()


def get_container():
    global client, container

    with lock:

        if container is None:

            client = CosmosClient(
                url=os.environ["COSMOS_ENDPOINT"],
                credential=os.environ["COSMOS_KEY"]
            )

            database = client.get_database_client(
                os.environ["COSMOS_DATABASE"]
            )

            container = database.get_container_client(
                os.environ["COSMOS_CONTAINER"]
            )

    return container


def normalize_time(value):

    if isinstance(value, str):
        value = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    if value.tzinfo is None:
        raise ValueError("Timezone is required")

    return value.astimezone(
        timezone.utc
    ).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")


def insert_raw_measurement(message_id, data):

    document = {
        "id": str(message_id),
        "sensor_id": data["sensor_id"],
        "measured_at": normalize_time(data["measured_at"]),
        "raw": data
    }

    try:

        get_container().create_item(
            body=document
        )

        logging.info(
            "Raw stored: id=%s",
            message_id
        )

        return True

    except CosmosResourceExistsError:

        logging.info(
            "Raw duplicate ignored: id=%s",
            message_id
        )

        return False


def read_raw_history(sensor_id, from_time, to_time, limit):

    conditions = [
        "c.sensor_id = @sensor_id"
    ]

    params = [
        {
            "name": "@sensor_id",
            "value": sensor_id
        },
        {
            "name": "@limit",
            "value": limit
        }
    ]

    if from_time is not None:

        conditions.append(
            "c.measured_at >= @from"
        )

        params.append({
            "name": "@from",
            "value": normalize_time(from_time)
        })

    if to_time is not None:

        conditions.append(
            "c.measured_at <= @to"
        )

        params.append({
            "name": "@to",
            "value": normalize_time(to_time)
        })

    query = """
        SELECT TOP @limit *
        FROM c
        WHERE
    """ + " AND ".join(conditions) + """
        ORDER BY c.measured_at DESC
    """

    items = get_container().query_items(
        query=query,
        parameters=params,
        partition_key=sensor_id
    )

    return [
        item["raw"] for item in items
    ]