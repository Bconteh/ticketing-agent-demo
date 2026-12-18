# PostgreSQL Managed Identity Authentication - Implementation Summary

## Overview

The ticketing agent now connects to PostgreSQL using **Azure AD managed identity** instead of username/password. This provides:

- ✅ **Zero password management** - No secrets stored or rotated for agent database access
- ✅ **Stronger security** - Uses Azure AD tokens that expire automatically
- ✅ **Audit trail** - All database access logged to Azure AD
- ✅ **Multi-tenant ready** - Each agent instance has unique identity
- ✅ **RBAC enforcement** - Permissions managed via Azure identity

## Architecture

```
┌─ Foundry Hosted Agent ────────────────────────────────┐
│                                                       │
│  Managed Identity (Service Principal)                │
│  ├─ Client ID: <from terraform output>              │
│  ├─ Tenant ID: Azure AD tenant                       │
│  └─ Requests: Azure AD access token                  │
│                                                       │
│  Connection to PostgreSQL:                           │
│  ├─ Host: postgres-host.database.azure.com           │
│  ├─ Port: 5432                                       │
│  ├─ Database: ticketing_agent                        │
│  ├─ User: <identity-name> (from managed identity)   │
│  ├─ Password: (token from Azure AD, obtained at     │
│  │             runtime by application)              │
│  └─ SSL/TLS: Enabled (required)                      │
│                                                       │
└───────────────────────────────────────────────────────┘
         │
         │ Azure AD Token
         │ (obtained via MSAL or CLI)
         ↓
┌─ Azure AD ────────────────────────────────────────────┐
│                                                       │
│  Service Principal (Managed Identity)                │
│  ├─ Authenticates to: https://ossrdbms-aad.database.windows.net
│  ├─ Returns: Access token                            │
│  └─ Token expiry: 1 hour (auto-renewed)              │
│                                                       │
└───────────────────────────────────────────────────────┘
         │
         │ Access Token
         ↓
┌─ PostgreSQL Flexible Server ──────────────────────────┐
│                                                       │
│  Azure AD Authentication Enabled                     │
│  ├─ Verifies: Token from Azure AD                    │
│  ├─ Maps to: PostgreSQL user (agent identity name)   │
│  ├─ Applies: Row-Level Security policies             │
│  └─ Grants: SELECT on agent_execution_log, etc.      │
│                                                       │
│  User Identity: <managed-identity-name>              │
│  Permissions:                                        │
│  ├─ GRANT USAGE ON SCHEMA public                     │
│  ├─ GRANT SELECT ON runs, agent_execution_log, ...   │
│  └─ Row-Level Security enforces data isolation       │
│                                                       │
└───────────────────────────────────────────────────────┘
```

## Changes Made

### 1. Terraform Configuration (`database.tf`)

**Before:**
```hcl
# Used local PostgreSQL user with password
resource "azurerm_postgresql_flexible_server" "main" {
  # ... local user/password authentication only
}
```

**After:**
```hcl
# Enabled Azure AD authentication
resource "azurerm_postgresql_flexible_server" "main" {
  # ...
  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = true  # Keep for admin access
    tenant_id                     = data.azurerm_client_config.current.tenant_id
  }
}

# Register agent's managed identity as PostgreSQL user
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "agent" {
  server_name         = azurerm_postgresql_flexible_server.main.name
  resource_group_name = azurerm_resource_group.main.name
  login               = azurerm_user_assigned_identity.agent.name
  object_id           = azurerm_user_assigned_identity.agent.principal_id
  principal_type      = "ServicePrincipal"
}
```

### 2. Key Vault Secrets (`keyvault.tf`)

**Before:**
```hcl
# Stored app_user password in Key Vault
resource "azurerm_key_vault_secret" "app_user_password" {
  name  = "app-db-password"
  value = random_password.app_user.result
}

# Connection string with password
resource "azurerm_key_vault_secret" "postgres_connection_string" {
  value = "postgresql://app_user:${random_password.app_user.result}@..."
}
```

