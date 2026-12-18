# Terraform Configuration - Fixed & Ready for Development

## Status: ✅ Configuration Valid & Ready

All Terraform configuration errors have been fixed and validated.

---

## Issues Fixed

### 1. **Circular Dependency (Critical)**
- **Problem:** `azurerm_key_vault.main` had `depends_on = [azurerm_role_assignment.admin_keyvault_admin]` while the role assignment depends on the Key Vault ID
- **Solution:** Removed the reverse dependency from Key Vault
- **Result:** ✅ Dependency graph is now acyclic

### 2. **PostgreSQL Server Arguments**
- **Fixed:** `backup_before_first_backup_enabled` → Removed (unsupported)
- **Fixed:** `high_availability_enabled = true/false` → Changed to `high_availability { mode = "ZoneRedundant" / "Disabled" }`
- **Fixed:** `ssl_enforce_enabled` → Removed (unsupported)
- **Result:** ✅ PostgreSQL server configuration is valid

### 3. **Key Vault Network Configuration**
- **Problem:** `network_rules` block is not supported
- **Solution:** Changed to `network_acls` block
- **Result:** ✅ Key Vault network ACLs properly configured

### 4. **Application Insights Web Test**
- **Problem:** Missing required `configuration` argument
- **Solution:** Added XML configuration for ping test
- **Result:** ✅ Availability monitoring configured

### 5. **Monitor Diagnostic Settings**
- **Problem:** `tags` argument not supported on `azurerm_monitor_diagnostic_setting`
- **Solution:** Removed `tags = local.tags` from two diagnostic settings
- **Result:** ✅ Diagnostic settings properly configured

### 6. **PostgreSQL AD Administrator Resources**
- **Problem:** Missing required `principal_name` and `tenant_id` arguments; unsupported `login` argument
- **Solution:** 
  - Added `principal_name` (identity name for managed identity or display_name for service principal)
  - Added `tenant_id`
  - Removed `login` argument
- **Result:** ✅ Both managed identity and service principal AD registration supported

---

## Validation Status

```bash
✅ terraform validate
   Success! The configuration is valid.

✅ terraform fmt
   All files properly formatted
```

---

## Ready for Deployment

### Next Steps

1. **Configure Variables**
   ```bash
   cd infra/terraform
   cp terraform.tfvars.example terraform.tfvars
   # Edit terraform.tfvars with your Azure details
   ```

2. **Plan Infrastructure**
   ```bash
   terraform plan -out=tfplan
   ```
   
   **Note:** This takes 2-5 minutes as Terraform validates all resources against Azure provider.

3. **Review Plan Output**
   ```bash
   terraform show tfplan
   ```

4. **Apply Configuration**
   ```bash
   terraform apply tfplan
   ```

---

## Development Setup

For local development (recommended):

```bash
# 1. Authenticate with Azure
az login
az account set --subscription "<subscription-id>"

# 2. Navigate to Terraform directory
cd infra/terraform

# 3. Initialize (uses local state backend)
terraform init

# 4. Copy and edit configuration
cp terraform.tfvars.example terraform.tfvars
nano terraform.tfvars  # Add your Azure details

# 5. Plan and apply
terraform plan -out=tfplan
terraform apply tfplan
```

### Local Backend (Default)
- State file: `terraform.tfstate` (in `.gitignore`)
- No remote setup needed
- Perfect for development and testing

### Optional: Remote Backend for Teams
See `infra/DEPLOYMENT_GUIDE.md` Step 6 for switching to Azure Storage backend.

---

## Infrastructure Deployed

The Terraform configuration will create:

- **Resource Group** - Container for all resources
- **Virtual Network** - Network isolation with two subnets
  - Agent subnet (for Foundry hosted agent)
  - Database subnet (for PostgreSQL)
- **PostgreSQL Flexible Server** - Database with:
  - Azure AD authentication (managed identity + service principal support)
  - Automatic backups and geo-replication
  - Private endpoint (no public internet exposure)
- **Key Vault** - Secrets management with:
  - Service principal credentials storage
  - Admin password rotation
  - Network isolation (private endpoint)
- **Application Insights** - Monitoring with:
  - Availability tests
  - Performance metrics
  - Audit logging
