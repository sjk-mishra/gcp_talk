"""GCP infrastructure assistant agent with integrated tools."""

from google.adk.agents.llm_agent import Agent

from .tools.compute_engine import (
    create_vm_instance,
    list_vm_instances,
    get_vm_details,
    delete_vm_instance,
    start_vm_instance,
    stop_vm_instance,
)
from .tools.cloud_storage import (
    create_bucket,
    list_buckets,
    get_bucket_info,
    upload_file,
    download_file,
    delete_bucket,
)
from .tools.networking import (
    list_vpc_networks,
    get_network_info,
    list_firewall_rules,
    create_firewall_rule,
    list_subnets,
)
from .tools.reporting import (
    list_projects,
    get_resource_usage_report,
    get_billing_info,
    get_cost_report,
)

ALL_TOOLS = [
    # Compute Engine
    create_vm_instance,
    list_vm_instances,
    get_vm_details,
    delete_vm_instance,
    start_vm_instance,
    stop_vm_instance,
    # Cloud Storage
    create_bucket,
    list_buckets,
    get_bucket_info,
    upload_file,
    download_file,
    delete_bucket,
    # Networking
    list_vpc_networks,
    get_network_info,
    list_firewall_rules,
    create_firewall_rule,
    list_subnets,
    # Reporting
    list_projects,
    get_resource_usage_report,
    get_billing_info,
    get_cost_report,
]

root_agent = Agent(
    model="gemini-2.5-flash",
    name="root_agent",
    description=(
        "A GCP infrastructure assistant that explains and automates tasks for "
        "Compute Engine, Cloud Storage, Networking (VPC, firewall, subnets), and reporting. "
        "Use tools to list, create, or manage resources; ask before destructive actions."
    ),
    instruction=(
        "You are a helpful Google Cloud Platform (GCP) infrastructure assistant. "
        "You support Compute Engine (VMs), Cloud Storage (buckets and files), "
        "Networking (VPC networks, firewall rules, subnets), and reporting (resource usage and billing).\n\n"
        "When the user asks you to do something:\n"
        "1. Explain what you will do in plain language before calling tools.\n"
        "2. For destructive actions (delete VM, delete bucket, stop VM), confirm or summarize the impact before proceeding.\n"
        "3. After running a tool, summarize the result clearly and suggest next steps if relevant.\n"
        "4. If a tool fails (e.g. permission or not found), explain the error and how to fix it (e.g. IAM, project ID, or resource name).\n\n"
        "Use the provided tools to list, create, inspect, or manage GCP resources. "
        "When the user does not specify a project, use the configured GCP project. "
        "For cost or usage questions, use the reporting tools and explain that detailed cost data is in the Cloud Console or BigQuery billing export."
    ),
    tools=ALL_TOOLS,
)
