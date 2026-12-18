# Multi-Agent Ticketing System

A production-ready support ticket processing system built with Microsoft Agent Framework that demonstrates advanced multi-agent patterns, tool use, state management, and human-in-the-loop workflows.

## Features

### 1. Multi-Step Planning
- **Bounded Execution Plan**: Orchestrator creates a fixed 5-step workflow
- **Step Tracking**: Each step has status (pending, in_progress, completed, failed)
- **Flexible Workflow**: Agents can be added/removed by modifying the plan

### 2. Tool Use
- **Research Agent**: Searches knowledge base with `kb_search` tool
- **Triage Agent**: Analyzes tickets with `ticket_analyzer` and `priority_calculator` tools
- **Reviewer Agent**: Validates responses with `response_validator`, `quality_scorer` tools
- **Tool Transparency**: All tool calls are logged and auditable

### 3. State Management & Memory
- **Persistent State**: ExecutionState stored to disk as JSON
- **In-Memory Cache**: Fast retrieval for recent tickets
- **Audit Logs**: Timestamp and status changes recorded
- **Tool History**: Complete record of all tool calls and results
- **Decision Tracking**: Agent reasoning and confidence scores captured
- **User Preferences**: Human feedback and approvals stored for future use

### 4. Multi-Agent Coordination
- **Sequential Workflow**: Agents execute in order: Research → Triage → Review → Approval → Recording
- **Information Sharing**: Each agent receives output from previous agents
- **Shared Memory**: All agents access same state store and memory manager
- **Loose Coupling**: Agents can be extended without affecting others

### 5. Human Approval Workflow
- **Review Interface**: Humans see complete agent analysis and proposed response
- **Approval/Rejection**: Accept response or request improvements
- **Feedback Capture**: Store reasoning for future agent learning
- **Audit Trail**: Complete history of human decisions

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   FOUNDRY HOSTED AGENT                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │            TicketingSystemEngine                   │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   OrchestratorAgent (creates 5-step plan)  │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │          ↓                                         │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   ResearchAgent (searches KB)              │   │    │
│  │  │   - kb_search tool                         │   │    │
│  │  │   - Finds similar issues & solutions       │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │          ↓                                         │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   TriageAgent (categorizes & prioritizes)  │   │    │
│  │  │   - ticket_analyzer tool                   │   │    │
│  │  │   - priority_calculator tool               │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │          ↓                                         │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   ReviewerAgent (validates response)       │   │    │
│  │  │   - response_validator tool                │   │    │
│  │  │   - quality_scorer tool                    │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │          ↓                                         │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   ApprovalWorkflow (human review)          │   │    │
│  │  │   - Approve/Reject response                │   │    │
│  │  │   - Capture feedback                       │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │          ↓                                         │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │   Recording (store approved response)      │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  └────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │   MEMORY & STATE MANAGEMENT                        │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │  StateStore (ExecutionState persistence)   │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │  MemoryManager (tool results, decisions)   │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  │  ┌────────────────────────────────────────────┐   │    │
│  │  │  ApprovalWorkflow (human decisions)        │   │    │
│  │  └────────────────────────────────────────────┘   │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Workflow

### Processing Flow

```
TICKET SUBMISSION
       ↓
┌──────────────────────────────────────┐
│ Step 1: RESEARCH                     │
│ • Search knowledge base              │
│ • Find similar issues                │
│ • Extract solutions                  │
│ Tools: kb_search                     │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│ Step 2: TRIAGE                       │
│ • Categorize ticket                  │
│ • Set priority level                 │
│ • Assess business impact             │
│ Tools: ticket_analyzer, priority...  │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│ Step 3: REVIEW                       │
│ • Compose customer response          │
│ • Validate quality                   │
│ • Score completeness/relevance       │
│ Tools: response_validator, quality...│
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│ Step 4: HUMAN APPROVAL               │
│ • Present findings to human          │
│ • Collect approval/feedback          │
│ • Record decision                    │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│ Step 5: RECORDING                    │
│ • Store approved response            │
│ • Update ticket status               │
│ • Archive for future reference       │
└──────────────────────────────────────┘
```

## Usage

### Local Development

#### 1. Set Up Virtual Environment

```bash
cd src/agent-framework-agent-basic-responses
uv sync --frozen
```

#### 2. Run the Demo

```bash
python demo.py
```