- **Managed Identity** - Zero-credential auth for agent
- **Service Principal** (optional) - Alternative auth method for agent
- **Azure AD Groups** - RBAC for support-agents, ticket-reviewers, admins
- **Network Security Groups** - Firewall rules
- **Private Endpoints** - Secure Azure service connectivity
- **Private DNS Zones** - Internal name resolution

---

## Configuration Summary

| Resource | Type | Status |
|----------|------|--------|
| Resource Group | Azure | ✅ Valid |
| Virtual Network | Azure | ✅ Valid |
| Subnets (2) | Azure | ✅ Valid |
| PostgreSQL Server | Azure | ✅ Valid |
| Key Vault | Azure | ✅ Valid |
| Application Insights | Azure | ✅ Valid |
| Managed Identity | Azure | ✅ Valid |
| Service Principal (optional) | Azure AD | ✅ Valid |
| AD Groups (3) | Azure AD | ✅ Valid |
| NSGs | Azure | ✅ Valid |
| Private Endpoints | Azure | ✅ Valid |
| Private DNS Zones | Azure | ✅ Valid |
| Diagnostic Settings | Azure | ✅ Valid |

---

## Testing

### Quick Validation

```bash
# Verify syntax
terraform validate

# Check formatting
terraform fmt -recursive -check

# See what would be created (without creating)
terraform plan
```

### After Deployment

```bash
# Check PostgreSQL connectivity
POSTGRES_HOST=$(terraform output -raw postgres_host)
psql -h $POSTGRES_HOST -U postgres_admin -d ticketing_agent -c "SELECT 1"

# View Application Insights metrics
az monitor metrics list --resource /subscriptions/<id>/resourceGroups/rg-ticketing-agent-dev

# Check managed identity
az identity list --resource-group rg-ticketing-agent-dev
```

---

## Important Notes

### State Management
- **Local state** (default): `terraform.tfstate` stored locally
  - Suitable for: Individual development, testing
  - Security: Keep in `.gitignore`, never commit
  
- **Remote state** (optional): Azure Storage Account
  - Suitable for: Team collaboration, CI/CD
  - Setup: See `infra/DEPLOYMENT_GUIDE.md` Step 6

### Security
- No secrets in code ✅
- Service principal credentials stored in Key Vault ✅
- PostgreSQL uses Azure AD authentication ✅
- Private endpoints for all services ✅
- Network isolation via NSGs ✅
- Encryption at rest and in transit ✅

### Costs
- PostgreSQL Flexible Server: Varies by SKU
- Key Vault: ~$0.60/month per secret
- Application Insights: ~$2.76/month per GB
- VNet/Private Endpoints: Minimal cost
- **Dev estimate**: $50-200/month depending on database size

### Environment Variables (after deployment)

For the Foundry agent:
```bash
AZURE_TENANT_ID=<from terraform output>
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

## Troubleshooting

### "terraform plan" is slow
- **Normal:** Takes 2-5 minutes for first plan (Azure provider validation)
- **Solution:** Subsequent plans are faster. Use `-refresh=false` to skip state validation

### "Authentication failed"
```bash
# Ensure you're logged in
az login
az account show

# For service principal auth
export ARM_CLIENT_ID="<client-id>"
export ARM_CLIENT_SECRET="<client-secret>"
export ARM_TENANT_ID="<tenant-id>"
```

### "Invalid backend configuration"
- **Cause:** Using remote backend without setup
- **Solution:** Use local backend (default) or run Step 6 of DEPLOYMENT_GUIDE.md

### "PSQL connection refused"
- **Cause:** Network isolation - PostgreSQL has private endpoint only
- **Solution:** Connect from within the VNet or via Azure Bastion

---

## Files Modified

| File | Changes |
|------|---------|
| `infra/terraform/keyvault.tf` | Removed circular dependency; fixed network_acls block |
| `infra/terraform/database.tf` | Fixed PostgreSQL arguments; removed unsupported parameters |
| `infra/terraform/appinsights.tf` | Added configuration XML to web test |
| `infra/terraform/security.tf` | Removed tags from diagnostic settings |
| `infra/terraform/backend.tf` | Clarified local vs remote backend setup |
| `.gitignore` | Added Terraform state files |

---

## References

- [Terraform Azure Provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [PostgreSQL Flexible Server](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/postgresql_flexible_server)
- [Key Vault](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/key_vault)
- [Application Insights](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs/resources/application_insights)

---

**Last Updated:** December 17, 2024
**Status:** ✅ Ready for Development
