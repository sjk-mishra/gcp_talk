"""Cloud Storage tools for bucket and object operations.

These functions are designed to be used as ADK agent tools. They use type hints
and docstrings so the LLM can understand when and how to call them.
"""

from pathlib import Path
from typing import Optional

from google.cloud import storage

from ..config.gcp_config import get_gcp_config, GCPConfigError


def _get_client(project_override: Optional[str] = None) -> tuple[storage.Client, str]:
    """Get Storage client and project_id from GCP config. Use project_override if provided."""
    config = get_gcp_config()
    credentials = config.get_credentials()
    default_project = config.get_project_id()
    project = project_override or default_project
    client = storage.Client(project=project, credentials=credentials)
    return client, project


def create_bucket(
    name: str,
    location: str = "US",
    storage_class: str = "STANDARD",
    project_id: Optional[str] = None,
) -> str:
    """Create a new Cloud Storage bucket in the project.

    Args:
        name: Globally unique bucket name (3–63 chars, lowercase letters, numbers, hyphens).
        location: Location (e.g. US, EU, us-central1, asia-northeast1). Use US or EU for multi-region.
        storage_class: STANDARD, NEARLINE, COLDLINE, or ARCHIVE. Default STANDARD.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message with bucket name and location.
    """
    try:
        client, project = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        bucket = client.bucket(name)
        bucket.location = location
        bucket.storage_class = storage_class
        bucket.create(project=project)
        return (
            f"Bucket '{name}' created in project {project}. "
            f"Location: {location}, storage class: {storage_class}."
        )
    except Exception as e:
        return f"Failed to create bucket: {e}"


def list_buckets(project_id: Optional[str] = None) -> str:
    """List all Cloud Storage buckets in the project.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        A summary of bucket names, locations, and storage classes.
    """
    try:
        client, project = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        buckets = list(client.list_buckets())
        if not buckets:
            return f"No buckets found in project {project}."

        lines = []
        for b in buckets:
            lines.append(
                f"- {b.name} | location: {b.location or 'N/A'} | storage class: {b.storage_class or 'N/A'}"
            )
        return "Buckets:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list buckets: {e}"


def get_bucket_info(bucket_name: str, project_id: Optional[str] = None) -> str:
    """Get metadata and basic info for a bucket (location, storage class, approximate count/size if available).

    Args:
        bucket_name: Name of the bucket.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Bucket metadata summary.
    """
    try:
        client, project = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        bucket = client.bucket(bucket_name)
        bucket.reload()
        info = [
            f"name: {bucket.name}",
            f"location: {bucket.location or 'N/A'}",
            f"storage_class: {bucket.storage_class or 'N/A'}",
            f"created: {bucket.time_created}",
            f"project: {project}",
        ]
        return "Bucket info:\n" + "\n".join(info)
    except Exception as e:
        return f"Failed to get bucket info: {e}"


def upload_file(
    bucket_name: str,
    source_file_path: str,
    destination_blob_name: Optional[str] = None,
    project_id: Optional[str] = None,
) -> str:
    """Upload a local file to a Cloud Storage bucket.

    Args:
        bucket_name: Name of the bucket.
        source_file_path: Local path to the file to upload.
        destination_blob_name: Object name in the bucket (defaults to the source file name).
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message with bucket and object name.
    """
    try:
        client, _ = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    path = Path(source_file_path)
    if not path.is_file():
        return f"Local file not found: {source_file_path}"

    blob_name = destination_blob_name or path.name

    try:
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.upload_from_filename(str(path))
        return f"Uploaded {source_file_path} to gs://{bucket_name}/{blob_name}."
    except Exception as e:
        return f"Failed to upload file: {e}"


def download_file(
    bucket_name: str,
    source_blob_name: str,
    destination_file_path: str,
    project_id: Optional[str] = None,
) -> str:
    """Download an object from a Cloud Storage bucket to a local file.

    Args:
        bucket_name: Name of the bucket.
        source_blob_name: Name of the object in the bucket.
        destination_file_path: Local path where the file will be saved.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message with destination path.
    """
    try:
        client, _ = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(source_blob_name)
        blob.download_to_filename(destination_file_path)
        return f"Downloaded gs://{bucket_name}/{source_blob_name} to {destination_file_path}."
    except Exception as e:
        return f"Failed to download file: {e}"


def delete_bucket(
    bucket_name: str,
    force_delete_objects: bool = False,
    project_id: Optional[str] = None,
) -> str:
    """Delete a Cloud Storage bucket. Fails if the bucket is non-empty unless force_delete_objects is True.

    Args:
        bucket_name: Name of the bucket to delete.
        force_delete_objects: If True, delete all objects in the bucket first, then the bucket.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message for the delete operation.
    """
    try:
        client, _ = _get_client(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        bucket = client.bucket(bucket_name)
        if force_delete_objects:
            for blob in bucket.list_blobs():
                blob.delete()
        bucket.delete(force=force_delete_objects)
        return f"Bucket '{bucket_name}' has been deleted."
    except Exception as e:
        return f"Failed to delete bucket: {e}"