This will run 7 comprehensive demonstrations:
1. **Basic Ticket Processing** - Login issue workflow
2. **Billing Issue** - Payment problem handling
3. **Approval Workflow** - Human approval simulation
4. **Rejection Workflow** - Request for improvement
5. **Ticket Tracking** - View ticket history
6. **Agent Memory** - Tool results and decisions
7. **Multi-Agent Coordination** - Information flow across agents

#### 3. Run the Agent Locally

```bash
# Set environment variables
export FOUNDRY_PROJECT_ENDPOINT="your-endpoint"
export AZURE_AI_MODEL_DEPLOYMENT_NAME="your-model"

# Run the agent server
python main.py

# In another terminal, invoke it
# The agent will listen on http://localhost:8088
```

#### 4. Send Requests to the Agent

```json
// Process a new ticket
POST /v1/chat/completions
{
  "messages": [
    {
      "role": "user",
      "content": "{\"ticket_id\": \"TKT-001\", \"title\": \"Cannot login\", \"description\": \"I can't access my account\"}"
    }
  ]
}

// Approve a ticket
POST /v1/chat/completions
{
  "messages": [
    {
      "role": "user",
      "content": "{\"action\": \"approve\", \"ticket_id\": \"TKT-001\", \"feedback\": \"Good response\"}"
    }
  ]
}

// Check ticket status
POST /v1/chat/completions
{
  "messages": [
    {
      "role": "user",
      "content": "{\"action\": \"status\", \"ticket_id\": \"TKT-001\"}"
    }
  ]
}
```

### Deploy to Foundry

```bash
# Provision resources (if needed)
azd provision

# Deploy the agent
azd deploy

# Invoke the deployed agent
azd ai agent invoke "Process ticket TKT-001"
```

## Data Structures

### TicketData
```python
@dataclass
class TicketData:
    id: str                    # Unique ticket ID
    title: str                 # Ticket title
    description: str           # Detailed description
    category: Optional[str]    # Assigned category
    priority: Optional[Priority]  # Assigned priority
    requester_email: str       # Customer email
    created_at: str            # Timestamp
```

### ExecutionState
Tracks complete ticket processing history:
- `ticket_id`: Reference to ticket
- `status`: Current workflow status
- `plan`: 5 PlanSteps with execution details
- `research_results`: Knowledge base findings
- `triage_results`: Category and priority
- `review_results`: Quality assessment
- `proposed_response`: Suggested customer response
- `human_feedback`: Approval/rejection details

### PlanStep
```python
@dataclass
class PlanStep:
    step_number: int      # 1-5
    agent: str            # "research", "triage", "reviewer", etc.
    task: str             # Description of step
    status: str           # "pending", "completed", "failed"
    result: Optional[str] # Step result
    tool_calls: list      # Tools invoked
```

## State Storage

### Location
Default: `/tmp/ticketing_agent/`

### Files
- `{ticket_id}.json` - Complete execution state
- `audit.log` - Timestamp and status changes

### Example State File
```json
{
  "ticket_id": "TKT-001",
  "status": "completed",
  "plan": [
    {
      "step_number": 1,
      "agent": "research",
      "task": "Search knowledge base...",
      "status": "completed",
      "result": "Found 2 similar issues...",
      "tool_calls": [["kb_search", {"query": "..."}]]
    }
    // ... more steps
  ],
  "research_results": {
    "query": "Cannot login account",
    "similar_issues": [...],
    "suggested_solutions": [...],
    "confidence_score": 0.9
  },
  // ... other results
}
```

## Memory Systems

### StateStore
- **Purpose**: Persist ExecutionState for recovery
- **Storage**: JSON files + in-memory cache
- **Features**: 
  - Automatic state recovery
  - Audit trail of changes
  - Thread-safe operations

### MemoryManager
- **Purpose**: Track agent decisions and tool usage
- **Tracks**:
  - Tool execution results
  - Agent reasoning and confidence
  - User preferences from approvals
- **Usage**: Query tool history, decisions, preferences

### ApprovalWorkflow
- **Purpose**: Manage human review process
- **Tracks**:
  - Approval requests
  - Human decisions (approve/reject)
  - Feedback and reasoning
  - Approval timestamps

## Tool Catalog

### kb_search (Research Agent)
```python
Input: {"query": str, "limit": int}
Output: Matching knowledge base articles
```

### ticket_analyzer (Triage Agent)
```python
Input: {"title": str, "description": str}
Output: Category analysis
```

