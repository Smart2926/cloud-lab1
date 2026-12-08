import requests
import logging
import random
import time

from io import BytesIO
from datetime import datetime, timezone
from PIL import Image, ImageDraw


MAX_IMAGE_BYTES = 1_000_000


def generate_image(sensor_id, measured_at):

    image = Image.new(
        "RGB",
        (640, 480),
        color=(
            random.randint(20, 150),
            random.randint(20, 150),
            random.randint(20, 150)
        )
    )

    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (20, 20, 620, 460),
        outline="white",
        width=3
    )

    draw.text(
        (40, 40),
        f"CAMERA: {sensor_id}",
        fill="white"
    )

    draw.text(
        (40, 70),
        measured_at,
        fill="white"
    )

    draw.text(
        (40, 100),
        "IoT CAMERA EMULATOR",
        fill="white"
    )

    buffer = BytesIO()

    image.save(buffer, format="PNG")

    return buffer.getvalue()


def run_camera(camera, url, api_key, stop, results):

    sensor_id = camera["sensor_id"]
    interval = camera["interval_seconds"]

    sent = 0
    errors = 0

    base_url = url.rstrip("/").rsplit("/", 1)[0]

    upload_endpoint = (
        f"{base_url}/cameras/"
        f"{sensor_id}/upload-url"
    )

    headers = {
        "x-api-key": api_key
    }

    with requests.Session() as session:

        while not stop.is_set():

            start = time.monotonic()

            try:

                measured_at = datetime.now(
                    timezone.utc
                ).isoformat()

                image = generate_image(
                    sensor_id,
                    measured_at
                )

                if len(image) > MAX_IMAGE_BYTES:
                    raise ValueError("Image too large")

                # Отримання SAS URL
                sas_response = session.post(
                    upload_endpoint,
                    headers=headers,
                    timeout=10
                )

                sas_response.raise_for_status()

                upload_info = sas_response.json()

                # Завантаження зображення до Blob Storage
                upload_response = session.put(
                    upload_info["upload_url"],
                    data=image,
                    headers={
                        "x-ms-blob-type": "BlockBlob",
                        "Content-Type": "image/png",
                        "If-None-Match": "*"
                    },
                    timeout=15
                )

                if upload_response.status_code != 201:
                    raise RuntimeError(
                        f"Blob upload HTTP "
                        f"{upload_response.status_code}"
                    )

                # Надсилання лише метаданих
                message = {
                    "sensor_id": sensor_id,
                    "sensor_type": "camera",
                    "value": len(image),
                    "unit": "bytes",
                    "location": {
                        "lat": camera["lat"],
                        "lon": camera["lon"]
                    },
                    "measured_at": measured_at,
                    "blob_key": upload_info["blob_key"]
                }

                response = session.post(
                    url,
                    json=message,
                    headers=headers,
                    timeout=10
                )

                if response.status_code == 202:

                    sent += 1

                    logging.info(
                        "%s: sent=%d errors=%d size=%d bytes",
                        sensor_id,
                        sent,
                        errors,
                        len(image)
                    )

                else:

                    raise RuntimeError(
                        f"Ingest HTTP {response.status_code}"
                    )

            except requests.RequestException as error:

                errors += 1

                logging.warning(
                    "%s: %s",
                    sensor_id,
                    type(error).__name__
                )

            except (ValueError, KeyError, RuntimeError) as error:

                errors += 1

                logging.warning(
                    "%s: %s",
                    sensor_id,
                    error
                )

            elapsed = time.monotonic() - start

            stop.wait(
                max(0, interval - elapsed)
            )

    results[sensor_id] = (sent, errors)