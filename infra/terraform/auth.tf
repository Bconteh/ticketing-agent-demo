# Authentication and Authorization for user data isolation
# Azure AD integration for multi-user ticketing system

# Note: Azure AD configuration typically done in Azure Portal or via Azure CLI
# This file documents the approach and provides supporting infrastructure

# ==============================================================================
# Azure AD Application (Service Principal)
# ==============================================================================

# The agent runs as this service principal
# Configured in Foundry with managed identity for security
# (Not creating app registration here; done manually in Azure AD)

# ==============================================================================
# RBAC: User Access to Tickets and Runs
# ==============================================================================

# Users can only access their own tickets and runs (implemented in app code)
# Database-level enforcement via Row-Level Security (RLS) policies

# Example RLS policy (applied in db-schema.sql):
# - CREATE POLICY user_isolation ON tickets USING (created_by = current_user_id());
# - CREATE POLICY run_isolation ON runs USING (user_id = current_user_id());

# ==============================================================================
# Azure AD Groups for Role-Based Access Control
# ==============================================================================

# NOTE: Creating Azure AD groups requires Application.ReadWrite.All permission
# on the Azure AD application. If you get "Insufficient privileges" error:
#
# Option 1: Grant the service principal Application.ReadWrite.All in Azure Portal
#   - Go to Azure Portal > Azure Active Directory > App registrations
#   - Find the app registration for your service principal
#   - API permissions > Add a permission > Microsoft Graph > Application > Application.ReadWrite.All
#   - Grant admin consent
#
# Option 2: Disable groups (set enable_azure_ad_groups = false in terraform.tfvars)
#   and create groups manually in Azure AD Portal, then update the code to reference them
#
# For now, groups are commented out. Enable them once the service principal
# has the required permissions.

# # Support Agents Group
# resource "azuread_group" "support_agents" {
#   display_name     = "${local.resource_name_prefix}-support-agents"
#   owners           = [data.azurerm_client_config.current.object_id]
#   security_enabled = true
#   mail_enabled     = false
# }

# # Ticket Reviewers Group (approval authority)
# resource "azuread_group" "ticket_reviewers" {
#   display_name     = "${local.resource_name_prefix}-ticket-reviewers"
#   owners           = [data.azurerm_client_config.current.object_id]
#   security_enabled = true
#   mail_enabled     = false
# }

# # System Administrators Group
# resource "azuread_group" "admins" {
#   display_name     = "${local.resource_name_prefix}-admins"
#   owners           = [data.azurerm_client_config.current.object_id]
#   security_enabled = true
#   mail_enabled     = false
# }

# ==============================================================================
# RBAC: Role Assignments for Users
# ==============================================================================

# NOTE: Uncomment these once the groups above are created
# (or replace group.support_agents.object_id with manually-created group ID)

# # Support agents can read tickets and create runs
# resource "azurerm_role_assignment" "agents_read_tickets" {
#   scope                = azurerm_resource_group.main.id
#   role_definition_name = "Reader"
#   principal_id         = azuread_group.support_agents.object_id
# }

# # Reviewers can approve runs (via API, not direct database access)
# resource "azurerm_role_assignment" "reviewers_read_runs" {
#   scope                = azurerm_resource_group.main.id
#   role_definition_name = "Reader"
#   principal_id         = azuread_group.ticket_reviewers.object_id
# }

# ==============================================================================
# Application Roles in Azure AD
# ==============================================================================

# Defined in app manifest; Terraform can't create these
# Example roles:
# - support-agent: Can create runs
# - reviewer: Can approve runs
# - admin: Can manage users and runs

# See application_roles in app manifest:
# [
#   {
#     "allowedMemberTypes": ["User", "Application"],
#     "description": "Can create and manage support runs",
#     "displayName": "Support Agent",
#     "id": "<guid>",
#     "isEnabled": true,
#     "value": "support-agent"
#   },
#   {
#     "allowedMemberTypes": ["User"],
#     "description": "Can approve support responses",
#     "displayName": "Reviewer",
#     "id": "<guid>",
#     "isEnabled": true,
#     "value": "reviewer"
#   }
# ]

# ==============================================================================
# Conditional Access Policy (Optional)
# ==============================================================================

# Enforce MFA for sensitive operations
# Configured in Azure AD Conditional Access, not Terraform

# ==============================================================================
# API Permissions
# ==============================================================================

# The agent needs permission to:
# 1. Read user profile (to get user ID for data isolation)
# 2. Write telemetry to Application Insights
# 3. Read from Key Vault
# 4. Connect to PostgreSQL

# These are granted via managed identity and Key Vault access policies
# (Already configured in identity.tf and keyvault.tf)

# ==============================================================================
# Output: Azure AD Configuration
# ==============================================================================

# NOTE: Outputs for Azure AD groups commented out because groups are not created
# by Terraform. Enable once groups are manually created or Terraform has permission.

# output "support_agents_group_id" {
#   value       = azuread_group.support_agents.object_id
#   description = "Azure AD group ID for support agents"
# }

# output "ticket_reviewers_group_id" {
#   value       = azuread_group.ticket_reviewers.object_id
#   description = "Azure AD group ID for ticket reviewers"
# }

# output "admins_group_id" {
#   value       = azuread_group.admins.object_id
#   description = "Azure AD group ID for system administrators"
# }

# ==============================================================================
# Manual Steps for Azure AD Configuration
# ==============================================================================

# After running terraform apply:
# 1. Create app registration in Azure AD
#    - Set redirect URI: https://<your-domain>/auth/callback
#    - Set application ID URI: https://<tenant-id>/ticketing-agent
#    - Add application roles (support-agent, reviewer, admin)
#
# 2. Grant API permissions:
#    - Microsoft Graph > User.Read (delegated)
#    - Azure Key Vault > user_impersonation (delegated)
#
# 3. Create service principal for the app
#
# 4. Configure conditional access policies:
#    - Require MFA for external users
#    - Block legacy authentication
#
# 5. Add users to groups:
#    - Add support team to ${local.resource_name_prefix}-support-agents
#    - Add reviewers to ${local.resource_name_prefix}-ticket-reviewers
#    - Add admins to ${local.resource_name_prefix}-admins
#
# 6. Configure JWT token claims:
#    - Include user's group memberships in ID token
#    - Set token lifetime to 1 hour
#
# See: https://learn.microsoft.com/en-us/azure/active-directory/app-objects-and-service-principals
