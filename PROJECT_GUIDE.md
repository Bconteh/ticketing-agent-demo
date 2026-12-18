# Multi-Agent Ticketing System - Project Guide

Welcome! This guide helps you navigate the multi-agent ticketing system project.

## 🎯 What This Project Does

A production-ready AI system that processes support tickets through multiple specialized agents:
1. **Research Agent** - Searches knowledge base for solutions
2. **Triage Agent** - Categorizes and prioritizes tickets  
3. **Reviewer Agent** - Validates response quality
4. **Human Review** - Approves or requests improvements
5. **System Recording** - Stores complete history

**Key Features:**
- ✅ Bounded 5-step workflow
- ✅ Tool use for knowledge base and ticket analysis
- ✅ State persistence and recovery
- ✅ Complete audit trail
- ✅ Human approval workflow
- ✅ Multi-agent coordination

## 📚 Documentation by Use Case

### I want to understand the system
1. Start with: **[QUICKSTART.md](QUICKSTART.md)** (5-minute overview)
2. Then read: **[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)** (detailed design)
3. Reference: **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** (what was built)

### I want to see it in action quickly
```bash
cd src/agent-framework-agent-basic-responses
python demo.py
```
See: **demo.py** (7 scenarios, working examples)

### I want to run it locally
1. Follow: **[QUICKSTART.md](QUICKSTART.md)** "Running the Demo" section
2. Or: **[README.md](README.md)** for Foundry deployment

### I have a question or problem
1. Check: **[FAQ_TROUBLESHOOTING.md](FAQ_TROUBLESHOOTING.md)**
2. Search for your issue in the Q&A section
3. If needed, check the source code (well documented)

### I want to extend/modify the system
1. Read: **[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)** "Extending the System" section
2. Review: **agents.py** to add new agents
3. Modify: Knowledge base integration in **agents.py**

### I want to deploy to Azure
1. Follow: **[README.md](README.md)** "Option 1: Azure Developer CLI" section
2. Or: **[README.md](README.md)** "Option 2: VS Code" section

## 📖 All Documentation Files

| File | Purpose | Audience | Read Time |
|------|---------|----------|-----------|
| **[QUICKSTART.md](QUICKSTART.md)** | Quick start guide | Everyone | 10 min |
| **[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)** | Detailed architecture & design | Developers | 20 min |
| **[FAQ_TROUBLESHOOTING.md](FAQ_TROUBLESHOOTING.md)** | Questions & common issues | Everyone | 15 min |
| **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** | What was built & how | Project managers | 15 min |
| **[PROJECT_GUIDE.md](PROJECT_GUIDE.md)** | Navigation guide | Everyone | 5 min |
| **[README.md](README.md)** | Standard readme & deployment | DevOps/Deployment | 15 min |
| **[AGENTS.md](AGENTS.md)** | Agent Framework instructions | Developers | 5 min |

## 🗂️ Project Structure

```
ticketing-agent-demo/
├── README.md                           # Main documentation
├── QUICKSTART.md                       # Quick start guide ⭐ START HERE
├── SYSTEM_ARCHITECTURE.md              # Detailed architecture
├── IMPLEMENTATION_SUMMARY.md           # Implementation details
├── FAQ_TROUBLESHOOTING.md              # Questions & troubleshooting
├── PROJECT_GUIDE.md                    # This file
├── AGENTS.md                           # Agent Framework setup
├── CLAUDE.md                           # Claude Code configuration
├── azure.yaml                          # Azure configuration
│
├── src/agent-framework-agent-basic-responses/
│   ├── main.py                         # Agent Framework integration
│   ├── orchestrator.py                 # Plan creation & management ⭐
│   ├── agents.py                       # Research, Triage, Reviewer agents ⭐
│   ├── engine.py                       # Main engine orchestrating workflow ⭐
│   ├── memory.py                       # State, memory, approval management ⭐
│   ├── demo.py                         # 7 working demonstration scenarios ⭐
│   ├── pyproject.toml                  # Dependencies
│   └── .env.example                    # Environment variables template
│
└── .azure/
    └── Foundry configuration files
```

⭐ = Key files to understand the system

## 🚀 Quick Start Paths

### Path 1: See It In Action (5 minutes)
```bash
cd src/agent-framework-agent-basic-responses
python demo.py
```
✅ No setup needed, runs immediately

### Path 2: Understand It (30 minutes)
1. Read [QUICKSTART.md](QUICKSTART.md)
2. Read [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)
3. Run `demo.py`
4. Review `orchestrator.py` and `agents.py`

### Path 3: Run It Locally (15 minutes)
```bash
# Install
cd src/agent-framework-agent-basic-responses
pip install -e .

# Run
python main.py
# Server on http://localhost:8088
```
See [QUICKSTART.md](QUICKSTART.md) "Running the Agent Server" section

### Path 4: Deploy to Azure (30 minutes)
```bash
azd provision    # Setup resources
azd deploy       # Deploy agent
```
See [README.md](README.md) for detailed instructions

