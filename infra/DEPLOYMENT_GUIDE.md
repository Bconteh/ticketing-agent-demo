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

## Step 3: Initialize Terraform Backend

For production environments, use a remote backend for state management:

```bash
bash ../scripts/init.sh dev
```

This script will:
- Create a resource group for state storage
- Create a storage account for Terraform state
- Configure versioning and soft delete for backup/recovery
- Initialize the Terraform backend

For development, you can use local state:
```bash
terraform init
```

## Step 4: Plan Infrastructure Deployment

Review what Terraform will create:

```bash
bash ../scripts/plan.sh dev
```

This command will:
1. Initialize Terraform (if not already done)
2. Validate the configuration
3. Generate a plan showing all resources
4. Display a summary of changes (creates/updates/deletes)
5. Save the plan to `terraform.plan`

**Review the output carefully.** Make sure the resources match your expectations.

## Step 5: Apply Infrastructure Deployment

Deploy the infrastructure:

```bash
bash ../scripts/apply.sh dev terraform.plan
```

This command will:
1. Display the plan summary again
2. Ask for confirmation (additional confirmation for production)
3. Create all resources in Azure
4. Display the outputs (endpoint URLs, connection strings, etc.)
5. Save outputs to `.terraform.outputs.env`

**This step creates real Azure resources and will incur costs.**

Deployment typically takes 10-20 minutes. You can monitor progress in the Azure Portal.

## Step 6: Initialize Database Schema

After infrastructure is deployed, initialize the database:

```bash
# Source the Terraform outputs
source .terraform.outputs.env

# Or manually set connection details
POSTGRES_HOST=$(terraform output -raw postgres_host)
POSTGRES_PORT=5432
POSTGRES_DATABASE=$(terraform output -raw postgres_database)
POSTGRES_USER=postgres_admin
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)

# Retrieve the admin password from Key Vault
KEYVAULT_NAME=$(terraform output -raw keyvault_name)
POSTGRES_PASSWORD=$(az keyvault secret show \
  --vault-name "$KEYVAULT_NAME" \
  --name "postgres-admin-password" \
  --query value -o tsv)

# Connect and initialize schema (using admin credentials)
psql -h "$POSTGRES_HOST" \
     -U "$POSTGRES_USER" \
     -d "$POSTGRES_DATABASE" \
     -f ../scripts/db-schema.sql

# Grant permissions to agent's managed identity
AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
psql -h "$POSTGRES_HOST" \
     -U "$POSTGRES_USER" \
     -d "$POSTGRES_DATABASE" \
     -c "GRANT USAGE ON SCHEMA public TO \"${AGENT_IDENTITY}\";"
psql -h "$POSTGRES_HOST" \
     -U "$POSTGRES_USER" \
     -d "$POSTGRES_DATABASE" \
     -c "GRANT SELECT ON runs, agent_execution_log, approval_records, memory, audit_log, tool_execution_log TO \"${AGENT_IDENTITY}\";"

# Verify tables were created
psql -h "$POSTGRES_HOST" \
     -U "$POSTGRES_USER" \
     -d "$POSTGRES_DATABASE" \
     -c "\dt"
```

**Important:** The agent connects to PostgreSQL using Azure AD managed identity, not a password. The managed identity is automatically registered as a PostgreSQL user by Terraform.


## Step 7: Retrieve Sensitive Configuration

Get values to configure the hosted agent:

```bash
# Display all outputs
terraform output

# Get specific values
KEYVAULT_URL=$(terraform output -raw keyvault_url)
POSTGRES_HOST=$(terraform output -raw postgres_host)
APPINSIGHTS_KEY=$(terraform output -raw appinsights_instrumentation_key)
AGENT_CLIENT_ID=$(terraform output -raw agent_identity_client_id)
```

Store these securely for Foundry configuration.

## Step 8: Configure Foundry Hosted Agent

Using the values from Step 7, configure your Foundry hosted agent:

1. Set environment variables in Foundry deployment:
   ```
   AZURE_TENANT_ID=<from terraform output>
   AZURE_CLIENT_ID=<agent_identity_client_id>
   AZURE_KEYVAULT_URL=<keyvault_url>
   POSTGRES_HOST=<postgres_host>
   POSTGRES_PORT=5432
   POSTGRES_DATABASE=<postgres_database>
   POSTGRES_USER=<postgres_agent_username>  # Managed identity name
   POSTGRES_SSL_MODE=require
   POSTGRES_SSLMODE=require
   APPINSIGHTS_INSTRUMENTATIONKEY=<appinsights_key>
   ENVIRONMENT=dev
   ```
   
   **Note:** No `POSTGRES_PASSWORD` needed - agent authenticates using Azure AD managed identity.

2. Configure agent to use managed identity token:
   - The agent's managed identity is automatically configured by Azure
   - PostgreSQL will accept Azure AD tokens for authentication
   - Application code should obtain token via Azure SDK and use in connection string

3. Inject agent into the VNet:
   ```bash
   agent_subnet_id=$(terraform output -raw agent_subnet_id)
   # Use in Foundry configuration
   ```

4. Register agent with Foundry and deploy

## Verifying Deployment

After deployment, verify everything is working:

```bash
# Check resources were created
az resource list --resource-group rg-ticketing-agent-dev --output table

# Test database connectivity
psql -h $POSTGRES_HOST -U app_user -d ticketing_agent -c "SELECT 1"

# View infrastructure costs
az billing subscription list

# Monitor logs and metrics
az monitor metrics list --resource /subscriptions/<id>/resourceGroups/rg-ticketing-agent-dev
```

## Troubleshooting

### Terraform errors during plan or apply

```bash
# Enable debug logging
export TF_LOG=DEBUG
terraform apply

# Validate configuration
terraform validate

# Format check
terraform fmt -recursive
```

### Database connection fails

```bash
# Check firewall rules
az postgres flexible-server firewall-rule list \
  --resource-group rg-ticketing-agent-dev \
  --server-name <server-name>

# Check network security groups
az network nsg rule list \
  --resource-group rg-ticketing-agent-dev \
  --nsg-name <nsg-name>
```

### Key Vault access denied

```bash
# Verify RBAC role assignment
az role assignment list \
  --scope /subscriptions/<id>/resourceGroups/rg-ticketing-agent-dev \
  --query "[?principalName=='<principal-id>']"

# Grant access to Key Vault
az role assignment create \
  --role "Key Vault Secrets User" \
  --assignee <principal-id> \
  --scope <keyvault-id>
```

## Cleanup

To remove all resources and avoid ongoing charges:

```bash
# Plan destruction
bash ../scripts/destroy.sh dev

# Fully remove resource group (if cleanup script didn't)
az group delete --name rg-ticketing-agent-dev --yes
```

**Warning: This action is irreversible. Ensure you have backups of important data.**

## Next Steps

After successful deployment:

1. **Configure CI/CD**: Set up GitHub Actions or Azure Pipelines to auto-deploy on code changes
2. **Set up monitoring**: Configure alerts in Application Insights for failures/timeouts
3. **Enable backups**: Verify PostgreSQL backup configuration
4. **User setup**: Add users to Azure AD groups (support-agents, ticket-reviewers, admins)
5. **Test workflows**: Deploy the agent and test end-to-end ticket processing
6. **Document**: Create runbooks for common operational tasks

## References

- [Terraform Documentation](https://www.terraform.io/docs)
- [Azure Provider for Terraform](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Azure CLI Reference](https://docs.microsoft.com/en-us/cli/azure/reference-index)
- [PostgreSQL Flexible Server](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/)
- [Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/)
