"""
Persistence layer for runs, steps, approvals, and memory.

Implements checkpoint/resume logic and memory management with retention policies.
Distinguishes between:
- State: current workflow position (runs, steps)
- Memory: retained information for future interactions (preferences, facts)
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid
import json


# ============================================================================
# ENUMS
# ============================================================================

class RunStatus(str, Enum):
    """Status of a run."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"


class StepStatus(str, Enum):
    """Status of a step."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ApprovalAction(str, Enum):
    """Human approval action."""
    APPROVED = "approved"
    REJECTED = "rejected"
    PENDING = "pending"


class MemoryCategory(str, Enum):
    """Memory category for retention policy."""
    USER_PREFERENCE = "user_preference"  # Long retention
    TICKET_FACT = "ticket_fact"  # Medium retention
    SESSION_CONTEXT = "session_context"  # Short retention


# ============================================================================
# DATA MODELS
# ============================================================================

@dataclass
class RunCheckpoint:
    """Represents a run (ticket processing workflow)."""
    
    run_id: str
    user_id: str
    ticket_id: str
    status: RunStatus
    
    # Timestamps
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Progress tracking
    current_step_number: int = 0
    total_steps: int = 0
    
    # Metadata
    plan: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "run_id": self.run_id,
            "user_id": self.user_id,
            "ticket_id": self.ticket_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "current_step_number": self.current_step_number,
            "total_steps": self.total_steps,
            "plan": self.plan,
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunCheckpoint":
        """Deserialize from dict."""
        return cls(
            run_id=data["run_id"],
            user_id=data["user_id"],
            ticket_id=data["ticket_id"],
            status=RunStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else None,
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            current_step_number=data.get("current_step_number", 0),
            total_steps=data.get("total_steps", 0),
            plan=data.get("plan"),
            metadata=data.get("metadata", {}),
        )


@dataclass
class StepCheckpoint:
    """Represents a single step in a run."""
    
    step_id: str
    run_id: str
    step_number: int
    agent_role: str
    
    status: StepStatus
    
    # Timing
    started_at: datetime
    completed_at: Optional[datetime] = None
    
    # Execution
    task_description: str = ""
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    
    # Retry tracking (idempotency)
    retry_count: int = 0
    max_retries: int = 2
    execution_duration_ms: int = 0
    
    # Tool calls (audit trail)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "step_id": self.step_id,
            "run_id": self.run_id,
            "step_number": self.step_number,
            "agent_role": self.agent_role,
            "status": self.status.value,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "task_description": self.task_description,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "error": self.error,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "execution_duration_ms": self.execution_duration_ms,
            "tool_calls": self.tool_calls,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StepCheckpoint":
        """Deserialize from dict."""
        return cls(
            step_id=data["step_id"],
            run_id=data["run_id"],
            step_number=data["step_number"],
            agent_role=data["agent_role"],
            status=StepStatus(data["status"]),
            started_at=datetime.fromisoformat(data["started_at"]),
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            task_description=data.get("task_description", ""),
            input_data=data.get("input_data", {}),
            output_data=data.get("output_data", {}),
            error=data.get("error"),
            retry_count=data.get("retry_count", 0),
            max_retries=data.get("max_retries", 2),
            execution_duration_ms=data.get("execution_duration_ms", 0),
            tool_calls=data.get("tool_calls", []),
        )


@dataclass
class ApprovalCheckpoint:
    """Represents a human approval decision."""
    
    approval_id: str
    run_id: str
    
    action: ApprovalAction
    
    # Human decision
    approver_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    # Context
    proposed_action: str = ""
    proposed_response: str = ""
    reasoning: str = ""
    
    # Feedback
    feedback: str = ""
    suggestions: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "approval_id": self.approval_id,
            "run_id": self.run_id,
            "action": self.action.value,
            "approver_id": self.approver_id,
            "created_at": self.created_at.isoformat(),
            "proposed_action": self.proposed_action,
            "proposed_response": self.proposed_response,
            "reasoning": self.reasoning,
            "feedback": self.feedback,
            "suggestions": self.suggestions,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ApprovalCheckpoint":
        """Deserialize from dict."""
        return cls(
            approval_id=data["approval_id"],
            run_id=data["run_id"],
            action=ApprovalAction(data["action"]),
            approver_id=data.get("approver_id"),
            created_at=datetime.fromisoformat(data["created_at"]),
            proposed_action=data.get("proposed_action", ""),
            proposed_response=data.get("proposed_response", ""),
            reasoning=data.get("reasoning", ""),
            feedback=data.get("feedback", ""),
            suggestions=data.get("suggestions", ""),
        )


@dataclass
class MemoryItem:
    """Represents a retained memory (preference, fact, context)."""
    
    memory_id: str
    user_id: str
    
    category: MemoryCategory
    
    # Content
    key: str  # e.g., "preferred_language", "account_type"
    value: Any
    
    # Lifecycle
    created_at: datetime
    last_accessed_at: datetime
    expires_at: Optional[datetime] = None  # For retention policy
    
    # Context
    source_run_id: Optional[str] = None  # Which run created this memory
    tags: List[str] = field(default_factory=list)
    
    def is_expired(self) -> bool:
        """Check if memory has expired."""
        if self.expires_at is None:
            return False
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return {
            "memory_id": self.memory_id,
            "user_id": self.user_id,
            "category": self.category.value,
            "key": self.key,
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "last_accessed_at": self.last_accessed_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "source_run_id": self.source_run_id,
            "tags": self.tags,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryItem":
        """Deserialize from dict."""
        return cls(
            memory_id=data["memory_id"],
            user_id=data["user_id"],
            category=MemoryCategory(data["category"]),
            key=data["key"],
            value=data["value"],
            created_at=datetime.fromisoformat(data["created_at"]),
            last_accessed_at=datetime.fromisoformat(data["last_accessed_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]) if data.get("expires_at") else None,
            source_run_id=data.get("source_run_id"),
            tags=data.get("tags", []),
        )


# ============================================================================
# CHECKPOINT & RESUME LOGIC
# ============================================================================

class CheckpointManager:
    """Manages run checkpoints and resume logic."""
    
    def __init__(self):
        # In-memory storage (would be PostgreSQL in production)
        self.runs: Dict[str, RunCheckpoint] = {}
        self.steps: Dict[str, List[StepCheckpoint]] = {}  # run_id -> steps
        self.approvals: Dict[str, ApprovalCheckpoint] = {}  # run_id -> approval
        self.memory: Dict[str, List[MemoryItem]] = {}  # user_id -> memories
    
    # ========== RUN CHECKPOINTS ==========
    
    def create_run(self, user_id: str, ticket_id: str, plan: Dict[str, Any]) -> RunCheckpoint:
        """Create a new run checkpoint."""
        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        
        run = RunCheckpoint(
            run_id=run_id,
            user_id=user_id,
            ticket_id=ticket_id,
            status=RunStatus.PENDING,
            created_at=datetime.utcnow(),
            total_steps=len(plan.get("steps", [])),
            plan=plan,
        )
        
        self.runs[run_id] = run
        self.steps[run_id] = []
        
        return run
    
    def get_run(self, run_id: str) -> Optional[RunCheckpoint]:
        """Get run by ID."""
        return self.runs.get(run_id)
    
    def update_run_status(self, run_id: str, status: RunStatus):
        """Update run status."""
        run = self.runs.get(run_id)
        if run:
            run.status = status
            if status == RunStatus.IN_PROGRESS and not run.started_at:
                run.started_at = datetime.utcnow()
            elif status in (RunStatus.COMPLETED, RunStatus.FAILED):
                run.completed_at = datetime.utcnow()
    
    def get_unfinished_runs(self, user_id: str) -> List[RunCheckpoint]:
        """Get unfinished runs for user (for resume)."""
        unfinished = [
            run for run in self.runs.values()
            if run.user_id == user_id and run.status in (
                RunStatus.PENDING,
                RunStatus.IN_PROGRESS,
                RunStatus.AWAITING_APPROVAL,
            )
        ]
        return unfinished
    
    # ========== STEP CHECKPOINTS ==========
    
    def create_step(self, run_id: str, agent_role: str, task_description: str) -> StepCheckpoint:
        """Create a new step checkpoint."""
        run = self.runs.get(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")
        
        step_number = len(self.steps.get(run_id, [])) + 1
        step_id = f"STEP-{run_id}-{step_number}"
        
        step = StepCheckpoint(
            step_id=step_id,
            run_id=run_id,
            step_number=step_number,
            agent_role=agent_role,
            status=StepStatus.PENDING,
            started_at=datetime.utcnow(),
            task_description=task_description,
        )
        
        self.steps[run_id].append(step)
        run.current_step_number = step_number
        
        return step
    
    def get_step(self, step_id: str) -> Optional[StepCheckpoint]:
        """Get step by ID."""
        for steps in self.steps.values():
            for step in steps:
                if step.step_id == step_id:
                    return step
        return None
    
    def update_step_status(self, step_id: str, status: StepStatus, error: Optional[str] = None):
        """Update step status."""
        step = self.get_step(step_id)
        if step:
            step.status = status
            if status == StepStatus.COMPLETED:
                step.completed_at = datetime.utcnow()
            if error:
                step.error = error
    
    def record_tool_call(self, step_id: str, tool_name: str, input_args: Dict[str, Any], output: Dict[str, Any]):
        """Record a tool call in a step."""
        step = self.get_step(step_id)
        if step:
            step.tool_calls.append({
                "tool_name": tool_name,
                "input": input_args,
                "output": output,
                "timestamp": datetime.utcnow().isoformat(),
            })
    
    def record_step_output(self, step_id: str, output_data: Dict[str, Any]):
        """Record step output data."""
        step = self.get_step(step_id)
        if step:
            step.output_data = output_data
    
    def get_last_completed_step(self, run_id: str) -> Optional[StepCheckpoint]:
        """Get last completed step in run (for resume)."""
        steps = self.steps.get(run_id, [])
        for step in reversed(steps):
            if step.status == StepStatus.COMPLETED:
                return step
        return None
    
    # ========== APPROVALS ==========
    
    def create_approval_request(self, run_id: str, proposed_response: str, reasoning: str) -> ApprovalCheckpoint:
        """Create approval request."""
        approval_id = f"APPR-{uuid.uuid4().hex[:8].upper()}"
        
        approval = ApprovalCheckpoint(
            approval_id=approval_id,
            run_id=run_id,
            action=ApprovalAction.PENDING,
            proposed_response=proposed_response,
            reasoning=reasoning,
        )
        
        self.approvals[run_id] = approval
        self.update_run_status(run_id, RunStatus.AWAITING_APPROVAL)
        
        return approval
    
    def approve(self, approval_id: str, approver_id: str, feedback: str = ""):
        """Approve a request."""
        for approval in self.approvals.values():
            if approval.approval_id == approval_id:
                approval.action = ApprovalAction.APPROVED
                approval.approver_id = approver_id
                approval.feedback = feedback
                self.update_run_status(approval.run_id, RunStatus.APPROVED)
                return approval
        return None
    
    def reject(self, approval_id: str, approver_id: str, feedback: str = "", suggestions: str = ""):
        """Reject a request."""
        for approval in self.approvals.values():
            if approval.approval_id == approval_id:
                approval.action = ApprovalAction.REJECTED
                approval.approver_id = approver_id
                approval.feedback = feedback
                approval.suggestions = suggestions
                self.update_run_status(approval.run_id, RunStatus.REJECTED)
                return approval
        return None
    
    def get_approval(self, run_id: str) -> Optional[ApprovalCheckpoint]:
        """Get approval for run."""
        return self.approvals.get(run_id)
    
    # ========== MEMORY MANAGEMENT ==========
    
    def save_memory(
        self,
        user_id: str,
        category: MemoryCategory,
        key: str,
        value: Any,
        source_run_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> MemoryItem:
        """Save a memory item with retention policy."""
        memory_id = f"MEM-{uuid.uuid4().hex[:8].upper()}"
        
        # Set expiration based on category
        expires_at = None
        if category == MemoryCategory.USER_PREFERENCE:
            expires_at = datetime.utcnow() + timedelta(days=365)  # 1 year
        elif category == MemoryCategory.TICKET_FACT:
            expires_at = datetime.utcnow() + timedelta(days=30)  # 30 days
        elif category == MemoryCategory.SESSION_CONTEXT:
            expires_at = datetime.utcnow() + timedelta(hours=1)  # 1 hour
        
        memory = MemoryItem(
            memory_id=memory_id,
            user_id=user_id,
            category=category,
            key=key,
            value=value,
            created_at=datetime.utcnow(),
            last_accessed_at=datetime.utcnow(),
            expires_at=expires_at,
            source_run_id=source_run_id,
            tags=tags or [],
        )
        
        if user_id not in self.memory:
            self.memory[user_id] = []
        
        self.memory[user_id].append(memory)
        return memory
    
    def get_memory(self, user_id: str, key: str) -> Optional[Any]:
        """Get memory value by key (or None if expired)."""
        if user_id not in self.memory:
            return None
        
        for item in self.memory[user_id]:
            if item.key == key and not item.is_expired():
                item.last_accessed_at = datetime.utcnow()  # Update access time
                return item.value
        
        return None
    
    def get_all_memories(self, user_id: str) -> List[MemoryItem]:
        """Get all non-expired memories for user."""
        if user_id not in self.memory:
            return []
        
        return [m for m in self.memory[user_id] if not m.is_expired()]
    
    def cleanup_expired_memory(self, user_id: Optional[str] = None):
        """Remove expired memories (retention policy enforcement)."""
        if user_id:
            if user_id in self.memory:
                self.memory[user_id] = [m for m in self.memory[user_id] if not m.is_expired()]
        else:
            # Clean all users
            for uid in self.memory:
                self.memory[uid] = [m for m in self.memory[uid] if not m.is_expired()]


# ============================================================================
# GLOBAL CHECKPOINT MANAGER
# ============================================================================

checkpoint_manager = CheckpointManager()


# ============================================================================
# HELPER FUNCTIONS FOR AGENTS
# ============================================================================

def should_retry_step(step: StepCheckpoint) -> bool:
    """Check if step should be retried."""
    return step.status == StepStatus.FAILED and step.retry_count < step.max_retries


def mark_step_for_retry(step: StepCheckpoint):
    """Mark step as retryable."""
    step.retry_count += 1
    step.status = StepStatus.PENDING


if __name__ == "__main__":
    # Quick test
    print("\n" + "="*70)
    print("CHECKPOINT & PERSISTENCE TESTING")
    print("="*70)
    
    mgr = CheckpointManager()
    
    # Create run
    plan = {"steps": [
        {"agent": "triage", "task": "Analyze"},
        {"agent": "research", "task": "Search"},
        {"agent": "reviewer", "task": "Review"},
    ]}
    
    run = mgr.create_run("user-123", "TKT-001", plan)
    print(f"\n✓ Created run: {run.run_id}")
    
    # Create step
    step = mgr.create_step(run.run_id, "triage", "Analyze ticket content")
    print(f"✓ Created step: {step.step_id}")
    
    # Record tool call
    mgr.record_tool_call(step.step_id, "get_ticket", {"ticket_id": "TKT-001"}, {"success": True})
    print(f"✓ Recorded tool call")
    
    # Update step
    mgr.update_step_status(step.step_id, StepStatus.COMPLETED)
    print(f"✓ Marked step completed")
    
    # Save memory
    memory = mgr.save_memory("user-123", MemoryCategory.USER_PREFERENCE, "language", "en", tags=["preference"])
    print(f"✓ Saved memory: {memory.key} = {memory.value}")
    
    # Retrieve memory
    value = mgr.get_memory("user-123", "language")
    print(f"✓ Retrieved memory: {value}")
    
    # Resume unfinished runs
    unfinished = mgr.get_unfinished_runs("user-123")
    print(f"✓ Found {len(unfinished)} unfinished runs")
    
    print("\n" + "="*70)
