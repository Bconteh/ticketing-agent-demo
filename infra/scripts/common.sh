#!/bin/bash
# common.sh - Shared functions for infrastructure scripts

# ==============================================================================
# Color output
# ==============================================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ==============================================================================
# Logging functions
# ==============================================================================

log_info() {
  echo -e "${BLUE}[INFO]${NC} $*"
}

log_step() {
  echo -e "${BLUE}[STEP]${NC} $*"
}

log_success() {
  echo -e "${GREEN}[SUCCESS]${NC} $*"
}

log_warn() {
  echo -e "${YELLOW}[WARN]${NC} $*"
}

log_error() {
  echo -e "${RED}[ERROR]${NC} $*" >&2
  exit 1
}

# ==============================================================================
# Check prerequisites
# ==============================================================================

check_azure_cli() {
  if ! command -v az &> /dev/null; then
    log_error "Azure CLI not found. Install from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
  fi
}

check_terraform() {
  if ! command -v terraform &> /dev/null; then
    log_error "Terraform not found. Install from: https://www.terraform.io/downloads"
  fi
}

check_postgresql_client() {
  if ! command -v psql &> /dev/null; then
    log_error "PostgreSQL client not found. Install via: brew install postgresql (macOS) or apt-get install postgresql-client (Linux)"
  fi
}

check_logged_in() {
  if ! az account show &> /dev/null; then
    log_error "Not logged into Azure. Run: az login"
  fi
}

# ==============================================================================
# Azure utilities
# ==============================================================================

get_subscription_id() {
  az account show --query id -o tsv
}

get_tenant_id() {
  az account show --query tenantId -o tsv
}

get_resource_group_exists() {
  local rg_name=$1
  az group exists --name "$rg_name" --query value -o tsv
}

# ==============================================================================
# Terraform utilities
# ==============================================================================

terraform_version() {
  terraform version -json | jq -r '.terraform_version'
}

terraform_validate() {
  local tf_dir=$1
  terraform -chdir="$tf_dir" validate
}

terraform_format() {
  local tf_dir=$1
  terraform -chdir="$tf_dir" fmt -recursive
}

# ==============================================================================
# PostgreSQL utilities
# ==============================================================================

get_postgres_connection_string() {
  local host=$1
  local database=$2
  local username=$3
  echo "postgresql://$username@$host:5432/$database?sslmode=require"
}

test_postgres_connection() {
  local connection_string=$1
  if psql "$connection_string" -c "SELECT 1" &> /dev/null; then
    return 0
  else
    return 1
  fi
}

# ==============================================================================
# Key Vault utilities
# ==============================================================================

get_keyvault_secret() {
  local keyvault_name=$1
  local secret_name=$2
  az keyvault secret show --vault-name "$keyvault_name" --name "$secret_name" --query value -o tsv
}

set_keyvault_secret() {
  local keyvault_name=$1
  local secret_name=$2
  local secret_value=$3
  az keyvault secret set --vault-name "$keyvault_name" --name "$secret_name" --value "$secret_value"
}

# ==============================================================================
# Confirmation utilities
# ==============================================================================

confirm() {
  local prompt=$1
  local response
  
  echo -n -e "${YELLOW}$prompt (yes/no): ${NC}"
  read -r response
  
  case "$response" in
    [yY][eE][sS]|[yY])
      return 0
      ;;
    [nN][oO]|[nN])
      return 1
      ;;
    *)
      log_error "Invalid response. Please enter 'yes' or 'no'."
      ;;
  esac
}

# ==============================================================================
# Cleanup utilities
# ==============================================================================

cleanup_on_exit() {
  local exit_code=$?
  if [ $exit_code -ne 0 ]; then
    log_warn "Script exited with error code: $exit_code"
  fi
  exit $exit_code
}

trap cleanup_on_exit EXIT

# ==============================================================================
# Variables from terraform.tfvars
# ==============================================================================

load_terraform_vars() {
  local tfvars_file="${1:-.}/terraform.tfvars"
  
  if [ ! -f "$tfvars_file" ]; then
    log_error "Terraform variables file not found: $tfvars_file"
  fi
  
  # Source the tfvars file (simple parsing; assumes HCL format)
  # This is a simplified approach; consider using 'terraform output' instead
  eval "$(grep -E '^\s*(environment|region|postgres_admin_username|postgres_database_name)\s*=' "$tfvars_file" | sed 's/[[:space:]]*$//' | sed 's/"//g')"
}

export -f log_info log_step log_success log_warn log_error
export -f check_azure_cli check_terraform check_postgresql_client check_logged_in
export -f get_subscription_id get_tenant_id get_resource_group_exists
export -f terraform_version terraform_validate terraform_format
export -f get_postgres_connection_string test_postgres_connection
export -f get_keyvault_secret set_keyvault_secret
export -f confirm cleanup_on_exit load_terraform_vars