**After:**
```hcl
# Removed app_user_password secret
# No password needed anymore

# Connection string without password
resource "azurerm_key_vault_secret" "postgres_connection_string" {
  value = "postgresql://${azurerm_user_assigned_identity.agent.name}@..."
  # Agent authenticates using token, not password
}
```

### 3. Environment Variables (`outputs.tf`)

**Before:**
```bash
POSTGRES_USER=app_user
POSTGRES_PASSWORD=<from-keyvault>  # Required
```

**After:**
```bash
POSTGRES_USER=<identity-name>  # Managed identity name
# No POSTGRES_PASSWORD - authentication via Azure AD token
```

### 4. Database Schema (`db-schema.sql`)

**Before:**
```sql
-- Create app_user role (read-only access)
CREATE USER app_user WITH PASSWORD 'password-from-keyvault';
```

**After:**
```sql
-- Agent authenticates using Azure AD managed identity
-- The identity is registered automatically by Terraform
-- Get identity name from: terraform output postgres_agent_username
-- Then grant permissions:
GRANT USAGE ON SCHEMA public TO "${AGENT_IDENTITY}";
GRANT SELECT ON runs, agent_execution_log, ... TO "${AGENT_IDENTITY}";
```

## Configuration Steps

### Step 1: Deploy Infrastructure

```bash
cd infra/terraform
bash ../scripts/plan.sh dev
bash ../scripts/apply.sh dev terraform.plan
```

### Step 2: Retrieve Agent Identity Name

```bash
# Get the managed identity name used by agent
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
echo "Agent identity: $AGENT_IDENTITY"
```

### Step 3: Initialize Database

```bash
# Connect as admin
POSTGRES_HOST=$(terraform output -raw postgres_host)
KEYVAULT_NAME=$(terraform output -raw keyvault_name)
POSTGRES_PASSWORD=$(az keyvault secret show \
  --vault-name "$KEYVAULT_NAME" \
  --name "postgres-admin-password" \
  --query value -o tsv)

# Create schema
psql -h "$POSTGRES_HOST" \
     -U postgres_admin \
     -d ticketing_agent \
     -f infra/scripts/db-schema.sql

# Grant permissions to agent's managed identity
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
psql -h "$POSTGRES_HOST" \
     -U postgres_admin \
     -d ticketing_agent \
     -c "GRANT USAGE ON SCHEMA public TO \"${AGENT_IDENTITY}\";"
psql -h "$POSTGRES_HOST" \
     -U postgres_admin \
     -d ticketing_agent \
     -c "GRANT SELECT ON runs, agent_execution_log, approval_records, memory, audit_log, tool_execution_log TO \"${AGENT_IDENTITY}\";"
```

### Step 4: Configure Agent

Set environment variables in Foundry:

```bash
AZURE_TENANT_ID=$(terraform output -raw tenant_id)
AZURE_CLIENT_ID=$(terraform output -raw agent_identity_client_id)
POSTGRES_HOST=$(terraform output -raw postgres_host)
POSTGRES_DATABASE=$(terraform output -raw postgres_database)
POSTGRES_USER=$(terraform output -raw postgres_agent_username)
POSTGRES_SSL_MODE=require
```

### Step 5: Application Code

Application must obtain Azure AD token for PostgreSQL:

**Python Example:**
```python
from azure.identity import ManagedIdentityCredential
import psycopg2

# Get token from Azure AD
credential = ManagedIdentityCredential()
token = credential.get_token("https://ossrdbms-aad.database.windows.net/.default").token

# Connect using token
connection = psycopg2.connect(
    host=os.getenv("POSTGRES_HOST"),
    database=os.getenv("POSTGRES_DATABASE"),
    user=os.getenv("POSTGRES_USER"),
    password=token,  # Use token as password
    sslmode="require"
)
```

