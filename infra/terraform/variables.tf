# Input variables for infrastructure

variable "subscription_id" {
  description = "Azure subscription ID"
  type        = string
  sensitive   = true
}

# ==============================================================================
# Service Principal Authentication (for Terraform provisioning)
# ==============================================================================

variable "terraform_service_principal_client_id" {
  description = "Service principal client ID for Terraform provisioning (optional, can use env var ARM_CLIENT_ID)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "terraform_service_principal_client_secret" {
  description = "Service principal client secret for Terraform provisioning (optional, can use env var ARM_CLIENT_SECRET)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "terraform_tenant_id" {
  description = "Azure AD tenant ID for Terraform (optional, can use env var ARM_TENANT_ID)"
  type        = string
  default     = ""
  sensitive   = true
}

# ==============================================================================
# Service Principal for Agent (PostgreSQL access)
# ==============================================================================

variable "agent_service_principal_enabled" {
  description = "Use service principal for agent PostgreSQL authentication instead of managed identity"
  type        = bool
  default     = false
}

variable "agent_service_principal_client_id" {
  description = "Service principal client ID for agent (if agent_service_principal_enabled = true)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "agent_service_principal_client_secret" {
  description = "Service principal client secret for agent (if agent_service_principal_enabled = true)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "resource_group" {
  description = "Azure resource group name"
  type        = string
  default     = "rg-ticketing-agent"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus2"

  validation {
    condition     = contains(["eastus", "eastus2", "westus", "westus2", "northeurope", "westeurope"], var.location)
    error_message = "Location must be a valid Azure region."
  }
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, staging, or prod."
  }
}

variable "agent_name" {
  description = "Name of the hosted agent"
  type        = string
  default     = "ticketing-agent"
}

# PostgreSQL Configuration
variable "postgres_version" {
  description = "PostgreSQL server version"
  type        = string
  default     = "14"
}

variable "postgres_sku" {
  description = "PostgreSQL SKU (B_Standard for dev, D_Standard for prod)"
  type        = string
  default     = "B_Standard_B1ms"
}

variable "postgres_storage_mb" {
  description = "PostgreSQL storage in MB"
  type        = number
  default     = 32768 # 32GB

  validation {
    condition     = var.postgres_storage_mb >= 32768 && var.postgres_storage_mb <= 1048576
    error_message = "Storage must be between 32GB and 1TB."
  }
}

variable "postgres_admin_username" {
  description = "PostgreSQL admin username"
  type        = string
  default     = "pgadmin"
  sensitive   = true
}

variable "postgres_admin_password" {
  description = "PostgreSQL admin password (auto-generated if not provided)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "postgres_database_name" {
  description = "Default database name"
  type        = string
  default     = "ticketing_db"
}

# Key Vault Configuration
variable "keyvault_purge_on_delete" {
  description = "Enable purge protection on Key Vault (false for prod)"
  type        = bool
  default     = false # Recommended to be false in production
}

variable "keyvault_sku" {
  description = "Key Vault SKU"
  type        = string
  default     = "standard"

  validation {
    condition     = contains(["standard", "premium"], var.keyvault_sku)
    error_message = "SKU must be standard or premium."
  }
}

# Application Insights
variable "app_insights_retention_days" {
  description = "Application Insights data retention in days"
  type        = number
  default     = 30

  validation {
    condition     = contains([30, 60, 90, 120, 180, 270, 365, 550, 730], var.app_insights_retention_days)
    error_message = "Retention must be 30, 60, 90, 120, 180, 270, 365, 550, or 730 days."
  }
}

variable "log_retention_days" {
  description = "Log Analytics workspace data retention in days"
  type        = number
  default     = 30

  validation {
    condition     = var.log_retention_days >= 30 && var.log_retention_days <= 730
    error_message = "Retention must be between 30 and 730 days."
  }
}

# Network Configuration
variable "vnet_address_space" {
  description = "Virtual network address space"
  type        = list(string)
  default     = ["10.0.0.0/16"]
}

variable "database_subnet_prefix" {
  description = "Database subnet address prefix"
  type        = string
  default     = "10.0.1.0/24"
}

variable "agent_subnet_prefix" {
  description = "Agent subnet address prefix"
  type        = string
  default     = "10.0.2.0/24"
}

# Tags for all resources
variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Project     = "ticketing-agent"
    ManagedBy   = "terraform"
    CreatedDate = ""
  }
}

# Authentication & Authorization
variable "enable_azure_ad_auth" {
  description = "Enable Azure AD authentication"
  type        = bool
  default     = true
}

variable "admin_object_ids" {
  description = "Azure AD object IDs of admins (must be Users or Groups, NOT service principals)"
  type        = list(string)
  default     = []

  validation {
    condition     = length(var.admin_object_ids) == 0 || length(var.admin_object_ids) > 0
    error_message = "admin_object_ids should contain User or Group object IDs from Azure AD. Get your user ID: az ad signed-in-user show --query id -o tsv"
  }
}

variable "enable_admin_keyvault_access" {
  description = "Enable admin role assignments to Key Vault and PostgreSQL (disable if admin_object_ids contains service principals)"
  type        = bool
  default     = true
}

variable "enable_row_level_security" {
  description = "Enable row-level security for user data isolation"
  type        = bool
  default     = true
}

# Security
variable "enforce_ssl" {
  description = "Enforce SSL/TLS for PostgreSQL connections"
  type        = bool
  default     = true
}

variable "enable_private_endpoint" {
  description = "Use private endpoint for PostgreSQL"
  type        = bool
  default     = true
}

variable "enable_audit_logging" {
  description = "Enable audit logging for all operations"
  type        = bool
  default     = true
}

# Backup & Disaster Recovery
variable "backup_retention_days" {
  description = "Database backup retention in days"
  type        = number
  default     = 7

  validation {
    condition     = var.backup_retention_days >= 7 && var.backup_retention_days <= 35
    error_message = "Backup retention must be between 7 and 35 days."
  }
}

variable "geo_redundant_backup" {
  description = "Enable geo-redundant backups"
  type        = bool
  default     = true
}

# ==============================================================================
# Local Development: Client IP for Key Vault Access
# ==============================================================================

variable "client_ip_address" {
  description = "Your client IP address for local development (allows Terraform to access Key Vault). Get it with: curl -s https://api.ipify.org"
  type        = string
  default     = ""
}