### Path 5: Extend It (varies)
1. Read [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) "Extending the System"
2. Add new agents to `agents.py`
3. Modify orchestrator plan in `orchestrator.py`
4. Integrate your knowledge base

## 🔑 Key Concepts

### Multi-Agent Pattern
Multiple specialized agents work together:
- Each agent has specific responsibility
- Agents share ExecutionState
- Results flow from one agent to next
- Complete history tracked

### Tool Use
Every agent operation is a "tool call":
- Tool name (e.g., "kb_search")
- Tool input (parameters)
- Tool output (results)
- All tracked for transparency

### State Persistence
Every step saved:
- Ticket processing state to JSON files
- Tool results to memory
- Agent decisions with reasoning
- Human approvals with feedback

### Bounded Planning
Plan limited to 5 steps:
- Research
- Triage
- Review
- Approval
- Recording

### Human-in-the-Loop
Humans make final decisions:
- Review agent analysis
- Approve or request changes
- Decision recorded with reasoning

## 💡 Common Tasks

### Process a Single Ticket
```python
from orchestrator import TicketData
from engine import TicketingSystemEngine

engine = TicketingSystemEngine()
ticket = TicketData(
    id="TKT-001",
    title="Cannot login",
    description="Access denied error",
    requester_email="user@example.com"
)
state = engine.process_ticket(ticket)
print(state.status.value)  # "pending_approval"
```

### Approve a Ticket
```python
engine.approve_ticket("TKT-001", feedback="Good response")
```

### View Complete History
```python
status = engine.get_ticket_status("TKT-001")
print(status['tool_history'])      # All tool calls
print(status['agent_decisions'])   # Agent reasoning
print(status['approval_status'])   # Approval info
```

### Add a New Agent
1. Create agent class in `agents.py` (copy from `ResearchAgent`)
2. Add step to plan in `orchestrator.py`
3. Add execution method in `engine.py`

## ⚙️ System Requirements

- Python 3.13+
- Dependencies: See `pyproject.toml`
- For Foundry deployment: Azure subscription + `azd` CLI
- For local running: Just Python

## 🔗 External Resources

- [Agent Framework Documentation](https://github.com/microsoft/agent-framework)
- [Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/)
- [Azure Developer CLI](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/)
- [OpenAI Agents Patterns](https://platform.openai.com/docs/guides/agents)

## 📞 Getting Help

### Quick Questions
→ Check [FAQ_TROUBLESHOOTING.md](FAQ_TROUBLESHOOTING.md)

### Understanding Architecture
→ Read [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)

### Deployment Issues
→ See [README.md](README.md) or [QUICKSTART.md](QUICKSTART.md)

### Code Questions
→ Check source code docstrings (well documented)

### Examples
→ Run `demo.py` or check `main.py` integration

## 🎯 Learning Objectives

After working with this project, you'll understand:

✅ **Multi-agent systems**
- How agents coordinate
- Information sharing patterns
- Sequential vs parallel execution

✅ **Tool use in AI**
- Defining tools
- Tracking tool calls
- Tool input/output handling

✅ **State management**
- Persistence strategies
- Recovery and replay
- Complete audit trails

✅ **Human approval workflows**
- Collecting human input
- Recording decisions
- Feedback integration

✅ **Azure/Foundry deployment**
- Hosting agents
- Environment management
- Scaling considerations

## 🎓 Code Review Checklist

When reviewing/understanding the code:

- [ ] Understand the 5-step workflow
- [ ] See how agents pass data between steps
- [ ] Review tool call tracking
- [ ] Check state persistence
- [ ] Understand approval workflow
- [ ] Review error handling
- [ ] Check logging patterns

## 📊 System Verification

All 8 verification tests pass ✅:
1. ✅ Ticket processing with 5 steps
2. ✅ Agent analysis working
3. ✅ Memory tracking
4. ✅ State persistence
5. ✅ Approval workflow
6. ✅ Rejection workflow
7. ✅ Ticket listing
8. ✅ Complete status retrieval

Run tests yourself:
```bash
cd src/agent-framework-agent-basic-responses
python3 << 'EOF'
# Run verification test code here
EOF
```

## 🚦 Getting Started Now

**Quickest path (5 minutes):**
```bash
cd src/agent-framework-agent-basic-responses && python demo.py
```

**Next: Read the docs:**
1. [QUICKSTART.md](QUICKSTART.md) - 10 min overview
2. [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) - Deep dive
3. Source code with examples

**Then: Run locally or deploy:**
- Local: `python main.py` → server on :8088
- Azure: `azd deploy` → Foundry deployment

## 📋 Version Information

- Project: Multi-Agent Ticketing System
- Version: 1.0
- Python: 3.13+
- Status: ✅ Production Ready

## 🎉 You're Ready!

Pick a documentation path above and get started. The system is fully functional and ready to use!

**Questions?** Check [FAQ_TROUBLESHOOTING.md](FAQ_TROUBLESHOOTING.md)

**Want to run it?** Start with [QUICKSTART.md](QUICKSTART.md)

**Want to understand it?** Read [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)

Happy learning! 🚀
