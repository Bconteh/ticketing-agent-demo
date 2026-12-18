# Copyright (c) Microsoft. All rights reserved.

import os
from dataclasses import dataclass
from typing import Optional
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
import logging

logger = logging.getLogger(__name__)


@dataclass
class AzureConfig:
    """Azure configuration from environment variables and Key Vault."""
    
    # Foundry configuration
    foundry_project_endpoint: str
    model_deployment_name: str
    
    # PostgreSQL configuration
    postgres_host: str
    postgres_port: int
    postgres_database: str
    postgres_user: str
    postgres_password: str
    
    # Application Insights
    instrumentation_key: str
    
    # System limits
    max_plan_steps: int = 5
    max_retries_per_step: int = 2
    max_run_duration_seconds: int = 600  # 10 minutes
    
    @classmethod
    def from_environment(cls) -> "AzureConfig":
        """Load configuration from environment variables and Key Vault."""
        # Get Key Vault URL
        keyvault_url = os.getenv("AZURE_KEYVAULT_URL")
        if not keyvault_url:
            raise ValueError("AZURE_KEYVAULT_URL environment variable required")
        
        # Initialize Key Vault client
        credential = DefaultAzureCredential()
        kv_client = SecretClient(vault_url=keyvault_url, credential=credential)
        
        try:
            # Get secrets from Key Vault
            postgres_password = kv_client.get_secret("postgres-password").value
            instrumentation_key = kv_client.get_secret("app-insights-key").value
        except Exception as e:
            logger.warning(f"Failed to load secrets from Key Vault: {e}")
            postgres_password = os.getenv("POSTGRES_PASSWORD", "")
            instrumentation_key = os.getenv("APPINSIGHTS_INSTRUMENTATIONKEY", "")
        
        # Build connection string
        return cls(
            foundry_project_endpoint=os.getenv(
                "FOUNDRY_PROJECT_ENDPOINT",
                os.getenv("AZURE_AI_PROJECT_ENDPOINT", "")
            ),
            model_deployment_name=os.getenv(
                "AZURE_AI_MODEL_DEPLOYMENT_NAME",
                os.getenv("FOUNDRY_MODEL_NAME", "gpt-4")
            ),
            postgres_host=os.getenv("POSTGRES_HOST", "localhost"),
            postgres_port=int(os.getenv("POSTGRES_PORT", "5432")),
            postgres_database=os.getenv("POSTGRES_DATABASE", "ticketing_agent"),
            postgres_user=os.getenv("POSTGRES_USER", "postgres"),
            postgres_password=postgres_password,
            instrumentation_key=instrumentation_key,
            max_plan_steps=int(os.getenv("MAX_PLAN_STEPS", "5")),
            max_retries_per_step=int(os.getenv("MAX_RETRIES_PER_STEP", "2")),
            max_run_duration_seconds=int(os.getenv("MAX_RUN_DURATION_SECONDS", "600")),
        )
    
    def get_postgres_url(self) -> str:
        """Get PostgreSQL connection URL."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}@"
            f"{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"
        )


class LimitsConfig:
    """System limits and constraints."""
    MAX_PLAN_STEPS = 5
    MAX_RETRIES_PER_STEP = 2
    MAX_RUN_DURATION_SECONDS = 600
    STEP_TIMEOUT_SECONDS = 120
