import requests
import random
import time
import json
import os
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from camera import run_camera

with open(Path(__file__).with_name("config.json")) as file:
    config = json.load(file)

URL = os.getenv("API_URL", config["url"])
API_KEY = os.environ["API_KEY"]
DURATION = int(os.getenv("DURATION_SECONDS", config["duration_seconds"]))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s"
)

stop = threading.Event()
results = {}


def run_sensor(sensor):
    sent = 0
    errors = 0
    sensor_id = sensor["sensor_id"]
    interval = sensor["interval_ms"] / 1000

    with requests.Session() as session:
        while not stop.is_set():
            start = time.monotonic()

            message = {
                "sensor_id": sensor_id,
                "sensor_type": sensor["sensor_type"],
                "value": round(random.uniform(
                    sensor["min"], sensor["max"]
                ), 2),
                "unit": sensor["unit"],
                "location": {
                    "lat": sensor["lat"],
                    "lon": sensor["lon"]
                },
                "measured_at": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            try:
                response = session.post(
                    URL,
                    json=message,
                    headers={"x-api-key": API_KEY},
                    timeout=5
                )

                if response.status_code == 202:
                    sent += 1
                else:
                    errors += 1
                    logging.warning(
                        "%s: HTTP %s",
                        sensor_id,
                        response.status_code
                    )

            except requests.RequestException as error:
                errors += 1
                logging.warning(
                    "%s: %s",
                    sensor_id,
                    error
                )

            if (sent + errors) % 100 == 0:
                logging.info(
                    "%s: sent=%d errors=%d",
                    sensor_id, sent, errors
                )

            elapsed = time.monotonic() - start
            stop.wait(max(0, interval - elapsed))

    results[sensor_id] = (sent, errors)


for sensor in config["sensors"]:
    if not 20 <= sensor["interval_ms"] <= 100:
        raise ValueError("Invalid sensor interval")

threads = []

for sensor in config["sensors"]:
    thread = threading.Thread(
        target=run_sensor,
        args=(sensor,)
    )
    threads.append(thread)
    thread.start()
camera_config = config["camera"]

if not 10 <= camera_config["interval_seconds"] <= 30:
    raise ValueError("Invalid camera interval")

camera_thread = threading.Thread(
    target=run_camera,
    args=(
        camera_config,
        URL,
        API_KEY,
        stop,
        results
    )
)

threads.append(camera_thread)
camera_thread.start()

try:
    time.sleep(DURATION)

except KeyboardInterrupt:
    pass

finally:
    stop.set()

    for thread in threads:
        thread.join()

    for sensor_id, (sent, errors) in results.items():
        logging.info(
            "%s FINAL: sent=%d errors=%d",
            sensor_id, sent, errors
        )

    logging.info(
        "TOTAL: sent=%d errors=%d",
        sum(r[0] for r in results.values()),
        sum(r[1] for r in results.values())
    )