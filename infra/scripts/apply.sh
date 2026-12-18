#!/bin/bash
# apply.sh - Apply Terraform plan with confirmation and safeguards
# Usage: bash infra/scripts/apply.sh [environment] [plan-file]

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

log_info "Applying infrastructure changes for environment: $ENVIRONMENT"

check_azure_cli || log_error "Azure CLI is required"
check_terraform || log_error "Terraform is required"
check_logged_in || log_error "Must be logged into Azure"

# ==============================================================================
# Validate Plan File
# ==============================================================================

log_step "Validating plan file..."

if [ ! -f "$PLAN_FILE" ]; then
  log_error "Plan file not found: $PLAN_FILE"
fi

cd "$TF_DIR" || log_error "Failed to change to terraform directory"

# ==============================================================================
# Display Plan Summary
# ==============================================================================

log_step "Reviewing plan changes..."

PLAN_JSON="${PLAN_FILE}.preview.json"
terraform show -json "$PLAN_FILE" > "$PLAN_JSON" || log_error "Failed to generate plan JSON"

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
# Production Safeguards
# ==============================================================================

if [ "$ENVIRONMENT" == "prod" ]; then
  log_warn "PRODUCTION environment - extra confirmations required!"
  
  # Warn about deletes
  if [ "$DELETES" -gt 0 ]; then
    log_warn "Plan includes $DELETES resource deletion(s)!"
    if ! confirm "Delete resources? This cannot be undone"; then
      log_error "Aborted: User declined to delete resources"
    fi
  fi
  
  # Require manual confirmation for production
  if ! confirm "Apply changes to PRODUCTION infrastructure?"; then
    log_error "Aborted: User declined to apply production changes"
  fi
  
  # Double-check
  echo -n "Type 'yes, apply to production' to confirm: "
  read -r confirmation
  if [ "$confirmation" != "yes, apply to production" ]; then
    log_error "Aborted: User did not confirm with exact phrase"
  fi
fi

# ==============================================================================
# Apply Plan
# ==============================================================================

log_step "Applying plan..."
log_info "Start time: $(date)"

# Create backup of current state
STATE_BACKUP="$INFRA_DIR/terraform.tfstate.backup.$(date +%s)"
if [ -f "terraform.tfstate" ]; then
  cp terraform.tfstate "$STATE_BACKUP"
  log_info "State backup created: $STATE_BACKUP"
fi

# Apply with confirmation
terraform apply "$PLAN_FILE" || {
  log_error "Terraform apply failed!"
  log_info "Restore previous state with: cp $STATE_BACKUP terraform.tfstate && terraform refresh"
}

# ==============================================================================
# Post-Apply Verification
# ==============================================================================

log_step "Verifying deployment..."

# Check if any outputs are available
if terraform output -json > /dev/null 2>&1; then
  log_success "Infrastructure deployed successfully!"
  
  # Display key outputs
  log_info ""
  log_info "Deployment Outputs:"
  log_info ""
  
  # Save outputs to file for reference
  OUTPUTS_FILE="$INFRA_DIR/.terraform.outputs.env"
  terraform output -json > "${OUTPUTS_FILE}.json"
  
  # Extract key variables for shell sourcing
  terraform output -raw agent_env_vars 2>/dev/null | jq -r 'to_entries | .[] | "export \(.key)=\"\(.value)\""' > "$OUTPUTS_FILE" 2>/dev/null || true
  
  log_info "Outputs saved to: $OUTPUTS_FILE"
  log_info "Source with: source $OUTPUTS_FILE"
else
  log_warn "No outputs found (this is OK for some configurations)"
fi

# ==============================================================================
# Post-Deployment Steps
# ==============================================================================

log_step "Post-deployment steps..."

# Get key values from outputs
POSTGRES_HOST=$(terraform output -raw postgres_host 2>/dev/null || echo "")
KEYVAULT_URL=$(terraform output -raw keyvault_url 2>/dev/null || echo "")

if [ -n "$POSTGRES_HOST" ]; then
  log_info "Database available at: $POSTGRES_HOST"
  log_info ""
  log_info "Next steps:"
  log_info "1. Initialize database schema:"
  log_info "   psql -h $POSTGRES_HOST -U postgres -f infra/scripts/db-schema.sql"
  log_info ""
  log_info "2. Retrieve database connection string from Key Vault:"
  log_info "   az keyvault secret show --vault-name <kv-name> --name postgres-connection-string"
  log_info ""
  log_info "3. Configure Foundry hosted agent:"
  log_info "   - Set environment variables from terraform outputs"
  log_info "   - Deploy agent to Foundry"
fi

if [ -n "$KEYVAULT_URL" ]; then
  log_info ""
  log_info "Key Vault URL: $KEYVAULT_URL"
  log_info "Retrieve secrets with:"
  log_info "  az keyvault secret show --vault-name <kv-name> --name <secret-name>"
fi

# ==============================================================================
# Cleanup
# ==============================================================================

rm -f "$PLAN_JSON"

# ==============================================================================
# Success Summary
# ==============================================================================

log_success "Apply completed at: $(date)"
log_success ""
log_success "Infrastructure is now deployed to Azure!"
log_success ""
log_info "To monitor resources:"
log_info "  az resource list --resource-group rg-ticketing-agent-$ENVIRONMENT"
log_info ""
log_info "To view costs:"
log_info "  az billing subscription list"
log_info ""
log_info "To destroy everything:"
log_info "  bash infra/scripts/destroy.sh $ENVIRONMENT"
