# Key Vault for secrets and credentials
# Never commit secrets to code; always use Key Vault or managed identity

resource "azurerm_key_vault" "main" {
  # Key Vault name must be 3-24 chars, alphanumeric and dashes only
  # Format: env-agent-suffix (e.g., dev-tick-abc123, prod-tkt-xyz789)
  name                        = "${substr(var.environment, 0, 3)}-${substr(var.agent_name, 0, 4)}-${random_string.suffix.result}"
  location                    = azurerm_resource_group.main.location
  resource_group_name         = azurerm_resource_group.main.name
  enabled_for_disk_encryption = true
  enabled_for_deployment      = true
  purge_protection_enabled    = !var.keyvault_purge_on_delete # Recommended: true in prod
  soft_delete_retention_days  = 90
  sku_name                    = var.keyvault_sku
  tenant_id                   = data.azurerm_client_config.current.tenant_id

  network_acls {
    default_action             = var.environment == "dev" && var.client_ip_address == "" ? "Allow" : "Deny"
    bypass                     = "AzureServices"
    virtual_network_subnet_ids = [azurerm_subnet.agent.id]
    ip_rules                   = var.client_ip_address != "" ? [var.client_ip_address] : []
  }

  tags = local.tags
}

# Key Vault Access Policy for current user (Terraform execution)
resource "azurerm_key_vault_access_policy" "terraform" {
  key_vault_id = azurerm_key_vault.main.id
  tenant_id    = data.azurerm_client_config.current.tenant_id
  object_id    = data.azurerm_client_config.current.object_id # Current Azure user

  key_permissions = [
    "Create",
    "Delete",
    "Get",
    "Purge",
    "Recover",
    "Update",
  ]

  secret_permissions = [
    "Backup",
    "Delete",
    "Get",
    "List",
    "Purge",
    "Recover",
    "Restore",
    "Set",
  ]

  certificate_permissions = [
    "Create",
    "Delete",
    "Get",
    "Purge",
    "Update",
  ]
}

# Private Endpoint for Key Vault (secure access)
resource "azurerm_private_endpoint" "keyvault" {
  name                = "${local.resource_name_prefix}-kv-pep"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  subnet_id           = azurerm_subnet.agent.id

  private_service_connection {
    name                           = "${local.resource_name_prefix}-kv-psc"
    private_connection_resource_id = azurerm_key_vault.main.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  tags = local.tags
}

# Private DNS Record for Key Vault
resource "azurerm_private_dns_a_record" "keyvault" {
  name                = lower(azurerm_key_vault.main.name)
  zone_name           = azurerm_private_dns_zone.keyvault.name
  resource_group_name = azurerm_resource_group.main.name
  ttl                 = 300
  records             = [azurerm_private_endpoint.keyvault.private_service_connection[0].private_ip_address]
}

# ==============================================================================
# Key Vault Secrets - Database Credentials
# ==============================================================================

# PostgreSQL Admin Password (auto-generated)
resource "random_password" "postgres_admin" {
  length  = 32
  special = true
}

resource "azurerm_key_vault_secret" "postgres_admin_password" {
  name            = "postgres-admin-password"
  value           = random_password.postgres_admin.result
  key_vault_id    = azurerm_key_vault.main.id
  content_type    = "password"
  not_before_date = timeadd(timestamp(), "-5m")

  tags = local.tags

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

# ==============================================================================
# Key Vault Secrets - Application Configuration
# ==============================================================================

# PostgreSQL Connection String (using managed identity, no password needed)
# Agent authenticates using Azure AD managed identity
resource "azurerm_key_vault_secret" "postgres_connection_string" {
  name            = "postgres-connection-string"
  value           = "postgresql://${azurerm_user_assigned_identity.agent.name}@${azurerm_postgresql_flexible_server.main.fqdn}:5432/${var.postgres_database_name}?sslmode=require&application_name=ticketing-agent"
  key_vault_id    = azurerm_key_vault.main.id
  content_type    = "connection-string"
  not_before_date = timeadd(timestamp(), "-5m")

  tags = local.tags

  depends_on = [
    azurerm_key_vault_access_policy.terraform,
    azurerm_postgresql_flexible_server.main,
  ]
}

# ==============================================================================
# Key Vault Secrets - Service Principal Credentials (optional)
# ==============================================================================

# Store agent service principal credentials in Key Vault (if service principal is used)
resource "azurerm_key_vault_secret" "agent_sp_client_secret" {
  count = var.agent_service_principal_enabled ? 1 : 0

  name            = "agent-sp-client-secret"
  value           = var.agent_service_principal_client_secret
  key_vault_id    = azurerm_key_vault.main.id
  content_type    = "password"
  not_before_date = timeadd(timestamp(), "-5m")

  tags = local.tags

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

resource "azurerm_key_vault_secret" "agent_sp_client_id" {
  count = var.agent_service_principal_enabled ? 1 : 0

  name            = "agent-sp-client-id"
  value           = var.agent_service_principal_client_id
  key_vault_id    = azurerm_key_vault.main.id
  content_type    = "text"
  not_before_date = timeadd(timestamp(), "-5m")

  tags = local.tags

  depends_on = [azurerm_key_vault_access_policy.terraform]
}

# ==============================================================================
# Key Vault Secrets - API Keys (placeholder)
# ==============================================================================

# Placeholder for external API keys (populate manually)
resource "azurerm_key_vault_secret" "api_keys_placeholder" {
  name            = "api-keys"
  value           = "set-me-manually" # Update manually in Key Vault UI
  key_vault_id    = azurerm_key_vault.main.id
  content_type    = "json"
  not_before_date = timeadd(timestamp(), "-5m")

  tags = local.tags

  depends_on = [azurerm_key_vault_access_policy.terraform]

  lifecycle {
    ignore_changes = [value] # Don't overwrite if set manually
  }
}

# ==============================================================================
# Output: Key Vault Details
# ==============================================================================

output "keyvault_id" {
  value       = azurerm_key_vault.main.id
  description = "Key Vault resource ID"
}

output "keyvault_uri" {
  value       = azurerm_key_vault.main.vault_uri
  description = "Key Vault URI (for AZURE_KEYVAULT_URL)"
}

output "keyvault_name" {
  value       = azurerm_key_vault.main.name
  description = "Key Vault name"
}
