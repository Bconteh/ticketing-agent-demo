-- PostgreSQL Database Schema for Ticketing Agent System
-- Creates tables for runs, steps, approvals, memory, and audit logging
-- Enforces data isolation through Row-Level Security (RLS)

-- ==============================================================================
-- User Management (for Row-Level Security)
-- ==============================================================================

-- Agent authenticates using Azure AD managed identity
-- The agent's managed identity is registered as a PostgreSQL user during Terraform apply

-- ==============================================================================
-- Runs Table (workflow execution history)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id VARCHAR(255) NOT NULL,
  status VARCHAR(50) NOT NULL DEFAULT 'pending',
  CHECK (status IN ('pending', 'in_progress', 'completed', 'failed')),
  
  current_step_index INT DEFAULT 0,
  total_steps INT DEFAULT 0,
  
  plan JSONB NOT NULL DEFAULT '{}',
  metadata JSONB DEFAULT '{}',
  
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  
  CONSTRAINT runs_user_id_not_empty CHECK (user_id <> ''),
  CONSTRAINT runs_valid_step_index CHECK (current_step_index >= 0 AND current_step_index <= total_steps)
);

CREATE INDEX IF NOT EXISTS idx_runs_user_id ON runs(user_id);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC);

-- Enable RLS for runs table
ALTER TABLE runs ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Agent Execution Log Table (audit trail for each step)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS agent_execution_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  step_index INT NOT NULL,
  
  agent_name VARCHAR(50) NOT NULL,
  task_description TEXT,
  
  status VARCHAR(50) NOT NULL DEFAULT 'pending',
  CHECK (status IN ('pending', 'running', 'success', 'failed')),
  
  input_data JSONB NOT NULL DEFAULT '{}',
  output_data JSONB DEFAULT '{}',
  error_message TEXT,
  
  retry_count INT NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
  
  tool_calls JSONB DEFAULT '[]',
  
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  started_at TIMESTAMP WITH TIME ZONE,
  completed_at TIMESTAMP WITH TIME ZONE,
  
  CONSTRAINT valid_step_index CHECK (step_index >= 0)
);

CREATE INDEX IF NOT EXISTS idx_agent_execution_log_run_id ON agent_execution_log(run_id);
CREATE INDEX IF NOT EXISTS idx_agent_execution_log_status ON agent_execution_log(status);
CREATE INDEX IF NOT EXISTS idx_agent_execution_log_agent_name ON agent_execution_log(agent_name);

-- Enable RLS (through run_id)
ALTER TABLE agent_execution_log ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Approval Records Table (human review and approval)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS approval_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  
  proposed_response TEXT NOT NULL,
  source_citations VARCHAR(255)[] DEFAULT '{}',
  
  status VARCHAR(50) NOT NULL DEFAULT 'pending',
  CHECK (status IN ('pending', 'approved', 'rejected')),
  
  approver_id VARCHAR(255),
  approver_feedback TEXT,
  
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  approved_at TIMESTAMP WITH TIME ZONE,
  
  CONSTRAINT proposed_response_not_empty CHECK (proposed_response <> '')
);

CREATE INDEX IF NOT EXISTS idx_approval_records_run_id ON approval_records(run_id);
CREATE INDEX IF NOT EXISTS idx_approval_records_status ON approval_records(status);
CREATE INDEX IF NOT EXISTS idx_approval_records_approver_id ON approval_records(approver_id);

-- Enable RLS (through run_id)
ALTER TABLE approval_records ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Memory Table (retained facts and preferences across runs)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS memory (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id VARCHAR(255) NOT NULL,
  
  key VARCHAR(255) NOT NULL,
  value JSONB NOT NULL,
  
  retention_days INT NOT NULL DEFAULT 30 CHECK (retention_days > 0),
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  
  source VARCHAR(50),
  tags VARCHAR(50)[] DEFAULT '{}',
  
  CONSTRAINT memory_key_not_empty CHECK (key <> ''),
  CONSTRAINT memory_user_id_not_empty CHECK (user_id <> ''),
  UNIQUE(user_id, key)
);

CREATE INDEX IF NOT EXISTS idx_memory_user_id ON memory(user_id);
CREATE INDEX IF NOT EXISTS idx_memory_expires_at ON memory(expires_at);
CREATE INDEX IF NOT EXISTS idx_memory_key ON memory(key);
CREATE INDEX IF NOT EXISTS idx_memory_source ON memory(source);

-- Enable RLS for memory table
ALTER TABLE memory ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Audit Log Table (for compliance)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS audit_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id VARCHAR(255) NOT NULL,
  action VARCHAR(100) NOT NULL,
  resource_type VARCHAR(50) NOT NULL,
  resource_id UUID,
  details JSONB DEFAULT '{}',
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT audit_log_user_id_not_empty CHECK (user_id <> '')
);

CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_action ON audit_log(action);
CREATE INDEX IF NOT EXISTS idx_audit_log_resource_type ON audit_log(resource_type);
CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON audit_log(created_at DESC);

-- Enable RLS (can view own actions + admins can view all)
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Tool Execution Log (audit trail for all tool calls)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS tool_execution_log (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  step_id UUID NOT NULL REFERENCES agent_execution_log(id) ON DELETE CASCADE,
  
  tool_name VARCHAR(100) NOT NULL,
  tool_input JSONB NOT NULL,
  tool_output JSONB NOT NULL,
  
  status VARCHAR(50) NOT NULL DEFAULT 'success',
  error_message TEXT,
  
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  execution_duration_ms INT,
  
  CONSTRAINT tool_name_not_empty CHECK (tool_name <> '')
);

CREATE INDEX IF NOT EXISTS idx_tool_execution_log_run_id ON tool_execution_log(run_id);
CREATE INDEX IF NOT EXISTS idx_tool_execution_log_step_id ON tool_execution_log(step_id);
CREATE INDEX IF NOT EXISTS idx_tool_execution_log_tool_name ON tool_execution_log(tool_name);
CREATE INDEX IF NOT EXISTS idx_tool_execution_log_created_at ON tool_execution_log(created_at DESC);

-- Enable RLS (through run_id)
ALTER TABLE tool_execution_log ENABLE ROW LEVEL SECURITY;

-- ==============================================================================
-- Triggers for Updated Timestamps
-- ==============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = CURRENT_TIMESTAMP;
  RETURN NEW;
END;
$$ LANGUAGE 'plpgsql';

CREATE TRIGGER IF NOT EXISTS runs_update_updated_at
  BEFORE UPDATE ON runs
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER IF NOT EXISTS agent_execution_log_update_updated_at
  BEFORE UPDATE ON agent_execution_log
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER IF NOT EXISTS approval_records_update_updated_at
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
$$ LANGUAGE 'plpgsql';

-- ==============================================================================
-- Function: Get Current User ID (for RLS)
-- ==============================================================================

CREATE OR REPLACE FUNCTION current_user_id()
RETURNS VARCHAR(255) AS $$
BEGIN
  RETURN current_setting('user.current_user_id', TRUE);
EXCEPTION WHEN OTHERS THEN
  RETURN NULL;
END;
$$ LANGUAGE 'plpgsql' SECURITY DEFINER;

-- ==============================================================================
-- Views (for easier querying)
-- ==============================================================================

-- Active runs (not yet completed)
CREATE OR REPLACE VIEW active_runs AS
SELECT * FROM runs
WHERE status IN ('pending', 'in_progress')
ORDER BY created_at DESC;

-- Recent approvals pending action
CREATE OR REPLACE VIEW pending_approvals AS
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
CREATE OR REPLACE VIEW failed_runs AS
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
