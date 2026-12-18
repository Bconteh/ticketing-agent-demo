# Terraform State Configuration
# Supports both local development (default) and remote team state management

# ==============================================================================
# Backend Configuration
# ==============================================================================

# For LOCAL DEVELOPMENT: Use local state file (default)
# - No setup required
# - State stored in terraform.tfstate (add to .gitignore)
# - Run: terraform init
#
# For TEAM/CI-CD: Use Azure Storage Account backend
# 1. Create storage account: bash infra/scripts/init.sh
# 2. Run: terraform init -backend-config="key=terraform.tfstate" \
#                       -backend-config="container_name=tfstate" \
#                       -backend-config="storage_account_name=<account-name>" \
#                       -backend-config="resource_group_name=<resource-group-name>"
#
# To SWITCH backends (local <-> remote):
# - Local: terraform init (uses terraform.tfstate)
# - Remote: terraform init -migrate-state (prompts to migrate)

terraform {
  # LOCAL BACKEND (default for development)
  # - Zero setup required
  # - State stored in terraform.tfstate in current directory
  # - Run: terraform init
  #
  # To switch to REMOTE backend (team/production):
  # 1. Comment out the local backend block below
  # 2. Uncomment the azurerm backend block below
  # 3. Create storage account: bash ../scripts/init.sh dev
  # 4. Run: terraform init -backend-config=... (with Azure details)
  #
  # To migrate state from local to remote:
  # terraform init -migrate-state (then answer "yes")

  backend "local" {
    # Local backend stores state in terraform.tfstate
    # No configuration needed for local development
    path = "terraform.tfstate"
  }

  # Uncomment below for remote state (team/CI-CD environments)
  # Then comment out the "local" backend block above
  #
  # backend "azurerm" {
  #   # Provide these via -backend-config flags during init:
  #   # terraform init -backend-config="key=terraform.tfstate" \
  #   #                -backend-config="container_name=tfstate" \
  #   #                -backend-config="storage_account_name=<name>" \
  #   #                -backend-config="resource_group_name=rg-terraform-state"
  #   #
  #   # Or set via environment variables:
  #   # - ARM_SUBSCRIPTION_ID
  #   # - ARM_TENANT_ID
  #   # - ARM_CLIENT_ID
  #   # - ARM_CLIENT_SECRET (or use managed identity)
  # }
}


# ==============================================================================
# Local State Backend (Default for Development)
# ==============================================================================

# Used when you run: terraform init (without -backend-config flags)
#
# Features:
# - Zero setup: Just run terraform init
# - No authentication needed
# - State stored locally in terraform.tfstate (DO NOT COMMIT)
# - File-based locking (not reliable across networks)
# - Suitable for: Local development, testing, single developer
#
# To use locally:
# 1. Run: terraform init
# 2. Edit terraform.tfvars with your Azure details
# 3. Run: terraform plan
#
# WARNING: Do not share terraform.tfstate (contains secrets)
# Add to .gitignore: *.tfstate, *.tfstate.backup, .terraform/

# ==============================================================================
# Remote State Backend (Azure Storage Account)
# ==============================================================================

# Used when you run: terraform init -backend-config=... flags
#
# Features:
# - Team collaboration: Shared state across developers
# - State locking: Prevents concurrent modifications
# - Versioning: Automatic backup of state history
# - Encryption: At rest (AES-256) + in transit (TLS 1.2+)
# - Geo-replication: Automatic disaster recovery
# - Suitable for: Staging, production, team environments
#
# To use remote state:
# 1. Create storage account: bash infra/scripts/init.sh dev
# 2. Get storage account name: az storage account list --query "[].name"
# 3. Run: terraform init -backend-config="key=terraform.tfstate" \
#                       -backend-config="container_name=tfstate" \
#                       -backend-config="storage_account_name=<name>" \
#                       -backend-config="resource_group_name=rg-terraform-state"
# 4. Answer "yes" when asked to migrate existing state
#
# Environment variables alternative (instead of -backend-config flags):
# - ARM_SUBSCRIPTION_ID
# - ARM_TENANT_ID
# - ARM_CLIENT_ID
# - ARM_CLIENT_SECRET (for service principal)
# Or use managed identity if running in Azure

# ==============================================================================
# Backend State Locking
# ==============================================================================

# Azure Storage Account automatically handles state locking
# - Prevents concurrent modifications
# - Ensures only one person/process can apply at a time
# - Lock files stored in blob storage

# If lock hangs:
# 1. Check who has the lock: terraform state list
# 2. Force unlock (dangerous): terraform force-unlock <lock-id>
# 3. Never force unlock without confirming no one else is applying

# ==============================================================================
# Backend State Backup and Recovery
# ==============================================================================

# Azure Storage Account features:
# 1. Versioning: Keeps previous versions of state file
#    - Recover previous state: terraform state pull -v <version>
# 2. Soft delete: Protects against accidental deletion
#    - Retention: 7 days (configurable)
# 3. Geo-redundant replication: Automatic backup to secondary region
#    - RPO: < 1 hour
#    - RTO: < 1 hour

