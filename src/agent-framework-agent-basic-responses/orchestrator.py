"""
Orchestrator Agent for Multi-Agent Ticketing System

The orchestrator creates a bounded plan and coordinates the workflow:
1. Parse and validate the support ticket
2. Research the issue using knowledge base
3. Triage the ticket for priority and category
4. Review the proposed response
5. Present to human for approval
6. Record the result

This follows the Agent Framework pattern with structured tool calling.
"""

import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class TicketStatus(str, Enum):
    """Ticket processing status."""
    RECEIVED = "received"
    RESEARCH_IN_PROGRESS = "research_in_progress"
    TRIAGED = "triaged"
    REVIEWED = "reviewed"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"


class Priority(str, Enum):
    """Ticket priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class TicketData:
    """Structure for support ticket information."""
    id: str
    title: str
    description: str
    category: Optional[str] = None
    priority: Optional[Priority] = None
    requester_email: str = ""
    created_at: str = ""
    
    def to_dict(self):
        return asdict(self)


@dataclass
class PlanStep:
    """Individual step in the orchestration plan."""
    step_number: int
    agent: str
    task: str
    status: str = "pending"
    result: Optional[str] = None
    tool_calls: list = None
    
    def __post_init__(self):
        if self.tool_calls is None:
            self.tool_calls = []
    
    def to_dict(self):
        return {
            "step_number": self.step_number,
            "agent": self.agent,
            "task": self.task,
            "status": self.status,
            "result": self.result,
            "tool_calls": self.tool_calls,
        }


@dataclass
class ExecutionState:
    """Tracks the state of ticket processing workflow."""
    ticket_id: str
    status: TicketStatus
    plan: list
    ticket_data: Optional[TicketData] = None
    research_results: Optional[dict] = None
    triage_results: Optional[dict] = None
    review_results: Optional[dict] = None
    proposed_response: Optional[str] = None
    human_feedback: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            "ticket_id": self.ticket_id,
            "status": self.status.value,
            "plan": [step.to_dict() for step in self.plan],
            "ticket_data": self.ticket_data.to_dict() if self.ticket_data else None,
            "research_results": self.research_results,
            "triage_results": self.triage_results,
            "review_results": self.review_results,
            "proposed_response": self.proposed_response,
            "human_feedback": self.human_feedback,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class OrchestratorAgent:
    """
    Orchestrator for the multi-agent ticketing system.
    
    Creates a bounded plan (max 5 steps) and manages the workflow:
    - Research Agent: Searches knowledge base
    - Triage Agent: Analyzes ticket details
    - Reviewer Agent: Validates proposed response
    """
    
    MAX_PLAN_STEPS = 5
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def create_plan(self, ticket: TicketData) -> ExecutionState:
        """
        Create a bounded execution plan for processing the ticket.
        
        Plan structure (max 5 steps):
        1. Research - Search knowledge base for similar issues
        2. Triage - Categorize and prioritize the ticket
        3. Reviewer - Check proposed response quality
        4. Human Approval - Present for user decision
        5. Record Result - Store in memory
        
        Args:
            ticket: The support ticket data
            
        Returns:
            ExecutionState with initial plan and status
        """
        plan = [
            PlanStep(
                step_number=1,
                agent="research",
                task=f"Search knowledge base for solutions to: {ticket.title}"
            ),
            PlanStep(
                step_number=2,
                agent="triage",
                task="Analyze ticket: determine category and priority"
            ),
            PlanStep(
                step_number=3,
                agent="reviewer",
                task="Review and compose response based on research"
            ),
            PlanStep(
                step_number=4,
                agent="human",
                task="Present for human approval"
            ),
            PlanStep(
                step_number=5,
                agent="recorder",
                task="Record approved response in system"
            ),
        ]
        
        state = ExecutionState(
            ticket_id=ticket.id,
            status=TicketStatus.RECEIVED,
            plan=plan,
            ticket_data=ticket,
        )
        
        self.logger.info(f"Created execution plan for ticket {ticket.id}: {len(plan)} steps")
        return state
    
    def update_plan_step(
        self,
        state: ExecutionState,
        step_number: int,
        status: str,
        result: Optional[str] = None,
        tool_calls: Optional[list] = None
    ) -> ExecutionState:
        """
        Update a specific plan step with execution results.
        
        Args:
            state: Current execution state
            step_number: Which step to update (1-indexed)
            status: Status of the step (pending, in_progress, completed, failed)
            result: Result data from the step
            tool_calls: List of tool calls made
            
        Returns:
            Updated execution state
        """
        if step_number < 1 or step_number > len(state.plan):
            self.logger.error(f"Invalid step number: {step_number}")
            return state
        
        step = state.plan[step_number - 1]
        step.status = status
        step.result = result
        if tool_calls:
            step.tool_calls = tool_calls
        
        # Update overall status based on current step
        if status == "completed":
            if step_number == 1:
                state.status = TicketStatus.RESEARCH_IN_PROGRESS
            elif step_number == 2:
                state.status = TicketStatus.TRIAGED
            elif step_number == 3:
                state.status = TicketStatus.REVIEWED
            elif step_number == 4:
                state.status = TicketStatus.PENDING_APPROVAL
            elif step_number == 5:
                state.status = TicketStatus.COMPLETED
        elif status == "failed":
            state.status = TicketStatus.REJECTED
        
        state.updated_at = datetime.now().isoformat()
        self.logger.info(f"Updated step {step_number} to {status}")
        return state
    
    def get_next_pending_step(self, state: ExecutionState) -> Optional[PlanStep]:
        """Get the next pending step in the plan."""
        for step in state.plan:
            if step.status == "pending":
                return step
        return None
    
    def is_plan_complete(self, state: ExecutionState) -> bool:
        """Check if all plan steps are completed."""
        return all(step.status == "completed" for step in state.plan)
    
    def serialize_state(self, state: ExecutionState) -> str:
        """Serialize state to JSON string for storage."""
        return json.dumps(state.to_dict(), indent=2)
    
    @staticmethod
    def deserialize_state(json_str: str) -> ExecutionState:
        """Deserialize state from JSON string."""
        data = json.loads(json_str)
        
        # Reconstruct objects
        ticket_data = None
        if data.get("ticket_data"):
            td = data["ticket_data"]
            ticket_data = TicketData(
                id=td["id"],
                title=td["title"],
                description=td["description"],
                category=td.get("category"),
                priority=Priority(td["priority"]) if td.get("priority") else None,
                requester_email=td.get("requester_email", ""),
                created_at=td.get("created_at", ""),
            )
        
        plan = []
        for step_data in data.get("plan", []):
            step = PlanStep(
                step_number=step_data["step_number"],
                agent=step_data["agent"],
                task=step_data["task"],
                status=step_data.get("status", "pending"),
                result=step_data.get("result"),
                tool_calls=step_data.get("tool_calls", []),
            )
            plan.append(step)
        
        state = ExecutionState(
            ticket_id=data["ticket_id"],
            status=TicketStatus(data["status"]),
            plan=plan,
            ticket_data=ticket_data,
            research_results=data.get("research_results"),
            triage_results=data.get("triage_results"),
            review_results=data.get("review_results"),
            proposed_response=data.get("proposed_response"),
            human_feedback=data.get("human_feedback"),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
        )
        
        return state
