#!/bin/bash
# plan.sh - Run terraform plan with validation and output summary
# Usage: bash infra/scripts/plan.sh [environment] [plan-file-path]

set -e

ENVIRONMENT="${1:-dev}"
PLAN_FILE="${2:-terraform.plan}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(dirname "$SCRIPT_DIR")"
TF_DIR="$INFRA_DIR/terraform"

# Source common functions
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

# ==============================================================================
# Prerequisites
# ==============================================================================

log_info "Planning infrastructure changes for environment: $ENVIRONMENT"

check_azure_cli || log_error "Azure CLI is required"
check_terraform || log_error "Terraform is required"
check_logged_in || log_error "Must be logged into Azure"

# ==============================================================================
# Load Configuration
# ==============================================================================

log_step "Loading configuration..."

# Load backend configuration if available
BACKEND_CONFIG_FILE="$INFRA_DIR/.terraform.backend.env"
if [ -f "$BACKEND_CONFIG_FILE" ]; then
  # shellcheck disable=SC1090
  source "$BACKEND_CONFIG_FILE"
  log_info "Loaded backend configuration from: $BACKEND_CONFIG_FILE"
fi

# ==============================================================================
# Initialize Terraform
# ==============================================================================

log_step "Initializing Terraform..."
cd "$TF_DIR" || log_error "Failed to change to terraform directory"

terraform init -upgrade

# ==============================================================================
# Validate Terraform Configuration
# ==============================================================================

log_step "Validating Terraform configuration..."
terraform validate || log_error "Terraform validation failed"

# ==============================================================================
# Format Check
# ==============================================================================

log_step "Checking code formatting..."
if ! terraform fmt -check -recursive > /dev/null 2>&1; then
  log_warn "Some files need formatting. Run: terraform fmt -recursive"
fi

# ==============================================================================
# Generate Plan
# ==============================================================================

log_step "Generating Terraform plan..."

TFVARS_FILE="terraform.tfvars"
if [ ! -f "$TFVARS_FILE" ]; then
  log_error "Variable file not found: $TFVARS_FILE"
fi

terraform plan \
  -var-file="$TFVARS_FILE" \
  -var="environment=$ENVIRONMENT" \
  -out="$PLAN_FILE" \
  || log_error "Terraform plan failed"

# ==============================================================================
# Plan Analysis
# ==============================================================================

log_step "Analyzing plan..."

PLAN_JSON="${PLAN_FILE}.json"
terraform show -json "$PLAN_FILE" > "$PLAN_JSON" || log_error "Failed to generate plan JSON"

# Count changes
CREATES=$(grep -c '"action":\s*"create"' "$PLAN_JSON" || echo 0)
UPDATES=$(grep -c '"action":\s*"update"' "$PLAN_JSON" || echo 0)
DELETES=$(grep -c '"action":\s*"delete"' "$PLAN_JSON" || echo 0)
TOTAL=$((CREATES + UPDATES + DELETES))

log_info ""
log_info "Plan Summary:"
log_info "  Total changes: $TOTAL"
log_info "  Creates: $CREATES"
log_info "  Updates: $UPDATES"
log_info "  Deletes: $DELETES"
log_info ""

# ==============================================================================
# Highlight Sensitive Changes
# ==============================================================================

if grep -q '"sensitive":\s*true' "$PLAN_JSON"; then
  log_warn "Plan includes sensitive changes (passwords, keys, etc.)"
  log_warn "Review carefully before applying!"
fi

# ==============================================================================
# Display Plan for Review
# ==============================================================================

log_step "Full plan output:"
log_info ""
terraform show "$PLAN_FILE"

# ==============================================================================
# Output Summary
# ==============================================================================

log_success "Plan generated successfully!"
log_info ""
log_info "To apply this plan:"
log_info "  bash infra/scripts/apply.sh $ENVIRONMENT $PLAN_FILE"
log_info ""
log_info "To view plan details:"
log_info "  terraform show $PLAN_FILE"
log_info "  terraform show -json $PLAN_FILE | jq ."
log_info ""
log_info "To destroy instead of apply:"
log_info "  bash infra/scripts/destroy.sh $ENVIRONMENT"

# ==============================================================================
# Cleanup
# ==============================================================================

rm -f "$PLAN_JSON"

log_success "Plan completed at: $(date)"
