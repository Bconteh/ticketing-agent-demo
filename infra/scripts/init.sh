#!/bin/bash
# init.sh - Initialize Terraform backend and create storage account
# Usage: bash infra/scripts/init.sh [environment]

set -e

ENVIRONMENT="${1:-dev}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(dirname "$SCRIPT_DIR")"
TF_DIR="$INFRA_DIR/terraform"

# Source common functions
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

# ==============================================================================
# Variables
# ==============================================================================

# From terraform variables (or defaults)
REGION="eastus2"
RESOURCE_GROUP_NAME="rg-ticketing-agent-${ENVIRONMENT}"
STORAGE_ACCOUNT_NAME="tfstate${RANDOM}${RANDOM}"
CONTAINER_NAME="tfstate"
SUBSCRIPTION_ID=$(az account show --query id -o tsv)

log_info "Initializing Terraform backend for environment: $ENVIRONMENT"
log_info "Region: $REGION"
log_info "Storage Account: $STORAGE_ACCOUNT_NAME"

# ==============================================================================
# Create Resource Group (if not exists)
# ==============================================================================

log_step "Creating resource group..."
if az group exists --name "$RESOURCE_GROUP_NAME" --query value -o tsv | grep -q "true"; then
  log_info "Resource group $RESOURCE_GROUP_NAME already exists"
else
  az group create \
    --name "$RESOURCE_GROUP_NAME" \
    --location "$REGION" \
    --tags environment="$ENVIRONMENT" created-by="terraform-init" \
    || log_error "Failed to create resource group"
fi

# ==============================================================================
# Create Storage Account for Terraform State
# ==============================================================================

log_step "Creating storage account for Terraform state..."
az storage account create \
  --name "$STORAGE_ACCOUNT_NAME" \
  --resource-group "$RESOURCE_GROUP_NAME" \
  --location "$REGION" \
  --sku "Standard_LRS" \
  --kind "StorageV2" \
  --https-only true \
  --min-tls-version "TLS1_2" \
  --tags environment="$ENVIRONMENT" created-by="terraform-init" \
  || log_error "Failed to create storage account"

# ==============================================================================
# Create Blob Container
# ==============================================================================

log_step "Creating blob container for state files..."
az storage container create \
  --account-name "$STORAGE_ACCOUNT_NAME" \
  --name "$CONTAINER_NAME" \
  --public-access off \
  || log_error "Failed to create container"

# ==============================================================================
# Enable Versioning and Soft Delete
# ==============================================================================

log_step "Enabling versioning and soft delete for backup/recovery..."
az storage account blob-service-properties update \
  --account-name "$STORAGE_ACCOUNT_NAME" \
  --resource-group "$RESOURCE_GROUP_NAME" \
  --enable-versioning true \
  --enable-delete-retention true \
  --delete-retention-days 7 \
  || log_error "Failed to enable blob properties"

# ==============================================================================
# Get Storage Account Key
# ==============================================================================

log_step "Retrieving storage account credentials..."
STORAGE_KEY=$(az storage account keys list \
  --account-name "$STORAGE_ACCOUNT_NAME" \
  --resource-group "$RESOURCE_GROUP_NAME" \
  --query "[0].value" -o tsv)

# ==============================================================================
# Initialize Terraform Backend
# ==============================================================================

log_step "Initializing Terraform backend..."
cd "$TF_DIR" || log_error "Failed to change to terraform directory"

terraform init \
  -backend=true \
  -backend-config="resource_group_name=$RESOURCE_GROUP_NAME" \
  -backend-config="storage_account_name=$STORAGE_ACCOUNT_NAME" \
  -backend-config="container_name=$CONTAINER_NAME" \
  -backend-config="key=terraform.tfstate" \
  || log_error "Failed to initialize Terraform backend"

# ==============================================================================
# Display Configuration
# ==============================================================================

log_success "Backend initialization complete!"
log_info "Backend Configuration:"
log_info "  Subscription ID: $SUBSCRIPTION_ID"
log_info "  Resource Group: $RESOURCE_GROUP_NAME"
log_info "  Storage Account: $STORAGE_ACCOUNT_NAME"
log_info "  Container: $CONTAINER_NAME"
log_info ""
log_info "To use the backend in Terraform:"
log_info "  terraform init -backend-config=\"resource_group_name=$RESOURCE_GROUP_NAME\" \\"
log_info "                 -backend-config=\"storage_account_name=$STORAGE_ACCOUNT_NAME\" \\"
log_info "                 -backend-config=\"container_name=$CONTAINER_NAME\" \\"
log_info "                 -backend-config=\"key=terraform.tfstate\""
log_info ""
log_info "Or set environment variables:"
log_info "  export AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID"
log_info "  export TF_VAR_environment=$ENVIRONMENT"

# ==============================================================================
# Save Configuration to File
# ==============================================================================

CONFIG_FILE="$INFRA_DIR/.terraform.backend.env"
cat > "$CONFIG_FILE" << EOF
# Terraform Backend Configuration
# Source this file to load backend configuration into environment
export SUBSCRIPTION_ID="$SUBSCRIPTION_ID"
export RESOURCE_GROUP_NAME="$RESOURCE_GROUP_NAME"
export STORAGE_ACCOUNT_NAME="$STORAGE_ACCOUNT_NAME"
export CONTAINER_NAME="$CONTAINER_NAME"
export TERRAFORM_BACKEND_KEY="terraform.tfstate"
export ENVIRONMENT="$ENVIRONMENT"
EOF

log_success "Configuration saved to: $CONFIG_FILE"
log_info "Source it with: source $CONFIG_FILE"
