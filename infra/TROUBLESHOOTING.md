# Terraform Deployment Troubleshooting Guide

This guide covers common issues encountered during infrastructure deployment and their solutions.

## Zone Configuration Errors

### Error: "zone can only be changed when exchanged with high_availability.0.standby_availability_zone"

**Root Cause:**
- PostgreSQL server was created with a zone configuration that conflicts with the current Terraform configuration
- The `high_availability` block is conditional (only in production), causing zone conflicts during updates
- Existing server may have been created without proper zone delegation

**Solution:**
Destroy and recreate the PostgreSQL server:

```bash
# 1. Destroy only the PostgreSQL server
terraform destroy -target=azurerm_postgresql_flexible_server.main -auto-approve

# Wait for destruction to complete (2-5 minutes)

# 2. Verify destruction
az postgres flexible-server list --resource-group rg-ticketing-agent-dev

# 3. Recreate the server
terraform plan -out=tfplan
terraform apply tfplan
```

**Why This Works:**
- Fresh PostgreSQL server respects the conditional HA configuration
- Dev environment (environment=dev): Single zone, no HA
- Prod environment (environment=prod): Zone-redundant HA with zones 1 and 2
- No zone conflicts because server starts fresh

**Prevention:**
- Always use `terraform plan -out=tfplan` before `apply`
- For dev environments, never enable high availability
- Keep environment variable consistent (dev vs prod)

---

## Private Endpoint Errors

### Error: "PrivateEndpointFeatureNotSupportedOnServer"

**Root Cause:**
- PostgreSQL server was created before subnet delegation was configured
- Azure Private Link requires the subnet to have proper `Microsoft.DBforPostgreSQL/flexibleServers` delegation
- Existing servers cannot retroactively support private endpoints

**Solution Options:**

**Option A: Disable Private Endpoints (Fastest for Dev)**
```hcl
# terraform.tfvars
enable_private_endpoint = false
```
- Uses firewall rules instead
- PostgreSQL accessible via firewall rules
- Acceptable for development environments

**Option B: Recreate Server with PE Support (Recommended for Prod)**
```bash
# 1. Destroy PostgreSQL server
terraform destroy -target=azurerm_postgresql_flexible_server.main -auto-approve

# 2. Update configuration
# terraform.tfvars
enable_private_endpoint = true

# 3. Recreate
terraform plan -out=tfplan
terraform apply tfplan
```

---

## Key Vault Firewall Errors

### Error: "ForbiddenByFirewall - Client address is not authorized"

**Root Cause:**
- Key Vault network ACL is too restrictive
- Terraform is running from an IP that's not whitelisted
- For development, default_action is "Allow" only when `client_ip_address` is empty

**Solution:**

**For Development (Easiest):**
```hcl
# terraform.tfvars
environment        = "dev"
client_ip_address  = ""  # Leave empty to allow all IPs in dev
```

**For Development (More Secure):**
```bash
# Get your public IP
curl -s https://api.ipify.org
# Output: 67.243.115.113

# terraform.tfvars
environment        = "dev"
client_ip_address  = "67.243.115.113"
```

**For Production (Required):**
```hcl
# terraform.tfvars
environment        = "prod"
client_ip_address  = "1.2.3.4"  # Must specify allowed IPs
```

---

## PostgreSQL Configuration Errors

### Error: "Server parameter 'rls.enable' is invalid in PostgreSQL version '16'"

**Root Cause:**
- PostgreSQL 16 doesn't support `rls.enable` or `wal.level` as server parameters
- These must be configured at the database/table level, not server level
- Terraform tried to set them as server configurations

**Solution:**
Removed from Terraform. Configure in `db-schema.sql` instead:

```sql
-- Enable RLS per table
CREATE TABLE users (...);
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
CREATE POLICY user_isolation ON users USING (created_by = current_user_id());

-- If logical replication is needed
ALTER SYSTEM SET wal_level = logical;
SELECT pg_reload_conf();
```

---

## Admin RBAC Errors

### Error: "Principals of type Application cannot validly be used in role assignments"

**Root Cause:**
- `admin_object_ids` contained a service principal object ID
- Key Vault Administrator role only accepts Users or Groups, not service principals

**Solution:**

**Option A: Use User/Group Object IDs (Recommended)**
```bash
# Get your user object ID
az ad signed-in-user show --query id -o tsv
# Output: 00000000-0000-0000-0000-000000000000

# terraform.tfvars
admin_object_ids = ["00000000-0000-0000-0000-000000000000"]  # Your user ID
enable_admin_keyvault_access = true
```

**Option B: Disable Admin Role Assignments**
```hcl
# terraform.tfvars
enable_admin_keyvault_access = false
```

---

## Management Lock Errors

### Error: "Operation on resource ... is blocking by customer lock"

**Root Cause:**
- Management lock (CanNotDelete) is applied to the resource group
- Terraform can't modify subnets or other resources due to the lock

**Solution:**

**For Development:**
- Locks are automatically disabled (only applied in production)
- If you still see lock errors, manually remove it:

```bash
az lock delete --name dev-ticketing-agent-delete-lock \
  --resource-group rg-ticketing-agent-dev
```

**For Production:**
- Locks are intentional (prevent accidental deletion)
- To make changes, temporarily remove the lock:

```bash
# Temporarily remove lock
az lock delete --name prod-ticketing-agent-delete-lock \
  --resource-group rg-ticketing-agent-prod

# Make Terraform changes
terraform apply

# Re-create lock (Terraform will add it back)
terraform apply
```

---

## Deployment Recovery Steps

### Full Recovery (Nuclear Option)

If multiple errors occur and you want a clean slate:

```bash
# 1. Remove all locks
az lock delete --ids $(az lock list -g rg-ticketing-agent-dev --query "[].id" -o tsv)

# 2. Destroy entire resource group
terraform destroy -auto-approve

# 3. Verify destruction
az group delete --name rg-ticketing-agent-dev --yes

# 4. Fresh start
terraform plan -out=tfplan
terraform apply tfplan
```

---

## Validation Before Deployment

Always run these checks before `terraform apply`:

```bash
# 1. Format check
terraform fmt -recursive

# 2. Validation
terraform validate

# 3. Plan review (always review before apply!)
terraform plan -out=tfplan

# 4. Apply
terraform apply tfplan
```

---

## Common Best Practices

1. **Always use `-out=tfplan`** before apply
2. **Review plan output** carefully before applying
3. **Environment separation** - keep dev and prod configs separate
4. **State backup** - ensure terraform.tfstate is backed up
5. **Lock strategy** - only enable locks in production
6. **Network security** - use private endpoints and firewalls appropriately
7. **Testing** - test infrastructure changes in dev before prod

---

## Getting Help

If errors persist:

1. Check the **Error Section** above matching your error
2. Run `terraform plan` and review output
3. Check Azure Portal for resource state
4. Review Terraform state: `terraform state show`
5. Consider destroying and rebuilding if configuration is inconsistent

---

## References

- [Azure PostgreSQL Flexible Server](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/)
- [Azure Key Vault Network Access](https://learn.microsoft.com/en-us/azure/key-vault/general/network-security)
- [Terraform Azure Provider](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Azure Private Endpoints](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-overview)
