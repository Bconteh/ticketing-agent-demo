#!/bin/bash
# destroy.sh - Destroy Terraform-managed infrastructure with confirmation
# Usage: bash infra/scripts/destroy.sh [environment] [--force]

set -e

ENVIRONMENT="${1:-dev}"
FORCE_MODE="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(dirname "$SCRIPT_DIR")"
TF_DIR="$INFRA_DIR/terraform"

# Source common functions
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

# ==============================================================================
# Prerequisites
# ==============================================================================

log_warn "DESTROYING infrastructure for environment: $ENVIRONMENT"
log_warn ""

check_azure_cli || log_error "Azure CLI is required"
check_terraform || log_error "Terraform is required"
check_logged_in || log_error "Must be logged into Azure"

# ==============================================================================
# Confirmation
# ==============================================================================

log_warn "This will DELETE all infrastructure resources!"
log_warn "This action CANNOT be undone!"
log_warn ""

if [ "$FORCE_MODE" != "--force" ]; then
  if ! confirm "Are you absolutely sure you want to destroy all infrastructure?"; then
    log_info "Destruction cancelled"
    exit 0
  fi
  
  if [ "$ENVIRONMENT" == "prod" ]; then
    log_error "Cannot destroy production without --force flag"
  fi
  
  # Additional confirmation for critical environments
  echo -n "Type 'destroy $ENVIRONMENT' to confirm: "
  read -r confirmation
  if [ "$confirmation" != "destroy $ENVIRONMENT" ]; then
    log_error "Destruction cancelled: confirmation mismatch"
  fi
fi

# ==============================================================================
# Backup Current State
# ==============================================================================

log_step "Backing up current state..."

cd "$TF_DIR" || log_error "Failed to change to terraform directory"

STATE_BACKUP="$INFRA_DIR/terraform.tfstate.destroy.$(date +%Y%m%d_%H%M%S).backup"
if [ -f "terraform.tfstate" ]; then
  cp terraform.tfstate "$STATE_BACKUP"
  log_info "State backup created: $STATE_BACKUP"
  log_info "To restore: cp $STATE_BACKUP terraform.tfstate && terraform refresh"
fi

# ==============================================================================
# Plan Destruction
# ==============================================================================

log_step "Planning destruction..."

TFVARS_FILE="terraform.tfvars"
if [ ! -f "$TFVARS_FILE" ]; then
  log_error "Variable file not found: $TFVARS_FILE"
fi

DESTROY_PLAN="${INFRA_DIR}/terraform.destroy.plan"
terraform plan \
  -var-file="$TFVARS_FILE" \
  -var="environment=$ENVIRONMENT" \
  -destroy \
  -out="$DESTROY_PLAN" \
  || log_error "Terraform plan failed"

# ==============================================================================
# Display Destruction Plan
# ==============================================================================

log_step "Destruction plan summary:"

PLAN_JSON="${DESTROY_PLAN}.json"
terraform show -json "$DESTROY_PLAN" > "$PLAN_JSON" || log_error "Failed to generate plan JSON"

DELETES=$(grep -c '"action":\s*"delete"' "$PLAN_JSON" || echo 0)

log_warn ""
log_warn "Will delete $DELETES resource(s)"
log_warn ""

# Show resources to be deleted
log_info "Resources to be deleted:"
terraform show "$DESTROY_PLAN" | grep "will be destroyed" || log_info "(No resource-level details available)"

# ==============================================================================
# Final Confirmation
# ==============================================================================

if [ "$FORCE_MODE" != "--force" ]; then
  if ! confirm "Proceed with destruction?"; then
    log_info "Destruction cancelled"
    rm -f "$DESTROY_PLAN" "$PLAN_JSON"
    exit 0
  fi
fi

# ==============================================================================
# Execute Destruction
# ==============================================================================

log_step "DESTROYING INFRASTRUCTURE..."
log_warn "Start time: $(date)"
log_warn ""

terraform apply "$DESTROY_PLAN" || {
  log_error "Terraform destroy failed!"
  log_warn "State backup available at: $STATE_BACKUP"
  log_warn "To investigate: cd $TF_DIR && terraform show"
  exit 1
}

# ==============================================================================
# Clean Up
# ==============================================================================

log_step "Cleaning up..."

# Remove local state file
if [ -f "terraform.tfstate" ]; then
  rm -f terraform.tfstate terraform.tfstate.backup
  log_info "Local state removed"
fi

# Remove plan files
rm -f "$DESTROY_PLAN" "$PLAN_JSON"

# ==============================================================================
# Verify Destruction
# ==============================================================================

log_step "Verifying destruction..."

RESOURCE_GROUP="rg-ticketing-agent-${ENVIRONMENT}"

# Check if resource group still exists
if az group exists --name "$RESOURCE_GROUP" --query value -o tsv | grep -q "true"; then
  log_warn "Resource group still exists: $RESOURCE_GROUP"
  log_info "To fully remove:"
  log_info "  az group delete --name $RESOURCE_GROUP --yes"
else
  log_success "Resource group removed"
fi

# ==============================================================================
# Success Summary
# ==============================================================================

log_success ""
log_success "Infrastructure destruction completed at: $(date)"
log_success ""
log_warn "All resources have been removed from Azure"
log_warn "State backup saved to: $STATE_BACKUP (safe to delete after verification)"
log_info ""
log_info "To verify no resources remain:"
log_info "  az resource list --resource-group $RESOURCE_GROUP"
log_info ""
log_info "To fully remove the resource group:"
log_info "  az group delete --name $RESOURCE_GROUP --yes"
log_info ""
log_info "To re-create infrastructure:"
log_info "  bash infra/scripts/init.sh $ENVIRONMENT"
log_info "  bash infra/scripts/plan.sh $ENVIRONMENT"
log_info "  bash infra/scripts/apply.sh $ENVIRONMENT terraform.plan"
