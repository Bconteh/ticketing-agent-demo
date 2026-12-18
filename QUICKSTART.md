# Quick Start Guide - Multi-Agent Ticketing System

## 5-Minute Overview

This is a **production-ready support ticket system** that:
- ✅ **Accepts support tickets** via JSON
- ✅ **Plans workflow** with orchestrator (5 bounded steps)
- ✅ **Coordinates agents** (research, triage, review)
- ✅ **Searches knowledge base** with tools
- ✅ **Requests human approval** for responses
- ✅ **Tracks decisions** with complete audit trail

## Running the Demo

The quickest way to see the system in action:

```bash
cd src/agent-framework-agent-basic-responses

# Install dependencies
pip install -e . 2>/dev/null || uv sync --frozen

# Run demonstration
python demo.py
```

This runs 7 scenarios showing all major features.

## Understanding the Workflow

### Single Ticket Example

```python
from orchestrator import TicketData
from engine import TicketingSystemEngine

# 1. Create engine
engine = TicketingSystemEngine()

# 2. Submit a ticket
ticket = TicketData(
    id="TKT-001",
    title="Cannot login to account",
    description="Tried 5 times, getting 'Access Denied' error",
    requester_email="user@example.com"
)

# 3. Process through all agents
state = engine.process_ticket(ticket)

# 4. Check results
print(f"Status: {state.status.value}")          # "pending_approval"
print(f"Priority: {state.ticket_data.priority}")  # "high"
print(f"Category: {state.ticket_data.category}")  # "account"
print(f"Response: {state.proposed_response}")     # Composed response
```

## The 5-Step Workflow

Each ticket flows through these steps automatically:

| Step | Agent | Action | Tools |
|------|-------|--------|-------|
| 1 | Research | Search knowledge base | `kb_search` |
| 2 | Triage | Categorize & prioritize | `ticket_analyzer`, `priority_calculator` |
| 3 | Reviewer | Validate response quality | `response_validator`, `quality_scorer` |
| 4 | Human | Request approval | (manual review) |
| 5 | Recording | Store approved response | (persistence) |

## Key Classes

### TicketData
The input structure:
```python
ticket = TicketData(
    id="TKT-001",           # Unique identifier
    title="...",            # Short summary
    description="...",      # Detailed problem
    requester_email="..."   # Customer contact
)
```

### ExecutionState
The output structure - contains everything about ticket processing:
- `status` - Current workflow status
- `plan` - 5 PlanSteps with results
- `research_results` - Knowledge base findings
- `triage_results` - Category and priority
- `review_results` - Quality score and feedback
- `proposed_response` - Suggested customer response

### TicketingSystemEngine
The main orchestrator:
```python
engine = TicketingSystemEngine()

# Process a ticket
state = engine.process_ticket(ticket)

# Approve/reject
engine.approve_ticket("TKT-001", feedback="Good")
engine.reject_ticket("TKT-001", reason="Needs improvement")

# Check status
status = engine.get_ticket_status("TKT-001")

# List all
tickets = engine.list_all_tickets()
```

## State & Memory

### Persistent State
Every ticket's complete processing history is saved to `/tmp/ticketing_agent/{ticket_id}.json`

```python
# Load a previous ticket
state = engine.state_store.load_state("TKT-001")
```

### Memory
Tool results, agent decisions, and user preferences are tracked:

```python
# Get tool calls for a ticket
tools = engine.memory.get_tool_history("TKT-001")

# Get agent decisions
decisions = engine.memory.get_agent_decisions("TKT-001")

# Get user preferences
prefs = engine.memory.get_user_preferences("TKT-001")
```

## Common Tasks

### Send a Ticket for Processing

```python
from orchestrator import TicketData
from engine import TicketingSystemEngine

engine = TicketingSystemEngine()
ticket = TicketData(
    id="TKT-123",
    title="Payment failed",
    description="Transaction declined on all payment methods",
    requester_email="customer@example.com"
)

state = engine.process_ticket(ticket)
print(state.status.value)  # "pending_approval"
```

### Approve a Response

```python
success = engine.approve_ticket(
    ticket_id="TKT-123",
    human_feedback="Response looks good, ready to send"
)
print(f"Approved: {success}")
```

### Reject and Request Changes

