# Remote Terraform State Configuration
# Stores state in Azure Storage Account (more secure than local file)

# ==============================================================================
# Backend Configuration
# ==============================================================================

# To initialize with remote state:
# 1. Create storage account manually (or run init.sh)
# 2. Run: terraform init -backend-config="key=terraform.tfstate" \
#                       -backend-config="container_name=tfstate" \
#                       -backend-config="storage_account_name=<account-name>" \
#                       -backend-config="resource_group_name=<resource-group-name>"

terraform {
  backend "azurerm" {
    # These values should be provided via -backend-config flags during init
    # Or set via environment variables:
    # - ARM_SUBSCRIPTION_ID
    # - ARM_TENANT_ID
    # - ARM_CLIENT_ID
    # - ARM_CLIENT_SECRET (for service principal) or use managed identity

    # Can also hardcode for a specific backend, but not recommended
    # Sensitive information should not be in version control
  }
}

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
# 2. Run: terraform init -backend-config=...
# 3. Terraform automatically migrates: terraform state push
# 4. Verify: terraform state pull
# 5. Keep local backup: cp terraform.tfstate terraform.tfstate.local.backup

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
# - Backup: Git commits to private repository

# Staging/Production environment (remote state required):
# - Backend: Azure Storage Account
# - Locking: Blob storage (reliable)
# - Backup: Versioning + geo-replication
# - Access: RBAC + managed identity
# - Encryption: At rest (AES-256) + in transit (TLS 1.2+)

# ==============================================================================
# Notes
# ==============================================================================

# This file configures where Terraform stores state.
# It does NOT create the backend storage account; run infra/scripts/init.sh first.
#
# For more information:
# https://www.terraform.io/docs/backends/types/azurerm
# https://learn.microsoft.com/en-us/azure/developer/terraform/state-overview
