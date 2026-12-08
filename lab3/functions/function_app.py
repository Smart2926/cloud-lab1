import azure.functions as func
import json
import os
import uuid
import math
import hmac
import logging

from copy import deepcopy
from datetime import datetime, timezone, timedelta

from storage import (
    insert_measurement,
    read_history
)

from raw_storage import (
    insert_raw_measurement,
    read_raw_history
)

from blob_storage import (
    MAX_IMAGE_BYTES,
    validate_camera_key,
    create_upload_url,
    create_read_url,
    verify_uploaded_image
)


app = func.FunctionApp()


UNITS = {
    "temperature": "C",
    "humidity": "%",
    "light": "lx",
    "camera": "bytes"
}


RANGES = {
    "temperature": (-40, 85),
    "humidity": (0, 100),
    "light": (0, 100000),
    "camera": (1, MAX_IMAGE_BYTES)
}


def response(data, status):
    return func.HttpResponse(
        json.dumps(data),
        status_code=status,
        mimetype="application/json",
        headers={
            "Cache-Control": "no-store"
        }
    )


def authorized(req):

    expected = os.getenv("API_KEY", "")
    received = req.headers.get("x-api-key", "")

    return bool(expected) and hmac.compare_digest(
        received.encode("utf-8"),
        expected.encode("utf-8")
    )


def is_number(value):
    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


# ----------------------------------------
# Validation
# ----------------------------------------

def validate(data):

    if not isinstance(data, dict):
        raise ValueError("JSON object required")

    required_fields = [
        "sensor_id",
        "sensor_type",
        "value",
        "unit",
        "location",
        "measured_at"
    ]

    for field in required_fields:
        if field not in data:
            raise ValueError(f"Missing field: {field}")

    sensor_id = data["sensor_id"]

    if not isinstance(sensor_id, str) or not sensor_id.strip():
        raise ValueError("Invalid sensor_id")

    sensor_type = data["sensor_type"]

    if not isinstance(sensor_type, str) or sensor_type not in UNITS:
        raise ValueError("Invalid sensor_type")

    if not is_number(data["value"]):
        raise ValueError("Invalid value")

    if data["unit"] != UNITS[sensor_type]:
        raise ValueError("Invalid unit")

    # Валідація повідомлень камери
    if sensor_type == "camera":

        if type(data["value"]) is not int:
            raise ValueError("Image size must be integer")

        if not 1 <= data["value"] <= MAX_IMAGE_BYTES:
            raise ValueError("Invalid image size")

        validate_camera_key(
            sensor_id,
            data.get("blob_key")
        )

        allowed_fields = set(required_fields) | {
            "message_id",
            "blob_key"
        }

        if set(data) - allowed_fields:
            raise ValueError("Unexpected camera fields")

    location = data["location"]

    if not isinstance(location, dict):
        raise ValueError("Invalid location")

    lat = location.get("lat")
    lon = location.get("lon")

    if not is_number(lat) or not -90 <= lat <= 90:
        raise ValueError("Invalid latitude")

    if not is_number(lon) or not -180 <= lon <= 180:
        raise ValueError("Invalid longitude")

    try:

        timestamp = data["measured_at"]

        if not isinstance(timestamp, str) or "T" not in timestamp:
            raise ValueError()

        dt = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        if dt.utcoffset() != timedelta(0):
            raise ValueError()

    except (ValueError, TypeError):

        raise ValueError(
            "measured_at must be ISO 8601 UTC"
        )


# ----------------------------------------
# Ingest
# ----------------------------------------

@app.function_name(name="Ingest")
@app.route(
    route="measurements",
    methods=["POST"],
    auth_level=func.AuthLevel.ANONYMOUS
)
@app.service_bus_queue_output(
    arg_name="message",
    queue_name="measurements",
    connection="SERVICE_BUS_CONNECTION"
)
def ingest(
    req: func.HttpRequest,
    message: func.Out[str]
) -> func.HttpResponse:

    if not authorized(req):

        return response({
            "error": "Invalid API key"
        }, 401)

    try:

        data = req.get_json()
        validate(data)

    except (ValueError, OverflowError) as error:

        return response({
            "error": str(error)
        }, 400)

    message_id = str(uuid.uuid4())

    data["message_id"] = message_id

    message.set(json.dumps(data))

    logging.info(
        "Accepted message %s from %s",
        message_id,
        data["sensor_id"]
    )

    return response({
        "message_id": message_id
    }, 202)


