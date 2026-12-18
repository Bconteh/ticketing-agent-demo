# Service Principal Setup Guide

This guide explains how to create and configure Azure service principals for:
1. **Terraform Provisioning** - for deploying infrastructure via CI/CD
2. **Agent Authentication** - for the ticketing agent to access Azure resources and PostgreSQL

---

## Table of Contents

- [Overview](#overview)
- [Creating a Service Principal](#creating-a-service-principal)
- [Terraform Service Principal Setup](#terraform-service-principal-setup)
- [Agent Service Principal Setup](#agent-service-principal-setup)
- [Environment Variables](#environment-variables)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)

---

## Overview

### Service Principal vs Managed Identity

| Aspect | Service Principal | Managed Identity |
|--------|-------------------|------------------|
| **What it is** | Azure AD application with credentials | Azure-managed identity auto-created by Azure |
| **Credentials** | Client ID + Client Secret | Automatic token from Azure metadata service |
| **Management** | Manual (you create in Azure AD) | Automatic (created by Azure) |
| **Best for** | CI/CD, local development, multi-tenant | Production hosted services, long-lived agents |
| **Credential Rotation** | Manual | Automatic |

### Two Service Principal Scenarios

1. **Terraform Service Principal** (Provisioning)
   - Used by Terraform to create Azure resources
   - Needs Contributor role on the subscription
   - Credentials stored in GitHub Secrets or CI/CD system
   - Recommended for CI/CD pipelines

2. **Agent Service Principal** (Runtime)
   - Used by the ticketing agent at runtime
   - Needs specific roles: Key Vault Reader, PostgreSQL AD auth
   - Credentials stored in Key Vault
   - Alternative to managed identity for the hosted agent

---

## Creating a Service Principal

### Method 1: Azure CLI (Recommended)

```bash
# 1. Create the service principal
az ad sp create-for-rbac \
  --name "ticketing-agent-terraform" \
  --role Contributor \
  --scopes /subscriptions/<SUBSCRIPTION_ID>
```

**Output Example:**
```json
{
  "appId": "12345678-1234-1234-1234-123456789012",
  "displayName": "ticketing-agent-terraform",
  "password": "abcd~EFG-hijklmnopqrstuvwxyz1234567",
  "tenant": "87654321-4321-4321-4321-210987654321"
}
```

Save these values securely:
- `appId` = **Client ID**
- `password` = **Client Secret**
- `tenant` = **Tenant ID**

### Method 2: Azure Portal

1. Navigate to **Azure Active Directory** → **App registrations**
2. Click **New registration**
3. Enter name: `ticketing-agent-terraform`
4. Click **Register**
5. Copy the **Application (client) ID**
6. Go to **Certificates & secrets**
7. Click **New client secret**
8. Copy the **Value** (this is your secret; you can't see it again)

### Method 3: Terraform (Optional)

Create a service principal using Terraform itself:

```hcl
resource "azuread_application" "terraform" {
  display_name = "ticketing-agent-terraform"
}

resource "azuread_service_principal" "terraform" {
  application_id = azuread_application.terraform.application_id
}

resource "azuread_service_principal_password" "terraform" {
  service_principal_id = azuread_service_principal.terraform.id
  end_date_relative    = "8760h"  # 1 year
}

# Output the credentials (store securely!)
output "terraform_sp_client_id" {
  value = azuread_application.terraform.application_id
}

output "terraform_sp_client_secret" {
  value     = azuread_service_principal_password.terraform.value
  sensitive = true
}
```

---

## Terraform Service Principal Setup

### Step 1: Create the Service Principal

```bash
# Replace <SUBSCRIPTION_ID> with your Azure subscription ID
SUBSCRIPTION_ID=$(az account show --query id -o tsv)

az ad sp create-for-rbac \
  --name "ticketing-agent-terraform" \
  --role Contributor \
  --scopes /subscriptions/$SUBSCRIPTION_ID
```

This outputs:
- `appId` = **ARM_CLIENT_ID**
- `password` = **ARM_CLIENT_SECRET**
- `tenant` = **ARM_TENANT_ID**

### Step 2: Store Credentials in GitHub Secrets

For CI/CD pipelines using GitHub Actions:

1. Go to your GitHub repository
2. Navigate to **Settings** → **Secrets and variables** → **Actions**
3. Create these secrets:
   - `AZURE_TERRAFORM_CLIENT_ID` = appId
   - `AZURE_TERRAFORM_CLIENT_SECRET` = password
   - `AZURE_TENANT_ID` = tenant
   - `AZURE_SUBSCRIPTION_ID` = your subscription ID

### Step 3: Configure GitHub Actions Workflow

```yaml
name: Deploy Infrastructure

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  terraform:
    runs-on: ubuntu-latest
    env:
      ARM_CLIENT_ID: ${{ secrets.AZURE_TERRAFORM_CLIENT_ID }}
      ARM_CLIENT_SECRET: ${{ secrets.AZURE_TERRAFORM_CLIENT_SECRET }}
      ARM_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      ARM_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
    steps:
      - uses: actions/checkout@v3
      - uses: hashicorp/setup-terraform@v2
      - run: terraform init
      - run: terraform plan
      - run: terraform apply -auto-approve
```

### Step 4: Local Development with Service Principal

```bash
# Set environment variables
export ARM_CLIENT_ID="12345678-1234-1234-1234-123456789012"
export ARM_CLIENT_SECRET="abcd~EFG-hijklmnopqrstuvwxyz1234567"
export ARM_TENANT_ID="87654321-4321-4321-4321-210987654321"
export ARM_SUBSCRIPTION_ID="$(az account show --query id -o tsv)"

# Or add to your shell profile (~/.bashrc, ~/.zshrc, etc.)
# Be careful not to commit these to version control!

# Initialize and deploy
bash infra/scripts/init.sh dev
bash infra/scripts/plan.sh dev
bash infra/scripts/apply.sh dev
```

### Step 5: Verify Terraform Service Principal

```bash
# Test the service principal authentication
az login --service-principal -u $ARM_CLIENT_ID -p $ARM_CLIENT_SECRET --tenant $ARM_TENANT_ID

# Check the account
az account show

# Log out when done
az logout
```

---

## Agent Service Principal Setup

This is an **alternative** to managed identity for agent authentication to PostgreSQL and Azure services.

### Step 1: Decide on Authentication Method

In `terraform.tfvars`, set:

```hcl
# Option A: Use Managed Identity (default, recommended for hosted agents)
agent_service_principal_enabled = false

# Option B: Use Service Principal
agent_service_principal_enabled = true
agent_service_principal_client_id = "12345678-1234-1234-1234-123456789012"
agent_service_principal_client_secret = "abcd~EFG-hijklmnopqrstuvwxyz1234567"
```

### Step 2: Create Agent Service Principal (If Using Option B)

```bash
# Create a separate service principal for the agent
az ad sp create-for-rbac \
  --name "ticketing-agent-runtime" \
  --role "Key Vault Secrets User" \
  --scopes /subscriptions/$SUBSCRIPTION_ID
```

### Step 3: Deploy with Terraform

When you deploy Terraform with `agent_service_principal_enabled = true`:

1. Terraform creates the service principal in Azure AD
2. Terraform registers it with PostgreSQL as a database user
3. Terraform stores credentials in Key Vault
4. The agent uses these credentials at runtime

```bash
# Deploy with service principal authentication
bash infra/scripts/apply.sh dev
```

### Step 4: Configure Agent Environment Variables

After deployment, Terraform outputs the required environment variables:

```bash
# See the output
terraform output agent_env_vars

# Example output for service principal:
# {
#   "AUTHENTICATION_METHOD" = "service-principal"
#   "AZURE_CLIENT_ID" = "12345678-1234-1234-1234-123456789012"
#   "POSTGRES_HOST" = "ps-ticketing-agent-dev.postgres.database.azure.com"
#   "POSTGRES_USER" = "agent-service-principal"
#   "POSTGRES_DATABASE" = "ticketing_agent"
#   ...
# }
```

### Step 5: Retrieve Credentials from Key Vault

The agent needs the client secret from Key Vault at runtime:

```bash
# Get the client secret from Key Vault
KEYVAULT_NAME="kv-ticketing-agent-dev"

az keyvault secret show \
  --vault-name $KEYVAULT_NAME \
  --name "agent-sp-client-secret" \
  --query value -o tsv
```

---

## Environment Variables

### For Terraform Provisioning

Set these before running Terraform:

```bash
# Service Principal credentials for Terraform provider
export ARM_CLIENT_ID="<service-principal-client-id>"
export ARM_CLIENT_SECRET="<service-principal-client-secret>"
export ARM_TENANT_ID="<azure-tenant-id>"
export ARM_SUBSCRIPTION_ID="<azure-subscription-id>"

# Or in terraform.tfvars (not recommended for secrets)
terraform_service_principal_client_id     = "..."
terraform_service_principal_client_secret = "..."  # Use env var instead!
terraform_tenant_id                       = "..."
```

### For Agent Runtime (Service Principal Auth)

Set these in the hosted agent configuration:

```bash
# Service Principal credentials for agent
AZURE_TENANT_ID="<azure-tenant-id>"
AZURE_CLIENT_ID="<agent-service-principal-client-id>"
POSTGRES_HOST="<database-host>.postgres.database.azure.com"
POSTGRES_USER="agent-service-principal"
POSTGRES_DATABASE="ticketing_agent"
POSTGRES_PORT="5432"
POSTGRES_SSLMODE="require"

# Secret should be retrieved from Key Vault, not set as env var
# In your agent code, fetch it at startup:
# client_secret = await key_vault_client.get_secret("agent-sp-client-secret")
```

---

## Verification

### Verify Terraform Service Principal

```bash
# 1. Test the service principal can authenticate
az login --service-principal \
  -u "$ARM_CLIENT_ID" \
  -p "$ARM_CLIENT_SECRET" \
  --tenant "$ARM_TENANT_ID"

# 2. Verify subscription access
az account show

# 3. Verify role assignment
az role assignment list \
  --assignee "$ARM_CLIENT_ID" \
  --scope /subscriptions/$ARM_SUBSCRIPTION_ID

# 4. Log out
az logout
```

### Verify Agent Service Principal

```bash
# 1. Check if service principal exists in Azure AD
az ad sp list --filter "displayName eq 'agent-service-principal'"

# 2. Verify PostgreSQL can authenticate with it
psql -h "<database-host>" \
     -U "agent-service-principal" \
     -d "ticketing_agent" \
     --command "SELECT current_user;"

# 3. Verify Key Vault access
az keyvault secret show \
  --vault-name "kv-ticketing-agent-dev" \
  --name "agent-sp-client-secret"

# 4. Verify PostgreSQL role exists
psql -h "<database-host>" \
     -U "postgres_admin" \
     -d "ticketing_agent" \
     --command "SELECT * FROM pg_roles WHERE rolname = 'agent-service-principal';"
```

### Verify Terraform Output

```bash
# View service principal configuration in Terraform output
terraform output agent_service_principal_config

# Example output:
# {
#   "client_id" = "12345678-1234-1234-1234-123456789012"
#   "enabled" = true
#   "keyvault_secret_id" = "agent-sp-client-id"
#   "keyvault_secret_secret" = "agent-sp-client-secret"
#   "postgres_object_id" = "87654321-4321-4321-4321-210987654321"
#   "postgres_user" = "agent-service-principal"
# }
```

---

## Troubleshooting

### "InvalidClientId" Error

**Problem:** Service principal authentication fails with "InvalidClientId"

**Solutions:**
1. Verify the client ID is correct:
   ```bash
   az ad app show --id "$ARM_CLIENT_ID"
   ```

2. Check if the service principal has expired credentials:
   ```bash
   az ad sp credential list --id "$ARM_CLIENT_ID"
   ```

3. Renew the credentials if expired:
   ```bash
   az ad sp create-for-rbac --name "ticketing-agent-terraform" --role Contributor
   ```

### "InvalidClientSecret" Error

**Problem:** Authentication fails with "InvalidClientSecret"

**Solutions:**
1. Verify the client secret is correct (copy the entire string without whitespace)
2. Check the secret hasn't expired:
   ```bash
   az ad sp credential list --id "$ARM_CLIENT_ID" --query "[].endDate"
   ```

3. Create a new secret if expired:
   ```bash
   az ad app credential reset --id "$ARM_CLIENT_ID"
   ```

### "Authorization_RequestDenied" Error

**Problem:** Service principal doesn't have permission to perform an action

**Solutions:**
1. Verify role assignment:
   ```bash
   az role assignment list --assignee "$ARM_CLIENT_ID"
   ```

2. Add missing role:
   ```bash
   az role assignment create \
     --role Contributor \
     --assignee-object-id "$(az ad sp show --id $ARM_CLIENT_ID --query id -o tsv)" \
     --scope /subscriptions/$ARM_SUBSCRIPTION_ID
   ```

### "Database user not found" Error (PostgreSQL)

**Problem:** Agent can't connect to PostgreSQL as the service principal

**Solutions:**
1. Verify the service principal is registered as a PostgreSQL user:
   ```bash
   psql -h "<database-host>" \
        -U "postgres_admin" \
        -d "ticketing_agent" \
        --command "\du"
   ```

2. If missing, run the registration command:
   ```bash
   az postgres flexible-server ad-admin create \
     --server-name "ps-ticketing-agent-dev" \
     --resource-group "rg-ticketing-agent-dev" \
     --display-name "agent-service-principal" \
     --object-id "<service-principal-object-id>"
   ```

### "Client secret not found in Key Vault" Error

**Problem:** Agent can't retrieve the secret from Key Vault

**Solutions:**
1. Verify the secret exists:
   ```bash
   az keyvault secret list --vault-name "kv-ticketing-agent-dev"
   ```

2. Check the agent's Key Vault access policy:
   ```bash
   az keyvault show --name "kv-ticketing-agent-dev" --query properties.accessPolicies
   ```

3. Grant access if missing:
   ```bash
   az keyvault set-policy \
     --name "kv-ticketing-agent-dev" \
     --object-id "<agent-service-principal-object-id>" \
     --secret-permissions get list
   ```

### "Terraform provider initialization failed"

**Problem:** Terraform can't authenticate with the service principal

**Solutions:**
1. Verify all environment variables are set:
   ```bash
   echo "Client ID: $ARM_CLIENT_ID"
   echo "Tenant: $ARM_TENANT_ID"
   echo "Subscription: $ARM_SUBSCRIPTION_ID"
   ```

2. Test authentication manually:
   ```bash
   az login --service-principal \
     -u "$ARM_CLIENT_ID" \
     -p "$ARM_CLIENT_SECRET" \
     --tenant "$ARM_TENANT_ID"
   ```

3. If using GitHub Secrets, verify they're set correctly:
   ```bash
   # In your GitHub Actions workflow
   - run: echo "Client ID: ${{ secrets.AZURE_TERRAFORM_CLIENT_ID }}"
   ```

---

## Security Best Practices

### For Terraform Service Principal

1. **Store secrets in GitHub Secrets**, not in code or terraform.tfvars
2. **Rotate credentials regularly** (at least annually):
   ```bash
   az ad sp credential reset --id "$ARM_CLIENT_ID"
   ```

3. **Use specific roles** instead of Contributor if possible:
   ```bash
   az role assignment create \
     --role "Resource Group Contributor" \
     --assignee-object-id "$ARM_CLIENT_ID" \
     --scope /subscriptions/$ARM_SUBSCRIPTION_ID/resourceGroups/rg-ticketing-agent-dev
   ```

4. **Monitor usage** in Azure Activity Log

### For Agent Service Principal

1. **Store secrets in Key Vault**, not in environment variables
2. **Grant minimal permissions** (only what the agent needs)
3. **Use expiring credentials** with automatic rotation in Key Vault
4. **Audit access** via Azure Activity Log and PostgreSQL audit logs

### General

1. **Never commit secrets** to version control
2. **Use `.gitignore`** to exclude `.tfvars` files:
   ```
   *.tfvars
   *.tfvars.json
   secrets.txt
   .env
   ```

3. **Use GitHub branch protection rules** to prevent direct pushes to main
4. **Enable GitHub Code Scanning** to detect secrets in commits
5. **Use Azure Key Vault** for all long-term credentials

---

## Migration: Managed Identity → Service Principal

If you need to switch from managed identity to service principal:

1. **Create the agent service principal** (see "Creating a Service Principal" above)

2. **Update terraform.tfvars:**
   ```hcl
   agent_service_principal_enabled        = true
   agent_service_principal_client_id      = "<new-sp-client-id>"
   agent_service_principal_client_secret  = "<new-sp-client-secret>"
   ```

3. **Plan and apply:**
   ```bash
   bash infra/scripts/plan.sh dev
   bash infra/scripts/apply.sh dev
   ```

4. **Update agent configuration** to use the new environment variables

5. **Test the agent** with the new credentials

6. **Verify managed identity is removed** (if no longer needed)

---

## Appendix: Reference Commands

```bash
# List all service principals
az ad sp list --all

# Get details of a service principal
az ad sp show --id "<client-id>"

# List credentials/secrets for a service principal
az ad sp credential list --id "<client-id>"

# Create a new credential (secret) for a service principal
az ad sp credential reset --id "<client-id>"

# Delete a credential
az ad sp credential delete --id "<client-id>" --key-id "<key-id>"

# View role assignments for a service principal
az role assignment list --assignee "<client-id>"

# Create a role assignment
az role assignment create --role "Role Name" --assignee "<client-id>" --scope "<scope>"

# Delete a service principal
az ad sp delete --id "<client-id>"
```

---

**Last Updated:** 2024
**Maintained By:** Platform Team