**Node.js Example:**
```javascript
const { DefaultAzureCredential } = require("@azure/identity");
const { Pool } = require("pg");

// Get token from Azure AD
const credential = new DefaultAzureCredential();
const token = await credential.getToken("https://ossrdbms-aad.database.windows.net/.default");

// Connect using token
const pool = new Pool({
  host: process.env.POSTGRES_HOST,
  database: process.env.POSTGRES_DATABASE,
  user: process.env.POSTGRES_USER,
  password: token.token,  // Use token as password
  ssl: true,
});
```

## Security Benefits

| Aspect | Before | After |
|--------|--------|-------|
| **Authentication** | Username + Password | Azure AD Managed Identity |
| **Secret Storage** | Key Vault | No secrets needed |
| **Secret Rotation** | Manual | Automatic (token expires hourly) |
| **Audit Trail** | PostgreSQL logs | Azure AD logs + PostgreSQL logs |
| **Access Control** | GRANT statements | RBAC + GRANT statements |
| **Multi-instance** | Shared credentials | Unique identity per instance |
| **Credential Leakage Risk** | High (password in logs/memory) | Low (token auto-expires) |

## Troubleshooting

### Agent Cannot Connect to PostgreSQL

**Error:** `FATAL: no password supplied`

**Solution:**
1. Verify managed identity is registered:
   ```bash
   az postgres flexible-server ad-admin show \
     --resource-group <rg> \
     --server-name <server>
   ```

2. Verify agent has RBAC access:
   ```bash
   az role assignment list \
     --scope /subscriptions/<id>/resourceGroups/<rg> \
     --query "[?contains(roleDefinitionName, 'Reader')]"
   ```

3. Verify token can be obtained:
   ```bash
   az account get-access-token \
     --resource-type oss-rdbms
   ```

### Permission Denied When Accessing Tables

**Error:** `ERROR: permission denied for schema public`

**Solution:**
```bash
# Grant permissions
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
psql -h "$POSTGRES_HOST" \
     -U postgres_admin \
     -d ticketing_agent \
     -c "GRANT USAGE ON SCHEMA public TO \"${AGENT_IDENTITY}\";"
```

### Row-Level Security Blocking Access

**Error:** `ERROR: new row violates row-level security policy`

**Solution:**
Application must set user context before querying:
```sql
SELECT set_config('user.current_user_id', <user-id>, FALSE);
SELECT * FROM runs;  -- RLS policy now filters to this user
```

## Verification

After deployment, verify managed identity authentication:

```bash
# 1. Check managed identity is registered
POSTGRES_HOST=$(terraform output -raw postgres_host)
az postgres flexible-server ad-admin show \
  --resource-group <rg> \
  --server-name <server>

# 2. Get Azure AD token
TOKEN=$(az account get-access-token \
  --resource-type oss-rdbms \
  --query accessToken -o tsv)

# 3. Test connection with token
AGENT_USER=$(terraform output -raw postgres_agent_username)
POSTGRES_DB=$(terraform output -raw postgres_database)
psql -h "$POSTGRES_HOST" \
     -U "$AGENT_USER" \
     -d "$POSTGRES_DB" \
     --set sslmode=require \
     -c "SELECT 1" \
     <<< "$TOKEN"

# 4. Verify data isolation (Row-Level Security)
psql -h "$POSTGRES_HOST" \
     -U "$AGENT_USER" \
     -d "$POSTGRES_DB" \
     -c "SELECT * FROM runs WHERE user_id = current_setting('user.current_user_id')"
```

## References

- [Azure AD Authentication for PostgreSQL](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/how-to-configure-sign-in-azure-ad-authentication)
- [Managed Identities in Azure](https://learn.microsoft.com/en-us/azure/active-directory/managed-identities-azure-resources/)
- [PostgreSQL Connection Pooling with Azure AD](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/how-to-connect-with-managed-identity)
- [MSAL for Python](https://github.com/AzureAD/microsoft-authentication-library-for-python)
- [Azure SDK for Node.js](https://github.com/Azure/azure-sdk-for-js)
