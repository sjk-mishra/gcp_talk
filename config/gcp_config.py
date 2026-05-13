"""GCP Authentication and Configuration Module.

This module provides service account authentication and configuration
for Google Cloud Platform services.
"""

import os
import json
from pathlib import Path
from typing import Optional
from google.auth import load_credentials_from_file
from google.auth.exceptions import DefaultCredentialsError
from google.oauth2 import service_account
from pydantic import BaseModel, ConfigDict, Field, field_validator


class GCPConfigError(Exception):
    """Custom exception for GCP configuration errors."""
    pass


class GCPConfig(BaseModel):
    """GCP Configuration and Credentials Manager.

    Manages service account authentication and project configuration
    for GCP API clients.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    project_id: str = Field(..., description="GCP Project ID")
    credentials_path: Optional[str] = Field(None, description="Path to service account JSON key file")
    credentials: Optional[service_account.Credentials] = Field(None, description="Service account credentials")
    
    @field_validator('project_id')
    @classmethod
    def validate_project_id(cls, v: str) -> str:
        """Validate project ID is not empty."""
        if not v or not v.strip():
            raise ValueError("Project ID cannot be empty")
        return v.strip()
    
    def __init__(self, **data):
        """Initialize GCP configuration and load credentials."""
        super().__init__(**data)
        self._load_credentials()
    
    def _load_credentials(self) -> None:
        """Load service account credentials from JSON file.
        
        Raises:
            GCPConfigError: If credentials file is missing or invalid.
        """
        if not self.credentials_path:
            raise GCPConfigError(
                "Service account credentials path not provided. "
                "Set GCP_SERVICE_ACCOUNT_KEY_PATH environment variable or "
                "provide credentials_path parameter."
            )
        
        credentials_file = Path(self.credentials_path)
        
        if not credentials_file.exists():
            raise GCPConfigError(
                f"Service account credentials file not found: {self.credentials_path}. "
                "Please ensure the file exists and the path is correct."
            )
        
        if not credentials_file.is_file():
            raise GCPConfigError(
                f"Credentials path is not a file: {self.credentials_path}"
            )
        
        try:
            # Load credentials from JSON file
            creds, _ = load_credentials_from_file(
                str(credentials_file),
                scopes=[
                    'https://www.googleapis.com/auth/cloud-platform',
                    'https://www.googleapis.com/auth/compute',
                    'https://www.googleapis.com/auth/devstorage.full_control',
                    'https://www.googleapis.com/auth/bigquery',
                ]
            )

            # Verify credentials are service account credentials
            if not isinstance(creds, service_account.Credentials):
                raise GCPConfigError(
                    "Loaded credentials are not service account credentials. "
                    "Please provide a service account JSON key file."
                )
            self.credentials = creds

            # Extract project ID from credentials if not provided
            if not self.project_id and getattr(self.credentials, "project_id", None):
                self.project_id = str(self.credentials.project_id)

            # Validate project ID matches credentials
            if hasattr(self.credentials, "project_id") and self.credentials.project_id:
                if self.project_id != self.credentials.project_id:
                    raise GCPConfigError(
                        f"Project ID mismatch: config has '{self.project_id}' "
                        f"but credentials have '{self.credentials.project_id}'"
                    )
            
        except json.JSONDecodeError as e:
            raise GCPConfigError(
                f"Invalid JSON in credentials file: {self.credentials_path}. "
                f"Error: {str(e)}"
            )
        except DefaultCredentialsError as e:
            raise GCPConfigError(
                f"Failed to load credentials from file: {self.credentials_path}. "
                f"Error: {str(e)}"
            )
        except Exception as e:
            raise GCPConfigError(
                f"Unexpected error loading credentials: {str(e)}"
            )
    
    def get_credentials(self) -> service_account.Credentials:
        """Get service account credentials.
        
        Returns:
            Service account credentials object.
            
        Raises:
            GCPConfigError: If credentials are not loaded.
        """
        if not self.credentials:
            raise GCPConfigError("Credentials not loaded. Cannot retrieve credentials.")
        return self.credentials
    
    def get_project_id(self) -> str:
        """Get GCP project ID.
        
        Returns:
            Project ID string.
        """
        return self.project_id
    
    def refresh_credentials(self) -> None:
        """Refresh credentials if they have expired."""
        if self.credentials:
            self.credentials.refresh(None)
    
    def validate_credentials(self) -> bool:
        """Validate that credentials are valid and not expired.
        
        Returns:
            True if credentials are valid, False otherwise.
        """
        try:
            if not self.credentials:
                return False
            
            # Refresh if expired
            if self.credentials.expired:
                self.refresh_credentials()
            
            return True
        except Exception:
            return False


def get_gcp_config() -> GCPConfig:
    """Create GCP configuration from environment variables.
    
    Reads configuration from environment variables:
    - GCP_PROJECT_ID: GCP Project ID (required)
    - GCP_SERVICE_ACCOUNT_KEY_PATH: Path to service account JSON key file (required)
    
    Returns:
        GCPConfig instance with loaded credentials.
        
    Raises:
        GCPConfigError: If required environment variables are missing or invalid.
    """
    project_id = os.getenv('GCP_PROJECT_ID')
    credentials_path = os.getenv('GCP_SERVICE_ACCOUNT_KEY_PATH')
    
    if not project_id:
        raise GCPConfigError(
            "GCP_PROJECT_ID environment variable is required. "
            "Please set it in your .env file or environment."
        )
    
    if not credentials_path:
        raise GCPConfigError(
            "GCP_SERVICE_ACCOUNT_KEY_PATH environment variable is required. "
            "Please set it in your .env file or environment. "
            "Example: GCP_SERVICE_ACCOUNT_KEY_PATH=/path/to/service-account-key.json"
        )
    
    return GCPConfig(
        project_id=project_id,
        credentials_path=credentials_path
    )
