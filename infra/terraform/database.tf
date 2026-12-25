# PostgreSQL Flexible Server for ticket data, runs, steps, and approvals

resource "azurerm_postgresql_flexible_server" "main" {
  name                   = "${local.resource_name_prefix}-db"
  resource_group_name    = azurerm_resource_group.main.name
  location               = azurerm_resource_group.main.location
  version                = var.postgres_version
  administrator_login    = var.postgres_admin_username
  administrator_password = random_password.postgres_admin.result

  storage_mb = var.postgres_storage_mb
  sku_name   = var.postgres_sku

  # Backups and retention
  backup_retention_days        = var.backup_retention_days
  geo_redundant_backup_enabled = var.geo_redundant_backup

  # High availability (only for production with compatible SKU)
  # B_Standard tier does not support HA
  # Note: zone configuration is handled automatically when HA is enabled
  dynamic "high_availability" {
    for_each = var.environment == "prod" && !contains(["B_Standard_B1ms", "B_Standard_B2s"], var.postgres_sku) ? [1] : []
    content {
      mode                      = "ZoneRedundant"
      standby_availability_zone = "2"
    }
  }

  # Network security
  # Note: Delegated subnet requires private DNS zone
  # If enable_private_endpoint = false, we use public access + firewall instead
  delegated_subnet_id      = var.enable_private_endpoint ? azurerm_subnet.database.id : null
  private_dns_zone_id      = var.enable_private_endpoint ? azurerm_private_dns_zone.postgres.id : null
  public_network_access_enabled = !var.enable_private_endpoint  # Allow public access if no private endpoint

  # Azure AD authentication enabled for managed identity
  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = true # Keep for admin access; agent uses managed identity
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }

  # Maintenance window (Tuesday, 02:00-03:00 UTC)
  maintenance_window {
    day_of_week  = 2
    start_hour   = 2
    start_minute = 0
  }

  tags = local.tags

  depends_on = [azurerm_private_dns_zone_virtual_network_link.postgres]
}

