"""Reporting tools for resource usage and cost/billing analysis.

These functions are designed to be used as ADK agent tools. They use type hints
and docstrings so the LLM can understand when and how to call them.
"""

from typing import Optional

from google.cloud import compute_v1, storage
from google.cloud import resourcemanager_v3
from google.cloud.billing_v1.services.cloud_billing import CloudBillingClient
from google.cloud.billing_v1.types import GetProjectBillingInfoRequest

from ..config.gcp_config import get_gcp_config, GCPConfigError


def _get_credentials_and_project(project_override: Optional[str] = None) -> tuple:
    """Get credentials and project from GCP config."""
    config = get_gcp_config()
    creds = config.get_credentials()
    project = project_override or config.get_project_id()
    return creds, project


def list_projects(project_id: Optional[str] = None) -> str:
    """List GCP projects (for which the credentials have access). Uses search_projects for broad visibility.

    Args:
        project_id: If set, only describe this project; otherwise list all accessible projects.

    Returns:
        Summary of projects (project_id, name, state).
    """
    try:
        creds, default_project = _get_credentials_and_project(None)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        client = resourcemanager_v3.ProjectsClient(credentials=creds)
        if project_id:
            project = client.get_project(name=f"projects/{project_id}")
            return (
                f"Project: {project.project_id} | display_name: {project.display_name} | "
                f"state: {project.state.name}"
            )
        projects = list(client.search_projects())
        if not projects:
            return "No projects found or no permission to list projects."

        lines = []
        for p in projects:
            lines.append(f"- {p.project_id} | name: {p.display_name or 'N/A'} | state: {p.state.name}")
        return "Projects:\n" + "\n".join(lines)
    except Exception as e:
        return f"Failed to list projects: {e}"


def get_resource_usage_report(project_id: Optional[str] = None) -> str:
    """Generate a report of resource usage: VM instances and Cloud Storage buckets in the project.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Summary of VM counts by zone, bucket count, and brief resource inventory.
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    report = [f"Resource usage report for project: {project}", ""]

    try:
        # VM instances (all zones)
        inst_client = compute_v1.InstancesClient(credentials=creds)
        instances = []
        for scope, resp in inst_client.aggregated_list(project=project):
            if getattr(resp, "instances", None):
                instances.extend(resp.instances)
        report.append(f"VM instances: {len(instances)} total")
        if instances:
            by_zone = {}
            for i in instances:
                z = (i.zone or "").split("/")[-1] or "unknown"
                by_zone[z] = by_zone.get(z, 0) + 1
            for z, count in sorted(by_zone.items()):
                report.append(f"  - {z}: {count}")
            report.append("  Names: " + ", ".join(i.name for i in instances[:20]))
            if len(instances) > 20:
                report.append(f"  ... and {len(instances) - 20} more")
        report.append("")

        # Buckets
        storage_client = storage.Client(project=project, credentials=creds)
        buckets = list(storage_client.list_buckets())
        report.append(f"Cloud Storage buckets: {len(buckets)} total")
        if buckets:
            report.append("  Names: " + ", ".join(b.name for b in buckets[:20]))
            if len(buckets) > 20:
                report.append(f"  ... and {len(buckets) - 20} more")
        report.append("")

        # VPC networks
        net_client = compute_v1.NetworksClient(credentials=creds)
        networks = list(net_client.list(project=project))
        report.append(f"VPC networks: {len(networks)} total")
        if networks:
            report.append("  Names: " + ", ".join(n.name for n in networks))

        return "\n".join(report)
    except Exception as e:
        return f"Failed to generate resource report: {e}"


def get_billing_info(project_id: Optional[str] = None) -> str:
    """Get billing information for the project (billing account link and whether billing is enabled).

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Billing account name and billing enabled status.
    """
    try:
        _, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    try:
        creds, _ = _get_credentials_and_project(project_id)
        client = CloudBillingClient(credentials=creds)
        req = GetProjectBillingInfoRequest(name=f"projects/{project}")
        info = client.get_project_billing_info(request=req)
        if not info.billing_enabled:
            return (
                f"Project {project}: billing is not enabled. "
                "No billing account linked. Enable billing in the Cloud Console to use billable services."
            )
        return (
            f"Project {project}: billing enabled. "
            f"Billing account: {info.billing_account_name or 'N/A'}. "
            "For detailed cost data, use the Cloud Console Billing reports or export billing data to BigQuery."
        )
    except Exception as e:
        return f"Failed to get billing info: {e}"


def get_cost_report(project_id: Optional[str] = None) -> str:
    """Generate a cost-oriented report: billing status and guidance. Actual cost data is not available via API; use Console or BigQuery export.

    Args:
        project_id: GCP project ID. If not set, uses the configured project.

    Returns:
        Billing status, resource summary, and instructions for viewing detailed costs.
    """
    try:
        creds, project = _get_credentials_and_project(project_id)
    except GCPConfigError as e:
        return f"Configuration error: {e}"

    parts = [
        "Cost report (project: " + project + ")",
        "",
        get_billing_info(project),
        "",
        "Resource summary (affects cost):",
    ]

    try:
        inst_client = compute_v1.InstancesClient(credentials=creds)
        instances = []
        for scope, resp in inst_client.aggregated_list(project=project):
            if getattr(resp, "instances", None):
                instances.extend(resp.instances)
        parts.append(f"- VM instances: {len(instances)} (running/stopped instances incur cost)")
        storage_client = storage.Client(project=project, credentials=creds)
        buckets = list(storage_client.list_buckets())
        parts.append(f"- Cloud Storage buckets: {len(buckets)} (storage and egress incur cost)")
    except Exception as e:
        parts.append(f"- Could not list resources: {e}")

    parts.extend([
        "",
        "To view actual costs: use the Google Cloud Console Billing section, or export billing data to BigQuery and query it for project/service-level costs.",
    ])
    return "\n".join(parts)