### priority_calculator (Triage Agent)
```python
Input: {"category": str, "urgency_keywords": list}
Output: Priority level (low/medium/high/critical)
```

### response_validator (Reviewer Agent)
```python
Input: {"response": str, "ticket": str}
Output: Validation results
```

### quality_scorer (Reviewer Agent)
```python
Input: {"completeness": float, "relevance": float, "professionalism": float}
Output: Overall quality score
```

## Extending the System

### Add a New Agent

1. Create agent class:
```python
class NewAgent:
    def analyze(self, data):
        # Implement analysis logic
        tool_call = ToolCall(tool_name="...", tool_input={...}, tool_output="...")
        return NewAgentResult(tool_calls=[tool_call])
```

2. Add to orchestrator plan:
```python
plan.append(PlanStep(
    step_number=X,
    agent="new_agent",
    task="Description"
))
```

3. Add execution method in engine:
```python
def _execute_new_agent_step(self, state: ExecutionState):
    agent = NewAgent()
    result = agent.analyze(state)
    # Store results, return updated state
```

### Add a New Tool

1. Add to agent's capability:
```python
tool_call = ToolCall(
    tool_name="new_tool",
    tool_input={"param": value},
    tool_output="Tool execution result"
)
```

2. Tool calls are automatically:
   - Recorded in ExecutionState
   - Logged to memory
   - Included in audit trail

## Monitoring & Debugging

### View Ticket Status
```python
engine = TicketingSystemEngine()
status = engine.get_ticket_status("TKT-001")
print(f"Status: {status['status']}")
print(f"Plan: {status['plan']}")
print(f"Tool History: {status['tool_history']}")
print(f"Agent Decisions: {status['agent_decisions']}")
```

### View All Tickets
```python
all_tickets = engine.list_all_tickets()
for ticket_id in all_tickets:
    status = engine.get_ticket_status(ticket_id)
    print(f"{ticket_id}: {status['status']}")
```

### View Memory
```python
# Tool history
tools = engine.memory.get_tool_history("TKT-001")

# Agent decisions
decisions = engine.memory.get_agent_decisions("TKT-001")

# User preferences
prefs = engine.memory.get_user_preferences("TKT-001")

# Complete history
history = engine.memory.get_complete_history("TKT-001")
```

## Configuration

### Environment Variables

```env
# Required for Foundry deployment
FOUNDRY_PROJECT_ENDPOINT=https://your-project.foundry.azure.com
AZURE_AI_MODEL_DEPLOYMENT_NAME=gpt-4

# Optional
TICKETING_STORAGE_DIR=/path/to/storage  # Default: /tmp/ticketing_agent
LOG_LEVEL=INFO                          # Default: INFO
```

### Customize Workflow

Edit `orchestrator.py` to change max plan steps:
```python
class OrchestratorAgent:
    MAX_PLAN_STEPS = 5  # Adjust as needed
```

## Performance Characteristics

- **Plan Creation**: <100ms (bounded to 5 steps)
- **Knowledge Base Search**: <500ms (mock KB, can integrate real DB)
- **Ticket Analysis**: <200ms per step
- **Full Ticket Processing**: ~1-2 seconds (sequential steps)
- **State Persistence**: <100ms (JSON write)
- **Memory Operations**: O(1) lookup, O(n) full history

## Limitations & Future Enhancements

### Current Limitations
- Mock knowledge base (can integrate with Azure AI Search, vector DB)
- Sequential agent execution (can parallelize independent steps)
- In-process memory (can use Redis for distributed systems)
- File-based state store (can migrate to database)

### Planned Enhancements
- Real knowledge base integration
- Parallel agent execution
- Distributed state management
- LLM-powered agent reasoning
- Feedback loop for model improvement
- Multi-language support
- Advanced analytics dashboard

## Troubleshooting

### "State file not found"
Ensure `/tmp/ticketing_agent/` directory is writable or set custom `storage_dir`

### "Tool not found"
Check that tool name in ToolCall matches registered tools in agent

### "Agent not initialized"
Verify engine initialization and dependency imports

## Contributing

The system follows these patterns:
1. Agents operate on ExecutionState
2. Tool calls are wrapped in ToolCall dataclass
3. Results stored in memory immediately
4. State persisted after each step
5. Human decisions logged with reasoning

## References

- [Agent Framework Docs](https://github.com/microsoft/agent-framework)
- [Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/)
- [Agents Design Patterns](https://platform.openai.com/docs/guides/agents)