# Default database
resource "azurerm_postgresql_flexible_server_database" "main" {
  name      = var.postgres_database_name
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# ==============================================================================
# PostgreSQL Configuration for Row-Level Security
# ==============================================================================

# NOTE: RLS and logical replication are configured at the database/table level, not server level
# Server parameters 'rls.enable' and 'wal.level' don't exist in PostgreSQL 16
# They must be configured in db-schema.sql via:
#   - CREATE POLICY for row-level security
#   - ALTER SYSTEM SET wal_level = logical for replication (if needed)

# Row-level security is enabled per table in database schema (db-schema.sql)
# No server-level configuration needed

# ==============================================================================
# PostgreSQL Azure AD User for Agent
# ==============================================================================

# Register agent's managed identity as a PostgreSQL user (default)
# The agent will authenticate using managed identity instead of password
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "agent_managed" {
  count = var.agent_service_principal_enabled ? 0 : 1

  server_name         = azurerm_postgresql_flexible_server.main.name
  resource_group_name = azurerm_resource_group.main.name
  principal_name      = azurerm_user_assigned_identity.agent.name
  object_id           = azurerm_user_assigned_identity.agent.principal_id
  principal_type      = "ServicePrincipal"
  tenant_id           = data.azurerm_client_config.current.tenant_id
}

# Register agent's service principal as a PostgreSQL user (if enabled)
# The agent will authenticate using service principal client credentials
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "agent_service_principal" {
  count = var.agent_service_principal_enabled ? 1 : 0

  server_name         = azurerm_postgresql_flexible_server.main.name
  resource_group_name = azurerm_resource_group.main.name
  principal_name      = azuread_service_principal.agent[0].display_name
  object_id           = azuread_service_principal.agent[0].object_id
  principal_type      = "ServicePrincipal"
  tenant_id           = data.azurerm_client_config.current.tenant_id
}

# Private Endpoint for PostgreSQL
# NOTE: This requires the PostgreSQL server to be created with private endpoint support.
# If you get "PrivateEndpointFeatureNotSupportedOnServer" error, it means the existing
# server was created before subnet delegation was added.
# 
# To fix:
# 1. Option A: Destroy and recreate the PostgreSQL server
#    terraform destroy -target=azurerm_postgresql_flexible_server.main -auto-approve
#    terraform apply tfplan
#
# 2. Option B: Disable private endpoints and use firewall rules instead
#    Set enable_private_endpoint = false in terraform.tfvars
#
# Private endpoints are recommended for production but optional for development.
resource "azurerm_private_endpoint" "postgres" {
  count               = var.enable_private_endpoint ? 1 : 0
  name                = "${local.resource_name_prefix}-db-pep"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  subnet_id           = azurerm_subnet.database.id

  private_service_connection {
    name                           = "${local.resource_name_prefix}-db-psc"
    private_connection_resource_id = azurerm_postgresql_flexible_server.main.id
    subresource_names              = ["postgresqlServer"]
    is_manual_connection           = false
  }

  tags = local.tags
}

# ==============================================================================
# PostgreSQL Firewall Rules (if not using private endpoint)
# ==============================================================================

# Allow Azure services to access database
resource "azurerm_postgresql_flexible_server_firewall_rule" "azure_services" {
  count            = var.enable_private_endpoint ? 0 : 1
  name             = "allow-azure-services"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

# Allow local development client IP
resource "azurerm_postgresql_flexible_server_firewall_rule" "client_ip" {
  count            = var.enable_private_endpoint || var.client_ip_address == "" ? 0 : 1
  name             = "allow-client-${replace(var.client_ip_address, ".", "-")}"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = var.client_ip_address
  end_ip_address   = var.client_ip_address
}

# ==============================================================================
# PostgreSQL Server Parameters for Security
# ==============================================================================

# Enforce strong passwords
resource "azurerm_postgresql_flexible_server_configuration" "password_encryption" {
  name      = "password_encryption"
  server_id = azurerm_postgresql_flexible_server.main.id
  value     = "scram-sha-256"
}

# Audit logging
resource "azurerm_postgresql_flexible_server_configuration" "audit_logging" {
  count     = var.enable_audit_logging ? 1 : 0
  name      = "pgaudit.log"
  server_id = azurerm_postgresql_flexible_server.main.id
  value     = "ALL"
}

# ==============================================================================
# PostgreSQL Server Diagnostic Logs
# ==============================================================================

resource "azurerm_monitor_diagnostic_setting" "postgres" {
  name                       = "${local.resource_name_prefix}-db-diags"
  target_resource_id         = azurerm_postgresql_flexible_server.main.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id

  enabled_log {
    category = "PostgreSQLLogs"
  }

  metric {
    category = "AllMetrics"
  }
}

# ==============================================================================
# Output: Database Connection Details
# ==============================================================================

output "postgres_server_fqdn" {
  value       = azurerm_postgresql_flexible_server.main.fqdn
  description = "PostgreSQL server FQDN"
}

output "postgres_server_id" {
  value       = azurerm_postgresql_flexible_server.main.id
  description = "PostgreSQL server resource ID"
}

output "postgres_database_name" {
  value       = azurerm_postgresql_flexible_server_database.main.name
  description = "Database name"
}

output "postgres_connection_host" {
  value       = azurerm_postgresql_flexible_server.main.fqdn
  description = "PostgreSQL host (for connection string)"
}

output "postgres_admin_username" {
  value       = azurerm_postgresql_flexible_server.main.administrator_login
  description = "PostgreSQL admin username"
  sensitive   = true
}

# ==============================================================================
# Output: Agent Environment Variables
# ==============================================================================

output "agent_env_vars" {
  value = var.agent_service_principal_enabled ? {
    # Service Principal authentication
    AZURE_TENANT_ID                = data.azurerm_client_config.current.tenant_id
    AZURE_CLIENT_ID                = var.agent_service_principal_client_id
    AZURE_KEYVAULT_URL             = azurerm_key_vault.main.vault_uri
    POSTGRES_HOST                  = azurerm_postgresql_flexible_server.main.fqdn
    POSTGRES_PORT                  = "5432"
    POSTGRES_DATABASE              = azurerm_postgresql_flexible_server_database.main.name
    POSTGRES_USER                  = "agent-service-principal"
    POSTGRES_SSL_MODE              = "require"
    POSTGRES_SSLMODE               = "require"
    APPINSIGHTS_INSTRUMENTATIONKEY = azurerm_application_insights.main.instrumentation_key
    ENVIRONMENT                    = var.environment
    AUTHENTICATION_METHOD          = "service-principal"
    } : {
    # Managed Identity authentication (default)
    AZURE_TENANT_ID                = data.azurerm_client_config.current.tenant_id
    AZURE_CLIENT_ID                = azurerm_user_assigned_identity.agent.client_id
    AZURE_KEYVAULT_URL             = azurerm_key_vault.main.vault_uri
    POSTGRES_HOST                  = azurerm_postgresql_flexible_server.main.fqdn
    POSTGRES_PORT                  = "5432"
    POSTGRES_DATABASE              = azurerm_postgresql_flexible_server_database.main.name
    POSTGRES_USER                  = azurerm_user_assigned_identity.agent.name
    POSTGRES_SSL_MODE              = "require"
    POSTGRES_SSLMODE               = "require"
    APPINSIGHTS_INSTRUMENTATIONKEY = azurerm_application_insights.main.instrumentation_key
    ENVIRONMENT                    = var.environment
    AUTHENTICATION_METHOD          = "managed-identity"
  }
  description = "Environment variables for the hosted agent. Uses either managed identity or service principal depending on agent_service_principal_enabled."
  sensitive   = true
}

output "agent_env_vars_connection_info" {
  value = var.agent_service_principal_enabled ? {
    AUTHENTICATION_METHOD = "Service Principal"
    POSTGRES_USER         = "agent-service-principal"
    CLIENT_ID_SECRET      = "Retrieve from Key Vault secret: agent-sp-client-secret"
    CLIENT_ID_LOCATION    = "Retrieve from Key Vault secret: agent-sp-client-id or use: ${var.agent_service_principal_client_id}"
    } : {
    AUTHENTICATION_METHOD = "Azure Managed Identity"
    POSTGRES_USER         = azurerm_user_assigned_identity.agent.name
    CLIENT_ID             = azurerm_user_assigned_identity.agent.client_id
    NOTE                  = "No password needed - managed identity handles authentication"
  }
  description = "PostgreSQL connection method details based on authentication type"
  sensitive   = false
}

output "agent_service_principal_config" {
  value = var.agent_service_principal_enabled ? {
    enabled                = true
    client_id              = var.agent_service_principal_client_id
    keyvault_secret_id     = "agent-sp-client-id"
    keyvault_secret_secret = "agent-sp-client-secret"
    postgres_user          = "agent-service-principal"
    postgres_object_id     = try(azuread_service_principal.agent[0].object_id, "N/A")
    } : {
    enabled = false
    note    = "Using managed identity instead"
  }
  description = "Service principal configuration for agent (empty if using managed identity)"
  sensitive   = false
}
