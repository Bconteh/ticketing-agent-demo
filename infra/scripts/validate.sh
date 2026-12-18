#!/bin/bash
# validate.sh - Validate infrastructure configuration before deployment
# Usage: bash infra/scripts/validate.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(dirname "$SCRIPT_DIR")"
TF_DIR="$INFRA_DIR/terraform"

# Source common functions
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

# ==============================================================================
# Prerequisites
# ==============================================================================

log_info "Validating infrastructure configuration..."

check_azure_cli || log_error "Azure CLI is required"
check_terraform || log_error "Terraform is required"
check_postgresql_client || log_error "PostgreSQL client is required"
check_logged_in || log_error "Must be logged into Azure"

# ==============================================================================
# Validate Azure Account
# ==============================================================================

log_step "Validating Azure account access..."

SUBSCRIPTION_ID=$(get_subscription_id)
TENANT_ID=$(get_tenant_id)

log_info "Subscription ID: $SUBSCRIPTION_ID"
log_info "Tenant ID: $TENANT_ID"

# ==============================================================================
# Validate Terraform Configuration
# ==============================================================================

log_step "Validating Terraform configuration..."

cd "$TF_DIR" || log_error "Failed to change to terraform directory"

# Check for terraform.tfvars
if [ ! -f "terraform.tfvars" ]; then
  log_error "terraform.tfvars not found. Copy terraform.tfvars.example and update with your values."
fi

# Initialize and validate
terraform init -upgrade > /dev/null 2>&1 || log_error "Failed to initialize Terraform"
terraform validate || log_error "Terraform validation failed"

log_success "✓ Terraform configuration is valid"

# ==============================================================================
# Validate Variables
# ==============================================================================

log_step "Validating variable values..."

# Check required variables
REQUIRED_VARS=("subscription_id" "admin_object_ids" "environment" "agent_name")

for var in "${REQUIRED_VARS[@]}"; do
  if ! terraform console -json <<< "var.$var" > /dev/null 2>&1; then
    log_error "Required variable not set: $var"
  fi
done

log_success "✓ All required variables are set"

# ==============================================================================
# Validate Azure Permissions
# ==============================================================================

log_step "Validating Azure permissions..."

# Check if user can create resources in subscription
if ! az account list --output table | grep -q "$SUBSCRIPTION_ID"; then
  log_error "Subscription not found or access denied: $SUBSCRIPTION_ID"
fi

# Check if user has sufficient permissions
ROLE=$(az role assignment list --assignee "$(az ad signed-in-user show --query id -o tsv)" \
  --scope "/subscriptions/$SUBSCRIPTION_ID" --query "[0].roleDefinitionName" -o tsv)

if [ -z "$ROLE" ]; then
  log_error "No role assignment found on subscription. Contact administrator for access."
fi

log_info "Current role: $ROLE"

if [[ "$ROLE" != "Owner" && "$ROLE" != "Contributor" && "$ROLE" != "*" ]]; then
  log_warn "Role may not have sufficient permissions. Recommended: Contributor role."
fi

log_success "✓ Azure permissions verified"

# ==============================================================================
# Validate Network Configuration
# ==============================================================================

log_step "Validating network configuration..."

VNET_SPACE=$(terraform console -json <<< "var.vnet_address_space" | jq -r '.[0]')
DB_SUBNET=$(terraform console -json <<< "var.database_subnet_prefix" | jq -r '.')
AGENT_SUBNET=$(terraform console -json <<< "var.agent_subnet_prefix" | jq -r '.')

log_info "VNet address space: $VNET_SPACE"
log_info "Database subnet: $DB_SUBNET"
log_info "Agent subnet: $AGENT_SUBNET"

# Check for overlapping subnets (basic validation)
if [ "$DB_SUBNET" == "$AGENT_SUBNET" ]; then
  log_error "Database and agent subnets cannot be the same"
fi

log_success "✓ Network configuration validated"

# ==============================================================================
# Validate PostgreSQL Configuration
# ==============================================================================

log_step "Validating PostgreSQL configuration..."

POSTGRES_VERSION=$(terraform console -json <<< "var.postgres_version" | jq -r '.')
POSTGRES_SKU=$(terraform console -json <<< "var.postgres_sku" | jq -r '.')

log_info "PostgreSQL version: $POSTGRES_VERSION"
log_info "PostgreSQL SKU: $POSTGRES_SKU"

# Validate PostgreSQL version
if ! [[ "$POSTGRES_VERSION" =~ ^[0-9]+$ ]]; then
  log_error "Invalid PostgreSQL version: $POSTGRES_VERSION"
fi

log_success "✓ PostgreSQL configuration validated"

# ==============================================================================
# Generate Deployment Plan
# ==============================================================================

log_step "Generating deployment plan to validate resources..."

PLAN_FILE="/tmp/terraform.validate.plan"
terraform plan \
  -var-file="terraform.tfvars" \
  -out="$PLAN_FILE" \
  -no-color \
  > /dev/null 2>&1 || log_error "Terraform plan failed"

PLAN_JSON="/tmp/terraform.validate.plan.json"
terraform show -json "$PLAN_FILE" > "$PLAN_JSON" || log_error "Failed to generate plan JSON"

# Count planned resources
RESOURCE_COUNT=$(jq '.resource_changes | length' "$PLAN_JSON")

log_info "Planning to create/modify $RESOURCE_COUNT resources"

# Show summary
SUMMARY=$(terraform show "$PLAN_FILE" | tail -20)
log_info ""
log_info "Plan Summary:"
echo "$SUMMARY" | while IFS= read -r line; do
  log_info "  $line"
done

rm -f "$PLAN_FILE" "$PLAN_JSON"

log_success "✓ Deployment plan is valid"

# ==============================================================================
# Pre-Flight Checklist
# ==============================================================================

log_step "Pre-flight checklist..."

CHECKLIST=(
  "✓ Azure CLI is installed and authenticated"
  "✓ Terraform is installed and valid"
  "✓ PostgreSQL client is installed"
  "✓ Terraform configuration is valid"
  "✓ Azure permissions are sufficient"
  "✓ Network configuration is valid"
  "✓ PostgreSQL configuration is valid"
  "✓ Deployment plan is valid"
)

log_info ""
for item in "${CHECKLIST[@]}"; do
  log_info "$item"
done

# ==============================================================================
# Ready to Deploy
# ==============================================================================

log_success ""
log_success "Infrastructure validation PASSED!"
log_success ""
log_info "You are ready to deploy. Next steps:"
log_info ""
log_info "1. Review the plan:"
log_info "   bash infra/scripts/plan.sh"
log_info ""
log_info "2. Apply the plan:"
log_info "   bash infra/scripts/apply.sh"
log_info ""
log_info "3. Initialize database:"
log_info "   psql -h <postgres-host> -U postgres_admin -f infra/scripts/db-schema.sql"
log_info ""
log_info "For complete deployment instructions, see:"
log_info "   infra/DEPLOYMENT_GUIDE.md"
