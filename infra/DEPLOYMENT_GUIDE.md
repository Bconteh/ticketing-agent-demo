# Infrastructure Deployment Guide

This guide walks you through deploying the ticketing agent infrastructure to Azure using Terraform.

## Prerequisites

Before starting, ensure you have:

1. **Azure Account**
   - Active Azure subscription
   - Appropriate permissions to create resources (Contributor role or higher)

2. **Tools**
   - [Azure CLI](https://docs.microsoft.com/en-us/cli/azure/install-azure-cli) (version 2.40+)
   - [Terraform](https://www.terraform.io/downloads) (version 1.0+)
   - [PostgreSQL Client](https://www.postgresql.org/download/) (`psql` command)
   - Bash shell (macOS/Linux) or Git Bash (Windows)

3. **Information to Gather**
   - Azure subscription ID: `az account show --query id -o tsv`
   - Azure AD tenant ID: `az account show --query tenantId -o tsv`
   - Your Azure AD object ID: `az ad signed-in-user show --query id -o tsv`

## Authentication Options

This guide supports two authentication methods:

### Option A: Azure CLI Authentication (Default)
- **Best for:** Local development, quick testing
- **How it works:** Terraform uses your logged-in Azure CLI credentials
- **Setup:** Just run `az login` before deploying
- **Example:** 
  ```bash
  az login
  bash infra/scripts/apply.sh dev
  ```

### Option B: Service Principal Authentication (Recommended for CI/CD)
- **Best for:** GitHub Actions, automated deployments, production
- **How it works:** Terraform uses service principal credentials from environment variables
- **Setup:** See [SERVICE_PRINCIPAL_SETUP.md](./SERVICE_PRINCIPAL_SETUP.md) for detailed instructions
- **Example:**
  ```bash
  export ARM_CLIENT_ID="<service-principal-client-id>"
  export ARM_CLIENT_SECRET="<service-principal-client-secret>"
  export ARM_TENANT_ID="<azure-tenant-id>"
  bash infra/scripts/apply.sh dev
  ```

**Choose your authentication method before proceeding to Step 1.**

## Step 1: Configure Variables

1. Navigate to the Terraform directory:
   ```bash
   cd infra/terraform
   ```

2. Copy the example variables file:
   ```bash
   cp terraform.tfvars.example terraform.tfvars
   ```

3. Edit `terraform.tfvars` and fill in your values:
   ```bash
   nano terraform.tfvars
   # or use your preferred editor
   ```

   Key variables to update:
   - `subscription_id` - Your Azure subscription ID
   - `admin_object_ids` - Your Azure AD object ID(s)
   - `environment` - dev/staging/prod
   - `location` - Azure region (default: eastus2, also: eastus, westus2, northeurope, westeurope)

4. Save and exit the editor

## Step 2: Authenticate with Azure

1. Log in to Azure:
   ```bash
   az login
   ```

2. Set your subscription (if you have multiple):
   ```bash
   az account set --subscription "your-subscription-id"
   ```

3. Verify authentication:
   ```bash
   az account show
   ```

## Step 3: Initialize Terraform

Terraform is now configured to use **local state by default** for development (zero setup needed).

**For Local Development (Recommended for Quick Start):**

```bash
# Just run terraform init - no backend configuration needed!
terraform init
```

This creates a local `terraform.tfstate` file in the current directory. Perfect for:
- Individual developers
- Testing and prototyping
- Learning Terraform

**Add to .gitignore (already done):**
```
*.tfstate
*.tfstate.*
.terraform/
.terraform.lock.hcl
```

---

## Step 4: Plan and Deploy

1. Validate your configuration:
   ```bash
   terraform validate
   ```

2. See what will be created:
   ```bash
   terraform plan -out=tfplan
   ```

3. Review the plan and apply:
   ```bash
   terraform apply tfplan
   ```

---

## Step 5: Retrieve Outputs

After successful deployment, get the connection information:

```bash
# See all outputs
terraform output

# See specific output
terraform output postgres_host
terraform output agent_identity_client_id
```

---

## (Optional) Step 6: Switch to Remote Backend for Team/CI-CD

If you're working as a team or setting up CI/CD, switch to remote state in Azure Storage:

**A. Create the remote state storage account:**
```bash
# Go back to the root infra directory
cd ..

# Create storage account for Terraform state
bash scripts/init.sh dev
```

This creates:
- Resource group: `rg-terraform-state`
- Storage account: `stterraformstate<randomsuffix>`
- Container: `tfstate`

**B. Migrate your local state to remote:**
```bash
cd terraform

# Get the storage account name
STORAGE_ACCOUNT=$(az storage account list --resource-group "rg-terraform-state" --query "[0].name" -o tsv)

# Initialize with remote backend (this will ask to migrate your state)
terraform init -backend-config="key=terraform.tfstate" \
               -backend-config="container_name=tfstate" \
               -backend-config="storage_account_name=$STORAGE_ACCOUNT" \
               -backend-config="resource_group_name=rg-terraform-state"

# Answer "yes" when asked if you want to copy existing state to new backend
# Your local terraform.tfstate will be uploaded to Azure Storage
```

**C. Verify migration was successful:**
```bash
# This should still work
terraform state list

# Your state is now in Azure Storage!
# Local terraform.tfstate is no longer used (you can delete it)
```

**D. For subsequent team members or CI/CD:**
```bash
# They just need the same terraform init command
terraform init -backend-config="key=terraform.tfstate" \
               -backend-config="container_name=tfstate" \
               -backend-config="storage_account_name=$STORAGE_ACCOUNT" \
               -backend-config="resource_group_name=rg-terraform-state"
```

---

---

## Step 6: (Optional) Deploy Infrastructure Using Scripts

If you prefer using deployment scripts instead of running Terraform commands directly:

```bash
cd infra

# Plan the deployment
bash scripts/plan.sh dev

# Review the output, then apply
bash scripts/apply.sh dev
```

The scripts provide:
- Validation checks
- Better error messages
- Automatic plan file management
- Confirmation prompts for safety

---

## Step 7: Initialize Database Schema

After infrastructure is deployed, initialize the database:

```bash
cd infra/terraform

# Retrieve connection details
POSTGRES_HOST=$(terraform output -raw postgres_host)
POSTGRES_DATABASE=$(terraform output -raw postgres_database)
KEYVAULT_NAME=$(terraform output -raw keyvault_name)
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)

# Retrieve admin password from Key Vault
POSTGRES_PASSWORD=$(az keyvault secret show \
  --vault-name "$KEYVAULT_NAME" \
  --name "postgres-admin-password" \
  --query value -o tsv)

# Apply the schema
psql -h "$POSTGRES_HOST" \
     -U "postgres_admin" \
     -d "$POSTGRES_DATABASE" \
     -f ../scripts/db-schema.sql
```

**Important:** The agent connects using Azure AD managed identity (no password needed).

---

## Step 8: Configure Foundry Hosted Agent

Using Terraform outputs, configure your Foundry hosted agent:

```bash
# Get all outputs
terraform output

# Or retrieve specific values
terraform output agent_env_vars
terraform output agent_identity_client_id
terraform output keyvault_url
```

Set these environment variables in your Foundry deployment:
```
AZURE_TENANT_ID=<tenant-id>
AZURE_CLIENT_ID=<agent-identity-client-id or service-principal-id>
AZURE_KEYVAULT_URL=<keyvault-url>
POSTGRES_HOST=<postgres-host>
POSTGRES_DATABASE=<postgres-database>
POSTGRES_USER=<postgres-username>
POSTGRES_PORT=5432
POSTGRES_SSLMODE=require
APPINSIGHTS_INSTRUMENTATIONKEY=<instrumentation-key>
ENVIRONMENT=dev
```

---

## Step 9: Verify Deployment

Check that everything was created successfully:

```bash
# List all created resources
az resource list --resource-group rg-ticketing-agent-dev --output table

# Test PostgreSQL connectivity
psql -h $(terraform output -raw postgres_host) \
     -U app_user \
     -d ticketing_agent \
     -c "\dt"
```

---

## Troubleshooting

### "terraform init" asks for backend config

**Solution:** You're using the remote backend. Use the local backend:

```bash
# Edit backend.tf and uncomment the local backend block
# Then run:
terraform init
```

### "Cannot authenticate to Azure"

**Solution:** Ensure you're logged in:

```bash
az login
az account show
```

### "PSQL connection refused"

**Solution:** Check network connectivity:

```bash
# Verify firewall rules
az postgres flexible-server firewall-rule list \
  --resource-group rg-ticketing-agent-dev \
  --server-name <server-name>

# Check agent can reach database
# (from within agent's subnet)
```

### "Key Vault access denied"

**Solution:** Verify role assignment:

```bash
# Check if managed identity has access
az role assignment list --scope <keyvault-id>

# Grant access if needed
az role assignment create \
  --role "Key Vault Secrets User" \
  --assignee <principal-id> \
  --scope <keyvault-id>
```

---

## Cleanup

To remove all resources and avoid charges:

```bash
# Plan destruction
cd infra
bash scripts/destroy.sh dev

# Or manually
cd terraform
terraform destroy
```

**Warning: This is irreversible. Ensure you have backups.**

---

## Next Steps

After successful deployment:

1. Configure CI/CD (GitHub Actions, Azure Pipelines)
2. Set up monitoring and alerts
3. Add users to Azure AD groups
4. Deploy and test the agent
5. Document operational runbooks

## References

- [Terraform Documentation](https://www.terraform.io/docs)
- [Azure Provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Azure CLI](https://docs.microsoft.com/en-us/cli/azure/reference-index)
- [PostgreSQL Flexible Server](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/)
- [Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/)