```python
success = engine.reject_ticket(
    ticket_id="TKT-123",
    reason="Missing step-by-step instructions",
    suggested_changes="Add numbered steps for clarity"
)
print(f"Rejected: {success}")
```

### View Ticket History

```python
status = engine.get_ticket_status("TKT-123")
print(f"Current status: {status['status']}")
print(f"Category: {status['triage_results']['category']}")
print(f"Priority: {status['triage_results']['priority']}")
print(f"Tools used: {len(status['tool_history'])}")
print(f"Agent decisions: {len(status['agent_decisions'])}")
```

## Architecture Concepts

### Multi-Agent Pattern
- **Orchestrator** creates bounded plan
- **Research Agent** searches documents
- **Triage Agent** analyzes and categorizes
- **Reviewer Agent** validates quality
- **Agents share state** through ExecutionState

### Tool Use
Every agent operation is a "tool call":
- Tool name (e.g., "kb_search")
- Tool input (parameters)
- Tool output (results)
- All tracked for transparency

### Human-in-the-Loop
After agents finish, a human reviews:
- Research findings
- Categorization and priority
- Proposed response
- Then approves or requests changes

### State Persistence
Every step is saved:
- To disk (JSON files)
- To memory (in-process cache)
- Complete audit trail maintained

## Extending the System

### Add a New Agent Step

1. Create agent class (like `ReviewerAgent`)
2. Add step to orchestrator plan
3. Add `_execute_X_step()` method in engine
4. Tool calls are auto-tracked

### Add a New Tool

Tool calls are added to agents:
```python
tool_call = ToolCall(
    tool_name="new_tool",
    tool_input={"param": "value"},
    tool_output="Result from tool"
)
result.tool_calls.append(tool_call)
```

## Deployment

### Local Testing
```bash
python demo.py              # Run all demonstrations
azd ai agent run --local    # Run agent server locally
```

### Deploy to Foundry
```bash
azd provision   # Set up Azure resources (if needed)
azd deploy      # Deploy agent to Foundry
azd ai agent invoke "Process ticket TKT-001"  # Test
```

## Configuration

| Setting | Default | Purpose |
|---------|---------|---------|
| `storage_dir` | `/tmp/ticketing_agent` | Where to save ticket states |
| `MAX_PLAN_STEPS` | 5 | Maximum workflow steps |
| Quality threshold | 0.7 | Minimum acceptable response score |

Edit in source files to customize.

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "State file not found" | Ensure `/tmp/ticketing_agent/` is writable |
| "Engine not initialized" | Check imports and instantiation |
| "Tool not found" | Verify tool names in ToolCall match registered tools |
| Demo won't run | Ensure all dependencies installed: `pip install -e .` |

## Next Steps

1. **Run the demo** to see the system in action
2. **Read SYSTEM_ARCHITECTURE.md** for detailed design
3. **Modify demo.py** to add your own test tickets
4. **Integrate knowledge base** by updating `ResearchAgent._init_mock_knowledge_base()`
5. **Deploy to Foundry** using `azd deploy`

## Example Output

```
Ticket ID: TKT-001
Status: pending_approval
Priority: high
Category: account

Plan Progress:
✓ Step 1: RESEARCH - Search knowledge base for similar issues
  Result: Found 2 similar issues with 2 solutions
✓ Step 2: TRIAGE - Analyze ticket: determine category and priority
  Result: Category: account, Priority: high
✓ Step 3: REVIEWER - Review and compose response based on research
  Result: Quality Score: 0.85, Acceptable: true
✓ Step 4: HUMAN - Present for human approval
  Result: Approval request created and awaiting human review
○ Step 5: RECORDER - Record approved response in system
  Status: pending

Proposed Response:
------
Thank you for contacting support regarding: Cannot login to account

We've analyzed your request and found the following solutions:
1. Clear browser cache and cookies
2. Reset password using forgot password link

If these steps don't resolve your issue, please let us know and we'll escalate to our specialist team.
Your ticket has been marked as priority: HIGH
------

Reviewer Assessment:
Quality Score: 0.85/1.0
Acceptable: Yes
Feedback: Response quality is good
```

## Support

For questions or issues:
1. Check SYSTEM_ARCHITECTURE.md for detailed docs
2. Review demo.py for working examples
3. Check source code docstrings for API details
4. See README.md for deployment instructions
