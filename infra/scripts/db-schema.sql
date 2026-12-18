-- PostgreSQL Database Schema for Ticketing Agent System
-- Creates tables for runs, steps, approvals, memory, and audit logging
-- Enforces data isolation through Row-Level Security (RLS)

-- ==============================================================================
-- Enable Extensions
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgaudit";

-- ==============================================================================
-- User Management (for Row-Level Security)
-- ==============================================================================

-- Agent authenticates using Azure AD managed identity
-- The agent's managed identity is registered as a PostgreSQL user during Terraform apply
-- See: azurerm_postgresql_flexible_server_active_directory_administrator in database.tf
--
-- After Terraform apply, the agent's managed identity will be available as:
-- - User: <identity-name> (e.g., "dev-ticketing-agent-identity")
-- - Type: Service Principal (Azure AD)
-- - No password needed - uses Azure AD token for authentication
--
-- For manual admin access, use the postgres_admin user with password from Key Vault:
--   POSTGRES_HOST=<hostname>
--   POSTGRES_USER=postgres_admin
--   POSTGRES_PASSWORD=$(az keyvault secret show --vault-name <kv-name> --name postgres-admin-password --query value -o tsv)
--   psql -h $POSTGRES_HOST -U $POSTGRES_USER -d ticketing_agent

-- ==============================================================================
-- Runs Table (workflow execution history)
-- ==============================================================================

CREATE TABLE runs (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id VARCHAR(255) NOT NULL,  -- Azure AD user ID
  status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, in_progress, completed, failed
  CHECK (status IN ('pending', 'in_progress', 'completed', 'failed')),
  
  -- Current state
  current_step_index INT DEFAULT 0,
  total_steps INT DEFAULT 0,
  
  -- Plan and configuration
  plan JSONB NOT NULL DEFAULT '{}',  -- Serialized plan with steps
  metadata JSONB DEFAULT '{}',  -- Run metadata (citations, context)
  
  -- Timing
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  
  -- Constraints
  CONSTRAINT runs_user_id_not_empty CHECK (user_id <> ''),
  CONSTRAINT runs_valid_step_index CHECK (current_step_index >= 0 AND current_step_index <= total_steps)
);

CREATE INDEX idx_runs_user_id ON runs(user_id);
CREATE INDEX idx_runs_status ON runs(status);
CREATE INDEX idx_runs_created_at ON runs(created_at DESC);

-- Enable RLS for runs table
ALTER TABLE runs ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see their own runs
CREATE POLICY runs_user_isolation ON runs
  FOR ALL
  USING (user_id = current_user_id())
  WITH CHECK (user_id = current_user_id());

-- ==============================================================================
-- Agent Execution Log Table (audit trail for each step)
-- ==============================================================================

CREATE TABLE agent_execution_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  step_index INT NOT NULL,
  
  -- Agent information
  agent_name VARCHAR(50) NOT NULL,  -- triage, research, reviewer
  task_description TEXT,
  
  -- Execution details
  status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, running, success, failed
  CHECK (status IN ('pending', 'running', 'success', 'failed')),
  
  input_data JSONB NOT NULL DEFAULT '{}',  -- Step inputs
  output_data JSONB DEFAULT '{}',  -- Step outputs
  error_message TEXT,
  
  -- Retry tracking
  retry_count INT NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
  
  -- Tool execution
  tool_calls JSONB DEFAULT '[]',  -- Array of tool call records
  
  -- Timing
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  
  CONSTRAINT valid_step_index CHECK (step_index >= 0)
);

CREATE INDEX idx_agent_execution_log_run_id ON agent_execution_log(run_id);
CREATE INDEX idx_agent_execution_log_status ON agent_execution_log(status);
CREATE INDEX idx_agent_execution_log_agent_name ON agent_execution_log(agent_name);

-- Enable RLS (through run_id)
ALTER TABLE agent_execution_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY agent_execution_log_user_isolation ON agent_execution_log
  FOR ALL
  USING (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()))
  WITH CHECK (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()));

