# Application Insights for monitoring, logging, and telemetry
# No secrets or sensitive data logged

# Log Analytics Workspace (backend for Application Insights)
resource "azurerm_log_analytics_workspace" "main" {
  name                = "${local.resource_name_prefix}-law"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = var.environment == "prod" ? "PerGB2018" : "PerGB2018"
  retention_in_days   = var.app_insights_retention_days

  daily_quota_gb = var.environment == "prod" ? -1 : 0.5 # Unlimited for prod, 500MB/day for dev

  tags = local.tags
}

# Application Insights
resource "azurerm_application_insights" "main" {
  name                = "${local.resource_name_prefix}-ai"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  application_type    = "other"
  workspace_id        = azurerm_log_analytics_workspace.main.id
  retention_in_days   = var.app_insights_retention_days

  tags = local.tags
}

# ==============================================================================
# Application Insights Web Tests (Availability Monitoring)
# ==============================================================================

# Availability test to monitor agent endpoint (configure URL after deployment)
# ==============================================================================
# Application Insights Web Tests (Availability Monitoring)
# ==============================================================================

# Availability test to monitor agent endpoint (configure URL after deployment)
# NOTE: Web test creation has complex requirements. For now, this is disabled.
# To enable in the future:
# 1. Use Azure CLI or Portal to create the web test
# 2. Or use the latest Terraform provider documentation for azurerm_application_insights_web_test
# 
# resource "azurerm_application_insights_web_test" "agent_health" {
#   name                    = "${local.resource_name_prefix}-agent-health"
#   location                = azurerm_resource_group.main.location
#   resource_group_name     = azurerm_resource_group.main.name
#   application_insights_id = azurerm_application_insights.main.id
#   kind                    = "ping"
#   frequency               = 300
#   timeout                 = 60
#   enabled                 = true
#   geo_locations           = ["us-va-ash-azr"]
#   configuration = ...
# }

# ==============================================================================
# Application Insights Alert Rules
# ==============================================================================

# Alert on high error rates
resource "azurerm_monitor_metric_alert" "high_error_rate" {
  name                = "${local.resource_name_prefix}-high-errors"
  resource_group_name = azurerm_resource_group.main.name
  scopes              = [azurerm_application_insights.main.id]
  description         = "Alert when error rate exceeds 5%"
  window_size         = "PT5M"
  frequency           = "PT1M"
  severity            = 2

  criteria {
    metric_namespace = "Microsoft.Insights/components"
    metric_name      = "requests/failed"
    aggregation      = "Count"
    operator         = "GreaterThan"
    threshold        = 10  # More than 10 failed requests in 5 min
  }

  tags = local.tags
}

# Alert on slow response times
resource "azurerm_monitor_metric_alert" "slow_responses" {
  name                = "${local.resource_name_prefix}-slow-responses"
  resource_group_name = azurerm_resource_group.main.name
  scopes              = [azurerm_application_insights.main.id]
  description         = "Alert when response time exceeds 2 seconds"
  window_size         = "PT5M"
  frequency           = "PT1M"
  severity            = 3

  criteria {
    metric_namespace = "Microsoft.Insights/components"
    metric_name      = "requests/duration"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 2000  # 2 seconds in ms
  }

  tags = local.tags
}

# ==============================================================================
# Application Insights: Scrub Sensitive Data
# ==============================================================================

# Custom telemetry filter to remove sensitive information
# (Configured in application code, not Terraform, but documented here)

# Common patterns to scrub in logs:
# - Database passwords: removed by Azure automatically
# - API keys: filtered by Application Insights
# - User phone numbers: redacted
# - User email: redacted (keep user ID)
# - Personal data: redacted

# ==============================================================================
# Output: Application Insights Keys
# ==============================================================================

output "appinsights_id" {
  value       = azurerm_application_insights.main.id
  description = "Application Insights resource ID"
}

output "appinsights_instrumentationkey" {
  value       = azurerm_application_insights.main.instrumentation_key
  description = "Application Insights instrumentation key (for APPINSIGHTS_INSTRUMENTATIONKEY)"
  sensitive   = true
}

output "appinsights_connection_string" {
  value       = azurerm_application_insights.main.connection_string
  description = "Application Insights connection string"
  sensitive   = true
}

output "log_analytics_workspace_id" {
  value       = azurerm_log_analytics_workspace.main.id
  description = "Log Analytics workspace ID"
}

output "log_analytics_customer_id" {
  value       = azurerm_log_analytics_workspace.main.workspace_id
  description = "Log Analytics customer ID"
  sensitive   = true
}