# ----------------------------------------
# ProcessMeasurement
# ----------------------------------------

@app.function_name(name="ProcessMeasurement")
@app.service_bus_queue_trigger(
    arg_name="message",
    queue_name="measurements",
    connection="SERVICE_BUS_CONNECTION"
)
def process_measurement(message: func.ServiceBusMessage):

    try:

        data = json.loads(
            message.get_body().decode("utf-8")
        )

        validate(data)

        message_id = str(uuid.UUID(data["message_id"]))

        # Копія сирих даних
        raw_data = deepcopy(data)

        sensor_type = data["sensor_type"]
        value = data["value"]

        if sensor_type == "camera":

            verify_uploaded_image(
                data["sensor_id"],
                data["blob_key"],
                value
            )

            logging.info(
                "Camera image verified: sensor=%s blob=%s",
                data["sensor_id"],
                data["blob_key"]
            )

        minimum, maximum = RANGES[sensor_type]

        data["is_anomaly"] = not (
            minimum <= value <= maximum
        )

        insert_raw_measurement(
            message_id,
            raw_data
        )

        inserted = insert_measurement(
            message_id,
            data
        )

        if inserted:

            logging.info(
                "Processed: id=%s sensor=%s type=%s value=%s anomaly=%s",
                message_id,
                data["sensor_id"],
                sensor_type,
                value,
                data["is_anomaly"]
            )

        else:

            logging.info(
                "Duplicate ignored: id=%s",
                message_id
            )

    except Exception:

        logging.exception(
            "Measurement processing failed"
        )

        raise



def parse_history_time(value):

    if value is None:
        return None

    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        raise ValueError("Timezone is required")

    return result.astimezone(timezone.utc)


@app.function_name(name="GetHistory")
@app.route(
    route="sensors/{sensor_id}/history",
    methods=["GET"],
    auth_level=func.AuthLevel.ANONYMOUS
)
def get_history(
    req: func.HttpRequest
) -> func.HttpResponse:

    if not authorized(req):

        return response({
            "error": "Unauthorized"
        }, 401)

    sensor_id = req.route_params.get("sensor_id")

    try:

        from_time = parse_history_time(
            req.params.get("from")
        )

        to_time = parse_history_time(
            req.params.get("to")
        )

        limit = int(
            req.params.get("limit", "100")
        )

        source = req.params.get(
            "source", "sql"
        ).lower()

        if not 1 <= limit <= 1000:

            raise ValueError(
                "limit must be between 1 and 1000"
            )

        if from_time and to_time and from_time > to_time:

            raise ValueError(
                "from must not be later than to"
            )

        if source not in ("sql", "nosql"):

            raise ValueError(
                "source must be sql or nosql"
            )

    except (ValueError, OverflowError) as error:

        return response({
            "error": str(error)
        }, 400)

    try:

        if source == "nosql":

            measurements = read_raw_history(
                sensor_id,
                from_time,
                to_time,
                limit
            )

        else:

            measurements = read_history(
                sensor_id,
                from_time,
                to_time,
                limit
            )

        for measurement in measurements:

            if measurement.get("sensor_type") == "camera":

                blob_key = measurement.get("blob_key")

                if blob_key:

                    measurement["image_url"] = create_read_url(
                        measurement["sensor_id"],
                        blob_key
                    )

                    measurement["image_url_expires_in"] = 600

        logging.info(
            "History: source=%s sensor=%s records=%d",
            source,
            sensor_id,
            len(measurements)
        )

        return response(
            measurements,
            200
        )

    except Exception:

        logging.exception(
            "History query failed"
        )

        return response({
            "error": "History query failed"
        }, 500)


@app.function_name(name="GetUploadUrl")
@app.route(
    route="cameras/{sensor_id}/upload-url",
    methods=["POST"],
    auth_level=func.AuthLevel.ANONYMOUS
)
def get_upload_url(
    req: func.HttpRequest
) -> func.HttpResponse:

    if not authorized(req):

        return response({
            "error": "Unauthorized"
        }, 401)

    sensor_id = req.route_params.get("sensor_id")

    try:

        result = create_upload_url(sensor_id)

        logging.info(
            "Upload URL created for %s",
            sensor_id
        )

        return response(result, 200)

    except ValueError as error:

        return response({
            "error": str(error)
        }, 400)

    except Exception:

        logging.exception(
            "SAS generation failed"
        )

        return response({
            "error": "Storage error"
        }, 500)