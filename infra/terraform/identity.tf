# Managed Identity and RBAC configuration
# Principle of least privilege: agent only gets permissions it needs

# ==============================================================================
# Agent Identity - Managed Identity (default) or Service Principal
# ==============================================================================

# User-assigned managed identity for explicit control (used by default)
resource "azurerm_user_assigned_identity" "agent" {
  name                = "${local.resource_name_prefix}-identity"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name

  tags = local.tags
}

# Service Principal for agent (optional, if agent_service_principal_enabled = true)
resource "azuread_service_principal" "agent" {
  count = var.agent_service_principal_enabled ? 1 : 0

  client_id = var.agent_service_principal_client_id

  tags = ["agent", local.resource_name_prefix]
}

# ==============================================================================
# Key Vault RBAC
# ==============================================================================

# Managed identity can read secrets from Key Vault
resource "azurerm_role_assignment" "agent_keyvault_reader" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.agent.principal_id
}

# Service principal can read secrets from Key Vault (if enabled)
resource "azurerm_role_assignment" "agent_sp_keyvault_reader" {
  count = var.agent_service_principal_enabled ? 1 : 0

  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azuread_service_principal.agent[0].object_id
}

# ==============================================================================
# PostgreSQL RBAC
# ==============================================================================

# Managed identity can connect to PostgreSQL
resource "azurerm_role_assignment" "agent_postgres_read" {
  scope                = azurerm_postgresql_flexible_server.main.id
  role_definition_name = "Reader"
  principal_id         = azurerm_user_assigned_identity.agent.principal_id
}

# Service principal can connect to PostgreSQL (if enabled)
resource "azurerm_role_assignment" "agent_sp_postgres_read" {
  count = var.agent_service_principal_enabled ? 1 : 0

  scope                = azurerm_postgresql_flexible_server.main.id
  role_definition_name = "Reader"
  principal_id         = azuread_service_principal.agent[0].object_id
}

# ==============================================================================
# Application Insights RBAC
# ==============================================================================

# Managed identity can write telemetry to Application Insights
resource "azurerm_role_assignment" "agent_appinsights_telemetry" {
  scope                = azurerm_application_insights.main.id
  role_definition_name = "Monitoring Contributor"
  principal_id         = azurerm_user_assigned_identity.agent.principal_id
}

# Service principal can write telemetry to Application Insights (if enabled)
resource "azurerm_role_assignment" "agent_sp_appinsights_telemetry" {
  count = var.agent_service_principal_enabled ? 1 : 0

  scope                = azurerm_application_insights.main.id
  role_definition_name = "Monitoring Contributor"
  principal_id         = azuread_service_principal.agent[0].object_id
}

# ==============================================================================
# Storage Account for Terraform State (Optional)
# ==============================================================================

# Used for storing Terraform state remotely (more secure than local)
resource "azurerm_storage_account" "tfstate" {
  count                    = var.environment == "prod" ? 1 : 0
  name                     = "tfstate${random_string.suffix.result}"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Standard"
  account_replication_type = "GRS" # Geo-redundant for production

  https_traffic_only_enabled = true
  min_tls_version            = "TLS1_2"

  tags = local.tags
}

resource "azurerm_storage_container" "tfstate" {
  count                 = var.environment == "prod" ? 1 : 0
  name                  = "tfstate"
  storage_account_name  = azurerm_storage_account.tfstate[0].name
  container_access_type = "private"
}

# ==============================================================================
# Audit Logging for Terraform Changes
# ==============================================================================

# Log all infrastructure changes to Application Insights
resource "azurerm_application_insights_analytics_item" "terraform_audit" {
  application_insights_id = azurerm_application_insights.main.id
  name                    = "Terraform-Infrastructure-Audit"
  type                    = "query"
  scope                   = "shared"
  content                 = <<-QUERY
    AzureDiagnostics
    | where ResourceType == "HOSTS" or ResourceType == "VAULTS" or ResourceType == "SERVERS"
    | where OperationName contains "Create" or OperationName contains "Update" or OperationName contains "Delete"
    | project TimeGenerated, OperationName, ResourceType, identity_guid_s, properties_s
    | sort by TimeGenerated desc
  QUERY
}

# ==============================================================================
# Custom Role: Minimal Agent Permissions
# ==============================================================================

# Only for specialized permissions not covered by built-in roles
resource "azurerm_role_definition" "agent_minimal" {
  name        = "${local.resource_name_prefix}-agent-minimal"
  scope       = azurerm_resource_group.main.id
  description = "Minimal permissions for ticketing agent"

  permissions {
    actions = [
      "Microsoft.KeyVault/vaults/secrets/read",
      "Microsoft.Insights/components/*/read",
      "Microsoft.Insights/MetricDefinitions/read",
      "Microsoft.Insights/Metrics/read",
      "Microsoft.DBforPostgreSQL/flexibleServers/read",
    ]

    not_actions = []
  }

  assignable_scopes = [
    azurerm_resource_group.main.id,
  ]
}

resource "azurerm_role_assignment" "agent_minimal" {
  scope              = azurerm_resource_group.main.id
  role_definition_id = azurerm_role_definition.agent_minimal.role_definition_resource_id
  principal_id       = azurerm_user_assigned_identity.agent.principal_id
}

# ==============================================================================
# Admin RBAC (for Terraform operations)
# ==============================================================================

# Give admin access to Key Vault for setup
# NOTE: Only Users or Groups can be assigned roles. Service principals cannot be assigned
# the Key Vault Administrator role. If admin_object_ids contains service principal IDs,
# disable this by setting enable_admin_keyvault_access = false in terraform.tfvars

resource "azurerm_role_assignment" "admin_keyvault_admin" {
  for_each = var.enable_admin_keyvault_access ? toset(var.admin_object_ids) : toset([])

  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Administrator"
  principal_id         = each.value
}

# Admin access to database server (for initial setup)
# NOTE: Same limitation—only Users or Groups can be assigned roles
resource "azurerm_role_assignment" "admin_postgres_admin" {
  for_each = var.enable_admin_keyvault_access ? toset(var.admin_object_ids) : toset([])

  scope                = azurerm_postgresql_flexible_server.main.id
  role_definition_name = "Owner"
  principal_id         = each.value
}

# ==============================================================================
# Deny All (Principle of Least Privilege)
# ==============================================================================

# Explicitly deny certain risky operations
# NOTE: For development, this lock is disabled to allow infrastructure modifications.
# For production, enable it to prevent accidental deletion.
# Lock level options: "CanNotDelete" (block deletions), "CanNotModify" (block all changes)
resource "azurerm_management_lock" "resource_group" {
  count      = var.environment == "prod" ? 1 : 0  # Only for production
  name       = "${local.resource_name_prefix}-delete-lock"
  scope      = azurerm_resource_group.main.id
  lock_level = "CanNotDelete"
  notes      = "Prevent accidental deletion of infrastructure"
}

# Output: Identity for use in Foundry deployment
output "managed_identity_client_id" {
  value       = azurerm_user_assigned_identity.agent.client_id
  description = "Client ID of agent managed identity (for Foundry config)"
}

output "managed_identity_object_id" {
  value       = azurerm_user_assigned_identity.agent.principal_id
  description = "Object ID of agent managed identity (for RBAC assignment)"
}

output "managed_identity_resource_id" {
  value       = azurerm_user_assigned_identity.agent.id
  description = "Resource ID of agent managed identity"
}
