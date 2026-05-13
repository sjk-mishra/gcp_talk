"""Compute Engine tools for creating, listing, and managing VM instances.

These functions are designed to be used as ADK agent tools. They use type hints
and docstrings so the LLM can understand when and how to call them.
"""

from typing import Optional
from google.cloud import compute_v1
from google.cloud.compute_v1.types import (
    Instance,
    AttachedDisk,
    AttachedDiskInitializeParams,
    NetworkInterface,
    AccessConfig,
)

from ..config.gcp_config import get_gcp_config, GCPConfigError


def _get_client() -> tuple[compute_v1.InstancesClient, str]:
    """Get InstancesClient and project_id from GCP config."""
    config = get_gcp_config()
    credentials = config.get_credentials()
    project_id = config.get_project_id()
    client = compute_v1.InstancesClient(credentials=credentials)
    return client, project_id


def _instance_to_dict(instance: Instance) -> dict:
    """Convert Instance proto to a serializable dict for tool responses."""
    return {
        "name": instance.name,
        "id": instance.id,
        "zone": instance.zone.split("/")[-1] if instance.zone else None,
        "machine_type": instance.machine_type.split("/")[-1] if instance.machine_type else None,
        "status": instance.status,
        "creation_timestamp": instance.creation_timestamp,
        "network_interfaces": [
            {
                "network": ni.network.split("/")[-1] if ni.network else None,
                "network_ip": ni.network_i_p if hasattr(ni, "network_i_p") else getattr(ni, "network_ip", None),
                "access_configs": [
                    {"nat_i_p": getattr(ac, "nat_i_p", None) or getattr(ac, "nat_ip", None)}
                    for ac in (ni.access_configs or [])
                ],
            }
            for ni in (instance.network_interfaces or [])
        ],
        "self_link": instance.self_link,
    }


def create_vm_instance(
    name: str,
    zone: str,
    machine_type: str = "e2-medium",
    disk_size_gb: int = 10,
    image_project: str = "debian-cloud",
    image_family: str = "debian-12",
    network: str = "default",
    project_id: Optional[str] = None,
) -> str:
    """Create (deploy) a new VM instance in the specified zone.

    Args:
        name: Unique name for the VM instance (lowercase, numbers, hyphens; 1-63 chars).
        zone: GCP zone, e.g. us-central1-a.
        machine_type: Machine type, e.g. e2-medium (default), e2-standard-2, n1-standard-1.
            If you see ZONE_RESOURCE_POOL_EXHAUSTED, pick another type (often e2-*) or another zone.
        disk_size_gb: Boot disk size in GB.
        image_project: Project that provides the image (e.g. debian-cloud, ubuntu-os-cloud).
        image_family: Image family for the boot disk (e.g. debian-12, ubuntu-2204-lts).
        network: VPC network name (default is 'default').
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        A message when creation finishes (success, async failure after submit, or API error).
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    zone = zone.strip()
    if " " in zone:
        return (
            f"Invalid zone {zone!r}: GCP zone names must not contain spaces "
            "(e.g. use us-central1-a, not 'us central1-a')."
        )

    source_image = f"projects/{image_project}/global/images/family/{image_family}"
    machine_type_url = f"zones/{zone}/machineTypes/{machine_type}"
    network_url = f"projects/{project}/global/networks/{network}"

    instance = Instance(
        name=name,
        machine_type=machine_type_url,
        disks=[
            AttachedDisk(
                boot=True,
                auto_delete=True,
                initialize_params=AttachedDiskInitializeParams(
                    source_image=source_image,
                    disk_size_gb=disk_size_gb,
                ),
            )
        ],
        network_interfaces=[
            NetworkInterface(
                network=network_url,
                access_configs=[
                    AccessConfig(name="External NAT", type_="ONE_TO_ONE_NAT"),
                ],
            )
        ],
    )

    try:
        operation = client.insert(
            project=project,
            zone=zone,
            instance_resource=instance,
        )
        op_name = getattr(operation, "name", "N/A")
        try:
            operation.result(timeout=300)
        except Exception as poll_err:
            return (
                f"VM insert was submitted for '{name}' in {zone} (operation: {op_name}) "
                f"but did not finish successfully: {poll_err}. "
                "In Cloud Console open Compute Engine > Operations (or VM instances) "
                "for this project and inspect the failed insert; common causes are "
                "Compute Engine API disabled, missing default VPC, quota, or IAM."
            )
        try:
            created = client.get(project=project, zone=zone, instance=name)
            d = _instance_to_dict(created)
            return (
                f"VM instance '{name}' was created in zone {zone} (status: {created.status}). "
                f"Machine type: {machine_type}, boot disk: {disk_size_gb} GB from {image_family}. "
                f"Console: self_link={d.get('self_link', 'N/A')}"
            )
        except Exception as get_err:
            return (
                f"Insert operation completed for '{name}' in {zone} (operation: {op_name}) "
                f"but fetching the instance failed: {get_err}. "
                "Refresh VM instances in the console or check Operations for details."
            )
    except Exception as e:
        return f"Failed to create VM instance: {e}"


def list_vm_instances(
    zone: Optional[str] = None,
    project_id: Optional[str] = None,
) -> str:
    """List VM instances in the project. If zone is given, list only that zone; otherwise list all zones.

    Args:
        zone: Optional zone (e.g. us-central1-a). If omitted, instances from all zones are listed.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        A summary of VM instances (name, zone, machine type, status).
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        if zone:
            items = client.list(project=project, zone=zone)
            instances = list(items)
        else:
            # List instances in all zones via aggregate list
            instances = []
            for zone_scope, zone_response in client.aggregated_list(project=project):
                if zone_response.instances:
                    instances.extend(zone_response.instances)

        if not instances:
            scope = f"zone {zone}" if zone else "project"
            return f"No VM instances found in {scope}."

        lines = []
        for inst in instances:
            d = _instance_to_dict(inst)
            lines.append(
                f"- {d['name']} | zone: {d['zone']} | type: {d['machine_type']} | status: {d['status']}"
            )
        return "VM instances:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list VM instances: {e}"


