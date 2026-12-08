import os
import re
import uuid

from datetime import datetime, timezone, timedelta

from azure.storage.blob import (
    BlobClient,
    BlobSasPermissions,
    generate_blob_sas
)


MAX_IMAGE_BYTES = 1_000_000
SAS_MINUTES = 10


def validate_camera_id(sensor_id):

    if not isinstance(sensor_id, str):
        raise ValueError("Invalid camera sensor_id")

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}",
        sensor_id
    ):
        raise ValueError("Invalid camera sensor_id")


def validate_camera_key(sensor_id, blob_key):

    validate_camera_id(sensor_id)

    pattern = (
        rf"camera/{re.escape(sensor_id)}/"
        r"[0-9a-f]{32}\.png"
    )

    if not isinstance(blob_key, str):
        raise ValueError("Invalid blob_key")

    if not re.fullmatch(pattern, blob_key):
        raise ValueError("Invalid blob_key")


def get_blob_client(blob_key):

    return BlobClient(
        account_url=os.environ["BLOB_ENDPOINT"],
        container_name=os.environ["BLOB_CONTAINER"],
        blob_name=blob_key,
        credential=os.environ["BLOB_ACCOUNT_KEY"]
    )


def create_signed_url(blob_key, permissions):

    sas = generate_blob_sas(
        account_name=os.environ["BLOB_ACCOUNT_NAME"],
        container_name=os.environ["BLOB_CONTAINER"],
        blob_name=blob_key,
        account_key=os.environ["BLOB_ACCOUNT_KEY"],
        permission=permissions,
        expiry=datetime.now(timezone.utc) + timedelta(
            minutes=SAS_MINUTES
        ),
        protocol="https"
    )

    blob = get_blob_client(blob_key)

    return f"{blob.url}?{sas}"


def create_upload_url(sensor_id):

    validate_camera_id(sensor_id)

    blob_key = (
        f"camera/{sensor_id}/"
        f"{uuid.uuid4().hex}.png"
    )

    upload_url = create_signed_url(
        blob_key,
        BlobSasPermissions(create=True)
    )

    return {
        "blob_key": blob_key,
        "upload_url": upload_url,
        "expires_in": SAS_MINUTES * 60
    }


def create_read_url(sensor_id, blob_key):

    validate_camera_key(sensor_id, blob_key)

    return create_signed_url(
        blob_key,
        BlobSasPermissions(read=True)
    )


def verify_uploaded_image(
    sensor_id,
    blob_key,
    expected_size
):

    validate_camera_key(sensor_id, blob_key)

    blob = get_blob_client(blob_key)

    properties = blob.get_blob_properties()

    if not 1 <= properties.size <= MAX_IMAGE_BYTES:
        raise ValueError("Invalid image size")

    if properties.size != expected_size:
        raise ValueError("Image size mismatch")

    if properties.content_settings.content_type != "image/png":
        raise ValueError("Invalid image content type")