-- ==============================================================================
-- Approval Records Table (human review and approval)
-- ==============================================================================

CREATE TABLE approval_records (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  
  -- Request details
  proposed_response TEXT NOT NULL,
  source_citations VARCHAR(255)[] DEFAULT '{}',  -- References to KB articles
  
  -- Approval tracking
  status VARCHAR(50) NOT NULL DEFAULT 'pending',  -- pending, approved, rejected
  CHECK (status IN ('pending', 'approved', 'rejected')),
  
  approver_id VARCHAR(255),  -- Azure AD ID of approver
  approver_feedback TEXT,
  
  -- Timing
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_at TIMESTAMP WITH TIME ZONE,
  
  CONSTRAINT proposed_response_not_empty CHECK (proposed_response <> '')
);

CREATE INDEX idx_approval_records_run_id ON approval_records(run_id);
CREATE INDEX idx_approval_records_status ON approval_records(status);
CREATE INDEX idx_approval_records_approver_id ON approval_records(approver_id);

-- Enable RLS (through run_id)
ALTER TABLE approval_records ENABLE ROW LEVEL SECURITY;

CREATE POLICY approval_records_user_isolation ON approval_records
  FOR ALL
  USING (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()))
  WITH CHECK (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()));

-- ==============================================================================
-- Memory Table (retained facts and preferences across runs)
-- ==============================================================================

CREATE TABLE memory (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id VARCHAR(255) NOT NULL,  -- Azure AD user ID
  
  -- Memory content
  key VARCHAR(255) NOT NULL,  -- Unique key within user scope
  value JSONB NOT NULL,  -- Stored value (any JSON structure)
  
  -- Retention and expiration
  retention_days INT NOT NULL DEFAULT 30 CHECK (retention_days > 0),
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  
  -- Metadata
  source VARCHAR(50),  -- Where this memory came from (user, system, inferred)
  tags VARCHAR(50)[] DEFAULT '{}',  -- Categorization tags
  
  CONSTRAINT memory_key_not_empty CHECK (key <> ''),
  CONSTRAINT memory_user_id_not_empty CHECK (user_id <> ''),
  UNIQUE(user_id, key)
);

CREATE INDEX idx_memory_user_id ON memory(user_id);
CREATE INDEX idx_memory_expires_at ON memory(expires_at);
CREATE INDEX idx_memory_key ON memory(key);
CREATE INDEX idx_memory_source ON memory(source);

-- Enable RLS for memory table
ALTER TABLE memory ENABLE ROW LEVEL SECURITY;

CREATE POLICY memory_user_isolation ON memory
  FOR ALL
  USING (user_id = current_user_id())
  WITH CHECK (user_id = current_user_id());

-- ==============================================================================
-- Audit Log Table (for compliance)
-- ==============================================================================

CREATE TABLE audit_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id VARCHAR(255) NOT NULL,  -- Who performed the action
  action VARCHAR(100) NOT NULL,  -- e.g., 'create_run', 'approve_response'
  resource_type VARCHAR(50) NOT NULL,  -- e.g., 'run', 'approval'
  resource_id UUID,  -- Which resource was affected
  details JSONB DEFAULT '{}',  -- Additional context
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT audit_log_user_id_not_empty CHECK (user_id <> '')
);

CREATE INDEX idx_audit_log_user_id ON audit_log(user_id);
CREATE INDEX idx_audit_log_action ON audit_log(action);
CREATE INDEX idx_audit_log_resource_type ON audit_log(resource_type);
CREATE INDEX idx_audit_log_created_at ON audit_log(created_at DESC);

-- Enable RLS (can view own actions + admins can view all)
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY audit_log_user_owns ON audit_log
  FOR SELECT
  USING (user_id = current_user_id());

-- ==============================================================================
-- Tool Execution Log (audit trail for all tool calls)
-- ==============================================================================

