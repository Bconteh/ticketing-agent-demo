# Infrastructure as Code for Multi-Agent Ticketing System
# Pre-deployment resources using Terraform

This folder contains infrastructure resources that must be created BEFORE deploying the agent.

## Directory Structure

```
infra/
├── terraform/
│   ├── main.tf                 # Main infrastructure resources
│   ├── variables.tf            # Input variables
│   ├── outputs.tf              # Output values
│   ├── terraform.tfvars        # Variable values (create locally)
│   ├── backend.tf              # State management
│   ├── identity.tf             # Managed identity & RBAC
│   ├── keyvault.tf             # Key Vault & secrets
│   ├── database.tf             # PostgreSQL database
│   ├── appinsights.tf          # Application Insights
│   ├── auth.tf                 # Authentication & authorization
│   └── security.tf             # Network security
├── scripts/
│   ├── init.sh                 # Initialize Terraform
│   ├── plan.sh                 # Plan infrastructure
│   ├── apply.sh                # Apply infrastructure
│   ├── destroy.sh              # Destroy infrastructure
│   └── db-schema.sql           # Database schema
└── README.md                   # Documentation

```

## Setup Steps

1. **Prerequisites**
   - Azure CLI installed: `az login`
   - Terraform installed: `terraform version`
   - Appropriate Azure permissions

2. **Initialize Terraform**
   ```bash
   cd infra/terraform
   bash ../scripts/init.sh
   ```

3. **Review Configuration**
   - Edit `terraform.tfvars` with your values
   - Review security settings
   - Verify resource names and regions

4. **Plan Infrastructure**
   ```bash
   bash ../scripts/plan.sh
   ```

5. **Apply Infrastructure**
   ```bash
   bash ../scripts/apply.sh
   ```

6. **Retrieve Outputs**
   ```bash
   terraform output
   ```

## What Gets Created

### 1. Managed Identity
- System-assigned identity for hosted agent
- RBAC role assignments for minimum permissions
- Access to Key Vault, PostgreSQL, App Insights only

### 2. Key Vault
- Stores secrets not suitable for managed identity
- Database credentials
- API keys
- Encryption keys
- Automatic backup and purge protection

### 3. PostgreSQL Database
- Multi-use database with SSL/TLS enforced
- Private endpoint for agent access
- VNet integration
- Backup retention (7+ days)
- User isolation with row-level security (future)

### 4. Application Insights
- Logs agent execution and telemetry
- No secrets in logs (filtered)
- Performance monitoring
- Alert rules configured

### 5. Authentication & Authorization
- Azure AD integration ready
- User isolation policies
- RBAC for Terraform resources

### 6. Network Security
- Private endpoints for database
- VNet security groups
- SSL/TLS everywhere

## Security Features

✓ No secrets in code (all in Key Vault)
✓ Managed identity for agent (no credentials)
✓ Principle of least privilege (minimal RBAC)
✓ Encrypted secrets at rest and in transit
✓ Audit logging for compliance
✓ User data isolation
✓ No sensitive text in logs

## Configuration Files

### terraform.tfvars (Create locally, don't commit)
```hcl
# Azure subscription and location
subscription_id = "your-subscription-id"
resource_group  = "rg-ticketing-agent"
location        = "eastus2"

# Environment
environment = "dev"  # dev, staging, prod

# Database
postgres_version = "14"
postgres_sku    = "B_Standard_B1ms"  # dev: B1ms, prod: D_Standard_D4s_v3
postgres_storage_mb = 32768  # 32GB

# Key Vault
keyvault_purge_on_delete = false  # true in dev, false in prod

# App Insights
app_insights_retention_days = 30  # 30 in dev, 90+ in prod

# Network
vnet_address_space      = ["10.0.0.0/16"]
database_subnet_prefix  = "10.0.1.0/24"
agent_subnet_prefix     = "10.0.2.0/24"
```

## Common Tasks

### View Infrastructure Status
```bash
terraform state list
terraform state show aws_resource_group.main
```

### Update a Resource
```bash
# Edit terraform file
nano main.tf

# Plan changes
bash ../scripts/plan.sh

# Apply changes
bash ../scripts/apply.sh
```

### Rotate Secrets
```bash
# Update in Key Vault
az keyvault secret set --vault-name <vault-name> \
  --name <secret-name> --value <new-value>

# Terraform doesn't need changes
```

### Destroy Everything
```bash
bash ../scripts/destroy.sh
```

## Troubleshooting

### "Subscription not found"
```bash
az account list
az account set --subscription <id>
terraform init
```

### "Key Vault access denied"
```bash
# Check RBAC role assignment
az role assignment list --assignee <identity-id>

# May need owner to grant permissions
```

### "Database connection failed"
```bash
# Check firewall rules
az postgres server firewall-rule list --resource-group <rg> --server-name <server>

# Check private endpoint
az network private-endpoint list --resource-group <rg>
```

## Post-Deployment

After infrastructure is created:

1. **Retrieve connection strings**
   ```bash
   terraform output postgres_connection_string
   terraform output keyvault_uri
   terraform output appinsights_key
   ```

2. **Configure agent environment**
   - Set POSTGRES_* environment variables
   - Set AZURE_KEYVAULT_URL
   - Set APPINSIGHTS_INSTRUMENTATIONKEY

3. **Test connectivity**
   ```bash
   psql $(terraform output -raw postgres_connection_string)
   ```

4. **Deploy agent**
   ```bash
   cd ../..
   azd deploy
   ```

## Production Checklist

- [ ] Terraform state backed up and secured (remote backend)
- [ ] Key Vault purge protection enabled
- [ ] PostgreSQL backups configured
- [ ] Application Insights retention set appropriately
- [ ] RBAC roles reviewed and minimal
- [ ] Network security groups configured
- [ ] SSL/TLS certificates installed
- [ ] Monitoring and alerts configured
- [ ] Disaster recovery plan documented
- [ ] Secrets rotation schedule established

## Support

For issues:
1. Check Terraform logs: `terraform plan -var-file=terraform.tfvars`
2. Check Azure logs: `az monitor activity-log list --resource-group <rg>`
3. Verify permissions: `az role assignment list --assignee <user>`

## References

- [Terraform Azure Provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Azure Managed Identity](https://docs.microsoft.com/en-us/azure/active-directory/managed-identities-azure-resources/)
- [Key Vault Best Practices](https://docs.microsoft.com/en-us/azure/key-vault/general/best-practices)
- [PostgreSQL Security](https://docs.microsoft.com/en-us/azure/postgresql/concepts-security)
