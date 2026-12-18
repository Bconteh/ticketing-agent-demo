# Main infrastructure provider configuration

terraform {
  required_version = ">= 1.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }

  # State can be stored in Azure Storage Account
  # Uncomment and configure after first deployment:
  # backend "azurerm" {
  #   resource_group_name  = "rg-terraform-state"
  #   storage_account_name = "tfstate..."
  #   container_name       = "tfstate"
  #   key                  = "ticketing-agent/terraform.tfstate"
  # }
}

# ==============================================================================
# Provider Configuration - Service Principal Authentication
# ==============================================================================
# 
# Option 1: Use environment variables (recommended for CI/CD)
#   export ARM_SUBSCRIPTION_ID="<subscription-id>"
#   export ARM_TENANT_ID="<tenant-id>"
#   export ARM_CLIENT_ID="<service-principal-client-id>"
#   export ARM_CLIENT_SECRET="<service-principal-client-secret>"
#
# Option 2: Use variables in terraform.tfvars
#   terraform_service_principal_client_id = "<client-id>"
#   terraform_service_principal_client_secret = "<client-secret>"
#
# Option 3: Interactive login (for development only)
#   az login
#   # Terraform will use the authenticated user context

provider "azurerm" {
  subscription_id = var.subscription_id

  # Service principal authentication (uses environment variables or tfvars)
  client_id     = var.terraform_service_principal_client_id != "" ? var.terraform_service_principal_client_id : null
  client_secret = var.terraform_service_principal_client_secret != "" ? var.terraform_service_principal_client_secret : null
  tenant_id     = var.terraform_tenant_id != "" ? var.terraform_tenant_id : null

  features {
    key_vault {
      purge_soft_delete_on_destroy    = var.keyvault_purge_on_delete
      recover_soft_deleted_key_vaults = !var.keyvault_purge_on_delete
    }
    postgresql_flexible_server {
      restart_server_on_configuration_value_change = false
    }
  }
}

provider "azuread" {
  tenant_id = var.terraform_tenant_id != "" ? var.terraform_tenant_id : data.azurerm_client_config.current.tenant_id

  # Service principal authentication (uses environment variables)
  client_id     = var.terraform_service_principal_client_id != "" ? var.terraform_service_principal_client_id : null
  client_secret = var.terraform_service_principal_client_secret != "" ? var.terraform_service_principal_client_secret : null
}

# Generate random suffix for globally unique names
resource "random_string" "suffix" {
  length  = 4
  special = false
  lower   = true
}

# Data source for current Azure context
data "azurerm_client_config" "current" {}

# Resource Group
resource "azurerm_resource_group" "main" {
  name     = var.resource_group
  location = var.location

  tags = merge(
    var.tags,
    {
      Environment = var.environment
      CreatedDate = timestamp()
    }
  )
}

# Local values
locals {
  resource_name_prefix = "${var.environment}-${var.agent_name}"

  tags = merge(
    var.tags,
    {
      Environment = var.environment
      CreatedDate = timestamp()
    }
  )
}

# Virtual Network for private endpoints
resource "azurerm_virtual_network" "main" {
  name                = "${local.resource_name_prefix}-vnet"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  address_space       = var.vnet_address_space

  tags = local.tags
}

# Database Subnet
resource "azurerm_subnet" "database" {
  name                 = "${local.resource_name_prefix}-db-subnet"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.database_subnet_prefix]

  service_endpoints = [
    "Microsoft.Sql",
    "Microsoft.KeyVault",
  ]

  delegation {
    name = "fs"
    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

# Agent Subnet
resource "azurerm_subnet" "agent" {
  name                 = "${local.resource_name_prefix}-agent-subnet"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.agent_subnet_prefix]

  service_endpoints = [
    "Microsoft.Sql",
    "Microsoft.KeyVault",
  ]
}

# Network Security Group for database
resource "azurerm_network_security_group" "database" {
  name                = "${local.resource_name_prefix}-db-nsg"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name

  security_rule {
    name                       = "allow-postgres-from-agent"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "5432"
    source_address_prefix      = var.agent_subnet_prefix
    destination_address_prefix = var.database_subnet_prefix
  }

  security_rule {
    name                       = "deny-all-inbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
  }

  tags = local.tags
}

# Associate NSG with database subnet
resource "azurerm_subnet_network_security_group_association" "database" {
  subnet_id                 = azurerm_subnet.database.id
  network_security_group_id = azurerm_network_security_group.database.id
}

# Private DNS Zone for PostgreSQL
resource "azurerm_private_dns_zone" "postgres" {
  name                = "privatelink.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.main.name

  tags = local.tags
}

# Virtual Network Link for DNS Zone
resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "${local.resource_name_prefix}-dns-link"
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  virtual_network_id    = azurerm_virtual_network.main.id
  resource_group_name   = azurerm_resource_group.main.name

  tags = local.tags
}

# Private DNS Zone for Key Vault
resource "azurerm_private_dns_zone" "keyvault" {
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = azurerm_resource_group.main.name

  tags = local.tags
}

# Virtual Network Link for Key Vault DNS Zone
resource "azurerm_private_dns_zone_virtual_network_link" "keyvault" {
  name                  = "${local.resource_name_prefix}-kv-dns-link"
  private_dns_zone_name = azurerm_private_dns_zone.keyvault.name
  virtual_network_id    = azurerm_virtual_network.main.id
  resource_group_name   = azurerm_resource_group.main.name

  tags = local.tags
}