def get_vm_details(
    name: str,
    zone: str,
    project_id: Optional[str] = None,
) -> str:
    """Get detailed information about a specific VM instance.

    Args:
        name: The VM instance name.
        zone: GCP zone where the instance is located (e.g. us-central1-a).
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Detailed instance information (name, zone, machine type, status, disks, network, etc.).
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        instance = client.get(
            project=project,
            zone=zone,
            instance=name,
        )
        d = _instance_to_dict(instance)
        # Add a few more details
        d["creation_timestamp"] = instance.creation_timestamp
        d["status_message"] = getattr(instance, "status_message", None) or ""
        lines = [f"{k}: {v}" for k, v in d.items() if v is not None]
        return "VM details:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to get VM details: {e}"


def delete_vm_instance(
    name: str,
    zone: str,
    project_id: Optional[str] = None,
) -> str:
    """Delete a VM instance. This permanently removes the instance and its boot disk if auto-delete is set.

    Args:
        name: The VM instance name to delete.
        zone: GCP zone where the instance is located (e.g. us-central1-a).
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message for the delete operation.
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        operation = client.delete(
            project=project,
            zone=zone,
            instance=name,
        )
        return (
            f"Delete request submitted for VM '{name}' in zone {zone}. "
            f"Operation: {getattr(operation, 'name', 'N/A')}. "
            "The instance will be removed once the operation completes."
        )
    except Exception as e:
        return f"Failed to delete VM instance: {e}"


def start_vm_instance(
    name: str,
    zone: str,
    project_id: Optional[str] = None,
) -> str:
    """Start a stopped VM instance.

    Args:
        name: The VM instance name to start.
        zone: GCP zone where the instance is located (e.g. us-central1-a).
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message for the start operation.
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        operation = client.start(
            project=project,
            zone=zone,
            instance=name,
        )
        return (
            f"Start request submitted for VM '{name}' in zone {zone}. "
            f"Operation: {getattr(operation, 'name', 'N/A')}. "
            "The instance will transition to RUNNING shortly."
        )
    except Exception as e:
        return f"Failed to start VM instance: {e}"


def stop_vm_instance(
    name: str,
    zone: str,
    project_id: Optional[str] = None,
) -> str:
    """Stop a running VM instance. The instance can be started again later.

    Args:
        name: The VM instance name to stop.
        zone: GCP zone where the instance is located (e.g. us-central1-a).
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message for the stop operation.
    """
    try:
        client, default_project = _get_client()
        project = project_id or default_project
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        operation = client.stop(
            project=project,
            zone=zone,
            instance=name,
        )
        return (
            f"Stop request submitted for VM '{name}' in zone {zone}. "
            f"Operation: {getattr(operation, 'name', 'N/A')}. "
            "The instance will transition to TERMINATED (stopped) shortly."
        )
    except Exception as e:
        return f"Failed to stop VM instance: {e}"
