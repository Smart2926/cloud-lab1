import os
from threading import Lock
from datetime import datetime
from psycopg_pool import ConnectionPool

pool = None
schema_ready = False
lock = Lock()


def get_pool():
    global pool, schema_ready

    with lock:
        if pool is None:
            pool = ConnectionPool(
                conninfo="",
                kwargs={
                    "host": os.environ["PG_HOST"],
                    "dbname": os.environ["PG_DATABASE"],
                    "user": os.environ["PG_USER"],
                    "password": os.environ["PG_PASSWORD"],
                    "sslmode": "require",
                    "connect_timeout": 10
                },
                min_size=0,
                max_size=1,
                timeout=20,
                open=True
            )

        if not schema_ready:

            with pool.connection() as conn:

                conn.execute(
                    "SELECT pg_advisory_xact_lock(3001)"
                )

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS measurements (
                        message_id UUID PRIMARY KEY,
                        sensor_id TEXT NOT NULL,
                        sensor_type TEXT NOT NULL,
                        value DOUBLE PRECISION NOT NULL,
                        unit TEXT NOT NULL,
                        lat DOUBLE PRECISION NOT NULL,
                        lon DOUBLE PRECISION NOT NULL,
                        measured_at TIMESTAMPTZ NOT NULL,
                        is_anomaly BOOLEAN NOT NULL,
                        blob_key TEXT,
                        processed_at TIMESTAMPTZ DEFAULT NOW()
                    )
                """)

                conn.execute("""
                    ALTER TABLE measurements
                    ADD COLUMN IF NOT EXISTS blob_key TEXT
                """)

                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_sensor_time
                    ON measurements (
                        sensor_id,
                        measured_at DESC
                    )
                """)

            schema_ready = True

    return pool


def insert_measurement(message_id, data):

    sql = """
        INSERT INTO measurements (
            message_id,
            sensor_id,
            sensor_type,
            value,
            unit,
            lat,
            lon,
            measured_at,
            is_anomaly,
            blob_key
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON CONFLICT (message_id) DO NOTHING
    """

    measured_at = datetime.fromisoformat(
        data["measured_at"].replace("Z", "+00:00")
    )

    with get_pool().connection() as conn:

        cursor = conn.execute(sql, (
            message_id,
            data["sensor_id"],
            data["sensor_type"],
            data["value"],
            data["unit"],
            data["location"]["lat"],
            data["location"]["lon"],
            measured_at,
            data["is_anomaly"],
            data.get("blob_key")
            if data["sensor_type"] == "camera"
            else None
        ))

        inserted = cursor.rowcount == 1

    return inserted


def read_history(sensor_id, from_time, to_time, limit):

    conditions = ["sensor_id = %s"]
    params = [sensor_id]

    if from_time is not None:
        conditions.append("measured_at >= %s")
        params.append(from_time)

    if to_time is not None:
        conditions.append("measured_at <= %s")
        params.append(to_time)

    sql = """
        SELECT to_jsonb(m)
        FROM measurements AS m
        WHERE
    """ + " AND ".join(conditions) + """
        ORDER BY measured_at DESC, message_id DESC
        LIMIT %s
    """

    params.append(limit)

    with get_pool().connection() as conn:

        cursor = conn.execute(sql, params)

        measurements = [
            row[0] for row in cursor.fetchall()
        ]

    return measurements