# To restore from backup:
# 1. Download previous version: az storage blob version list --account-name <account>
# 2. Restore: az storage blob copy start --source-uri <old-version-uri>
# 3. Run: terraform state pull > terraform.tfstate.backup
# 4. Verify changes before applying

# ==============================================================================
# State File Security
# ==============================================================================

# Terraform state file contains:
# - All resource IDs and configurations
# - Database passwords (not recommended, use Key Vault instead)
# - API keys (not recommended, use Key Vault instead)
# - Personal data (if stored in resources)

# Protection measures:
# 1. Encryption at rest: AES-256 (Azure Storage Account)
# 2. Encryption in transit: TLS 1.2+ (HTTPS only)
# 3. Access control: RBAC (only allow specific users/roles)
# 4. Audit logging: Track who accessed state file
# 5. Network isolation: Private endpoint (no public internet)
# 6. Local state: Keep terraform.tfstate in .gitignore (never commit)

# ==============================================================================
# Backend State Access Control
# ==============================================================================

# Only these roles can access state file:
# - Owner: Full control
# - Contributor: Can read and modify
# - Storage Blob Data Contributor: Can read and modify
# - Storage Blob Data Reader: Can read only (for auditing)

# Everyone else: Denied

# To grant access:
# az role assignment create --role "Storage Blob Data Contributor" \
#   --assignee <user-or-group-id> \
#   --scope /subscriptions/<subscription-id>/resourceGroups/<rg>/providers/Microsoft.Storage/storageAccounts/<account>

# ==============================================================================
# Backend State Disaster Recovery
# ==============================================================================

# Scenario: Storage account deleted or corrupted
# Recovery: Restore from geo-redundant backup
# 1. Region fails: Azure automatically uses secondary region
# 2. Data loss: Restore from soft delete (7 days)
# 3. Accidental deletion: Restore from version history

# Prevention:
# 1. Enable versioning: az storage account blob-service-properties update --enable-versioning
# 2. Enable soft delete: az storage account blob-service-properties update --enable-delete-retention
# 3. Enable geo-replication: Set account_replication_type = "GRS" or "GZRS"

# ==============================================================================
# Backend State Migration
# ==============================================================================

# To migrate from local to remote state:
# 1. Create backend storage account: bash infra/scripts/init.sh
# 2. Run: terraform init -backend-config=... (with Azure details)
# 3. Answer "yes" when asked to migrate existing state
# 4. Terraform automatically uploads terraform.tfstate to Azure Storage
# 5. Verify: terraform state pull
# 6. Keep local backup: cp terraform.tfstate terraform.tfstate.local.backup
# 7. Remove local file: rm terraform.tfstate (optional, Terraform won't use it)

# To migrate between accounts:
# 1. terraform state pull > terraform.tfstate
# 2. Update backend config
# 3. terraform init -migrate-state
# 4. Verify changes: terraform plan (should be no changes)

# ==============================================================================
# Manual State Management (if needed)
# ==============================================================================

# View current state:
#   terraform state list
#   terraform state show <resource-name>
#   terraform state pull

# Modify state (dangerous, only if needed):
#   terraform state mv <old-name> <new-name>  # Rename resource
#   terraform state rm <resource-name>         # Remove from state (keep in cloud)
#   terraform import <resource-name> <id>      # Import existing resource

# Always backup before modifying:
#   terraform state pull > terraform.tfstate.backup

# ==============================================================================
# Backend Configuration for Different Environments
# ==============================================================================

# Development environment (local state OK):
# - Backend: Local file (terraform.tfstate)
# - Locking: File-based (unreliable over network)
# - Setup: Just run "terraform init"
# - Backup: Git commits to private repository
# - Use case: Individual developer testing

# Staging/Production environment (remote state required):
# - Backend: Azure Storage Account (team/CI-CD)
# - Locking: Blob storage (reliable)
# - Backup: Versioning + geo-replication
# - Access: RBAC + managed identity
# - Encryption: At rest (AES-256) + in transit (TLS 1.2+)
# - Use case: Multiple developers, automated deployments

# ==============================================================================
# Quick Start
# ==============================================================================

# Local Development (no setup needed):
#   cd infra/terraform
#   terraform init
#   Edit terraform.tfvars
#   terraform plan
#
# Team/Remote State:
#   cd infra/terraform
#   bash ../scripts/init.sh dev  # Creates storage account
#   terraform init -backend-config="key=terraform.tfstate" \
#                  -backend-config="container_name=tfstate" \
#                  -backend-config="storage_account_name=stterraformstate<randomsuffix>" \
#                  -backend-config="resource_group_name=rg-terraform-state"
#   Edit terraform.tfvars
#   terraform plan

# ==============================================================================
# Notes
# ==============================================================================

# This file configures where Terraform stores state.
# It supports BOTH local development (default) and remote team state management.
#
# For local development: Just run "terraform init" (no setup needed)
# For remote state: First run "bash infra/scripts/init.sh", then terraform init -backend-config=...
#
# More information:
# - https://www.terraform.io/docs/backends/types/azurerm
# - https://www.terraform.io/docs/backends/local
# - https://learn.microsoft.com/en-us/azure/developer/terraform/state-overview
