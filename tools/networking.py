"""Networking tools for VPC networks, firewall rules, and subnets.

These functions are designed to be used as ADK agent tools. They use type hints
and docstrings so the LLM can understand when and how to call them.
"""

from typing import Optional

from google.cloud import compute_v1
from google.cloud.compute_v1.types import Allowed, Denied, Firewall

from ..config.gcp_config import get_gcp_config, GCPConfigError


def _get_credentials_and_project(project_override: Optional[str] = None) -> tuple[str]:
    """Get credentials and project from GCP config."""
    config = get_gcp_config()
    project = project_override or config.get_project_id()
    return config.get_credentials(), project


def list_vpc_networks(project_id: Optional[str] = None) -> str:
    """List all VPC networks in the project.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Summary of VPC networks (name, description, auto-create mode, routing config).
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        client = compute_v1.NetworksClient(credentials=creds)
        networks = list(client.list(project=project))
        if not networks:
            return f"No VPC networks found in project {project}."

        lines = []
        for n in networks:
            auto = getattr(n, "auto_create_subnetworks", None)
            desc = (n.description or "N/A")[:50]
            lines.append(f"- {n.name} | auto_create_subnetworks: {auto} | description: {desc}")
        return "VPC networks:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list VPC networks: {e}"


def get_network_info(network_name: str, project_id: Optional[str] = None) -> str:
    """Get detailed information about a specific VPC network.

    Args:
        network_name: Name of the VPC network.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Network details (name, description, subnets, routing mode, etc.).
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        client = compute_v1.NetworksClient(credentials=creds)
        network = client.get(project=project, network=network_name)
        parts = [
            f"name: {network.name}",
            f"description: {network.description or 'N/A'}",
            f"auto_create_subnetworks: {getattr(network, 'auto_create_subnetworks', 'N/A')}",
            f"routing_config: {getattr(network, 'routing_config', None)}",
            f"self_link: {network.self_link}",
        ]
        if getattr(network, "subnetworks", None):
            parts.append(f"subnetworks: {list(network.subnetworks)}")
        return "Network info:\n" + "\n".join(parts)
    except Exception as e:
        return f"Failed to get network info: {e}"


def list_firewall_rules(project_id: Optional[str] = None) -> str:
    """List all firewall rules in the project.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Summary of firewall rules (name, network, direction, allowed/denied, priority).
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        client = compute_v1.FirewallsClient(credentials=creds)
        rules = list(client.list(project=project))
        if not rules:
            return f"No firewall rules found in project {project}."

        lines = []
        for r in rules:
            net = r.network.split("/")[-1] if r.network else "N/A"
            _proto = lambda x: getattr(x, "i_p_protocol", None) or getattr(x, "I_p_protocol", "")
            allowed = str([f"{_proto(a)}:{a.ports}" for a in (r.allowed or [])]) if r.allowed else "[]"
            denied = str([f"{_proto(d)}:{d.ports}" for d in (r.denied or [])]) if r.denied else "[]"
            lines.append(f"- {r.name} | network: {net} | allowed: {allowed} | denied: {denied} | priority: {r.priority}")
        return "Firewall rules:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list firewall rules: {e}"


def create_firewall_rule(
    name: str,
    network: str,
    allowed: Optional[list[dict]] = None,
    denied: Optional[list[dict]] = None,
    source_ranges: Optional[list[str]] = None,
    target_tags: Optional[list[str]] = None,
    priority: int = 1000,
    description: str = "",
    project_id: Optional[str] = None,
) -> str:
    """Create a firewall rule for a VPC network. Provide either allowed or denied (or both).

    Args:
        name: Unique name for the firewall rule.
        network: VPC network name (e.g. default).
        allowed: List of allowed traffic, e.g. [{"IPProtocol": "tcp", "ports": ["22"]}, {"IPProtocol": "icmp"}].
        denied: List of denied traffic, same format as allowed.
        source_ranges: CIDR blocks for source (e.g. ["0.0.0.0/0"]). Default ["0.0.0.0/0"] if not set.
        target_tags: Instance tags this rule applies to (optional).
        priority: Rule priority 0–65535; lower is higher priority. Default 1000.
        description: Optional description.
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Status message for the create operation.
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    if not allowed and not denied:
        return "Provide at least one of allowed or denied."

    network_url = f"projects/{project}/global/networks/{network}"
    source_ranges = source_ranges or ["0.0.0.0/0"]

    allowed_list = None
    if allowed:
        allowed_list = []
        for a in allowed:
            proto = a.get("IPProtocol", "tcp")
            ports = a.get("ports") or []
            allowed_list.append(Allowed(I_p_protocol=proto, ports=ports))

    denied_list = None
    if denied:
        denied_list = []
        for d in denied:
            proto = d.get("IPProtocol", "tcp")
            ports = d.get("ports") or []
            denied_list.append(Denied(I_p_protocol=proto, ports=ports))

    firewall = Firewall(
        name=name,
        network=network_url,
        allowed=allowed_list,
        denied=denied_list,
        source_ranges=source_ranges,
        target_tags=target_tags or [],
        priority=priority,
        description=description or None,
    )

    try:
        client = compute_v1.FirewallsClient(credentials=creds)
        op = client.insert(project=project, firewall_resource=firewall)
        return f"Firewall rule '{name}' creation started. Operation: {getattr(op, 'name', 'N/A')}."
    except Exception as e:
        return f"Failed to create firewall rule: {e}"


def list_subnets(project_id: Optional[str] = None, region: Optional[str] = None) -> str:
    """List subnets in the project. If region is set, list only that region; otherwise list all.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.
        region: Optional region (e.g. us-central1). If omitted, subnets from all regions are listed.

    Returns:
        Summary of subnets (name, region, network, ip_cidr_range).
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        client = compute_v1.SubnetworksClient(credentials=creds)
        if region:
            items = list(client.list(project=project, region=region))
        else:
            items = []
            for scope, resp in client.aggregated_list(project=project):
                if getattr(resp, "subnetworks", None):
                    items.extend(resp.subnetworks)

        if not items:
            scope = f"region {region}" if region else "project"
            return f"No subnets found in {scope}."

        lines = []
        for s in items:
            net = s.network.split("/")[-1] if s.network else "N/A"
            reg = s.region.split("/")[-1] if getattr(s, "region", None) else "N/A"
            lines.append(f"- {s.name} | region: {reg} | network: {net} | ip_cidr_range: {s.ip_cidr_range}")
        return "Subnets:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list subnets: {e}"