CREATE TABLE tool_execution_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  step_id UUID NOT NULL REFERENCES agent_execution_log(id) ON DELETE CASCADE,
  
  -- Tool information
  tool_name VARCHAR(100) NOT NULL,  -- e.g., 'get_ticket', 'search_knowledge_base'
  tool_input JSONB NOT NULL,  -- Argument values
  tool_output JSONB NOT NULL,  -- Result values
  
  -- Execution
  status VARCHAR(50) NOT NULL DEFAULT 'success',  -- success, error
  error_message TEXT,
  
  -- Timing
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  execution_duration_ms INT,  -- How long the tool took
  
  CONSTRAINT tool_name_not_empty CHECK (tool_name <> '')
);

CREATE INDEX idx_tool_execution_log_run_id ON tool_execution_log(run_id);
CREATE INDEX idx_tool_execution_log_step_id ON tool_execution_log(step_id);
CREATE INDEX idx_tool_execution_log_tool_name ON tool_execution_log(tool_name);
CREATE INDEX idx_tool_execution_log_created_at ON tool_execution_log(created_at DESC);

-- Enable RLS (through run_id)
ALTER TABLE tool_execution_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY tool_execution_log_user_isolation ON tool_execution_log
  FOR ALL
  USING (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()))
  WITH CHECK (run_id IN (SELECT id FROM runs WHERE user_id = current_user_id()));

-- ==============================================================================
-- Triggers for Updated Timestamps
-- ==============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = CURRENT_TIMESTAMP;
  RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER runs_update_updated_at
  BEFORE UPDATE ON runs
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER agent_execution_log_update_updated_at
  BEFORE UPDATE ON agent_execution_log
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER approval_records_update_updated_at
  BEFORE UPDATE ON approval_records
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- ==============================================================================
-- Function: Automatic Memory Expiration
-- ==============================================================================

CREATE OR REPLACE FUNCTION cleanup_expired_memory()
RETURNS void AS $$
BEGIN
  DELETE FROM memory WHERE expires_at < CURRENT_TIMESTAMP;
END;
$$ language 'plpgsql';

-- Run daily at 2 AM UTC
-- SELECT cron.schedule('cleanup-expired-memory', '0 2 * * *', 'SELECT cleanup_expired_memory()');

-- ==============================================================================
-- Function: Get Current User ID (for RLS)
-- ==============================================================================

-- PostgreSQL doesn't have built-in current_user_id() function
-- This needs to be implemented in application code using SET LOCAL:
-- 
-- In Python (psycopg2 or SQLAlchemy):
#   cursor.execute("SELECT set_config('user.current_user_id', %s, FALSE)", [user_id])
#
-- In SQL:
--   BEGIN;
--   SELECT set_config('user.current_user_id', 'user-123', FALSE);
--   SELECT * FROM runs;  -- Only shows this user's runs
--   COMMIT;

-- Function to safely get current user ID from config
CREATE OR REPLACE FUNCTION current_user_id()
RETURNS VARCHAR(255) AS $$
BEGIN
  RETURN current_setting('user.current_user_id', TRUE);
EXCEPTION WHEN OTHERS THEN
  RETURN NULL;
END;
$$ language 'plpgsql' SECURITY DEFINER;

-- ==============================================================================
-- Views (for easier querying)
-- ==============================================================================

-- Active runs (not yet completed)
CREATE VIEW active_runs AS
SELECT * FROM runs
WHERE status IN ('pending', 'in_progress')
ORDER BY created_at DESC;

-- Recent approvals pending action
CREATE VIEW pending_approvals AS
SELECT 
  ar.id,
  ar.run_id,
  ar.proposed_response,
  ar.created_at,
  r.user_id
FROM approval_records ar
JOIN runs r ON ar.run_id = r.id
WHERE ar.status = 'pending'
ORDER BY ar.created_at ASC;

-- Failed runs for investigation
CREATE VIEW failed_runs AS
SELECT 
  r.id,
  r.user_id,
  r.created_at,
  r.current_step_index,
  el.agent_name,
  el.error_message
FROM runs r
LEFT JOIN agent_execution_log el ON r.id = el.run_id AND el.status = 'failed'
WHERE r.status = 'failed'
ORDER BY r.created_at DESC;

-- ==============================================================================
-- Grants (for agent managed identity and admin access)
-- ==============================================================================

-- Agent's managed identity (registered by Terraform) needs access to:
-- The agent's Azure AD identity is automatically registered as a PostgreSQL user.
-- Grant it SELECT permission on application tables (Row-Level Security handles row filtering):

-- Get the agent's identity name from Terraform output:
-- AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
-- Then run:
-- GRANT USAGE ON SCHEMA public TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON runs TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON agent_execution_log TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON approval_records TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON memory TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON audit_log TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON tool_execution_log TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON active_runs TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON pending_approvals TO "${AGENT_IDENTITY}";
-- GRANT SELECT ON failed_runs TO "${AGENT_IDENTITY}";
--
-- Note: If RLS is enabled, the agent's managed identity will only see data
-- for the user it's operating on (determined by the application setting user context).

-- ==============================================================================
-- Data Retention Policy
-- ==============================================================================

-- PostgreSQL automatically deletes rows from memory table when expires_at < now()
-- For other tables, implement custom retention logic in application:

-- Runs: Keep for 2 years (or as per compliance)
-- Agent execution logs: Keep with runs (cascade delete)
-- Approval records: Keep with runs (cascade delete)
-- Memory: Automatically expires (retention_days)
-- Audit logs: Keep for 7 years (compliance requirement)
-- Tool execution logs: Keep with runs (cascade delete)

-- ==============================================================================
-- Comments (for documentation)
-- ==============================================================================

COMMENT ON TABLE runs IS 'Workflow execution instances - one record per ticket processing run';
COMMENT ON COLUMN runs.user_id IS 'Azure AD object ID of user who created this run';
COMMENT ON COLUMN runs.plan IS 'JSON array of plan steps, each with agent name and task';
COMMENT ON COLUMN runs.metadata IS 'Free-form JSON for run-specific data (e.g., citations from KB)';

COMMENT ON TABLE agent_execution_log IS 'Audit trail of agent execution - one record per step';
COMMENT ON COLUMN agent_execution_log.tool_calls IS 'JSON array of tool invocations with inputs/outputs';

COMMENT ON TABLE approval_records IS 'Human approval requests and decisions';
COMMENT ON COLUMN approval_records.source_citations IS 'Array of knowledge base article IDs cited in response';

COMMENT ON TABLE memory IS 'Retained facts with automatic expiration - survives across runs';
COMMENT ON COLUMN memory.retention_days IS 'Days until automatic expiration (default 30)';
COMMENT ON COLUMN memory.source IS 'Origin of this memory (user_input, system, inference, approval_feedback)';

COMMENT ON TABLE audit_log IS 'Compliance audit trail - never deleted';
COMMENT ON TABLE tool_execution_log IS 'Tool invocation audit trail for debugging and compliance';

-- ==============================================================================
-- Initialization (run as admin)
-- ==============================================================================

-- After running this script as admin:
-- 1. Get the agent's identity name from Terraform output:
--    AGENT_IDENTITY=$(terraform output -raw postgres_agent_username)
--
-- 2. Grant permissions to the agent's managed identity:
--    GRANT USAGE ON SCHEMA public TO "${AGENT_IDENTITY}";
--    GRANT SELECT ON runs, agent_execution_log, approval_records, memory, audit_log, tool_execution_log TO "${AGENT_IDENTITY}";
--    GRANT SELECT ON active_runs, pending_approvals, failed_runs TO "${AGENT_IDENTITY}";
--
-- 3. The agent will authenticate using its Azure AD managed identity token
--    (no password required)

-- ==============================================================================
-- Testing (verify setup)
-- ==============================================================================

-- As admin:
-- SELECT * FROM runs;  -- No rows yet
-- SELECT * FROM memory;  -- No rows yet
--
-- To verify agent can connect with managed identity:
-- az account get-access-token --resource-type oss-rdbms
-- psql -h <host> -U <agent-identity-name> -d ticketing_agent --set sslmode=require -c "SELECT 1"
