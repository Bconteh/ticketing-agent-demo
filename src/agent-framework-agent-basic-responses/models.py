# Copyright (c) Microsoft. All rights reserved.

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine, Column, String, Text, DateTime, Integer, JSON, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import logging
import json

logger = logging.getLogger(__name__)

Base = declarative_base()


class StepStatus(str, Enum):
    """Step execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class TicketStatus(str, Enum):
    """Ticket processing status."""
    RECEIVED = "received"
    PLANNING = "planning"
    EXECUTING = "executing"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class PlanStep:
    """A single step in the execution plan."""
    step_number: int
    agent_role: str  # 'triage', 'research', 'reviewer'
    task: str
    tools: List[str] = field(default_factory=list)
    status: str = StepStatus.PENDING.value
    result: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    executed_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "agent_role": self.agent_role,
            "task": self.task,
            "tools": self.tools,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "retry_count": self.retry_count,
            "executed_at": self.executed_at,
        }


@dataclass
class ExecutionPlan:
    """The structured execution plan."""
    ticket_id: str
    created_at: str
    steps: List[PlanStep] = field(default_factory=list)
    validation_errors: List[str] = field(default_factory=list)
    is_valid: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "ticket_id": self.ticket_id,
            "created_at": self.created_at,
            "steps": [step.to_dict() for step in self.steps],
            "validation_errors": self.validation_errors,
            "is_valid": self.is_valid,
        }
    
    def get_pending_step(self) -> Optional[PlanStep]:
        """Get the first pending step."""
        for step in self.steps:
            if step.status == StepStatus.PENDING.value:
                return step
        return None
    
    def all_steps_completed(self) -> bool:
        """Check if all steps are completed or failed."""
        return all(
            step.status in [StepStatus.COMPLETED.value, StepStatus.FAILED.value]
            for step in self.steps
        )


@dataclass
class TicketData:
    """Support ticket information."""
    id: str
    title: str
    description: str
    requester_email: str
    priority: str = "medium"
    category: str = ""
    created_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


@dataclass
class AgentResponse:
    """Response from an agent."""
    agent_role: str
    step_number: int
    success: bool
    result: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    duration_ms: int = 0
    tools_used: List[str] = field(default_factory=list)


# SQLAlchemy ORM Models

class TicketStateModel(Base):
    """ORM model for ticket state in PostgreSQL."""
    __tablename__ = "ticket_states"
    
    ticket_id = Column(String, primary_key=True)
    status = Column(SQLEnum(TicketStatus), default=TicketStatus.RECEIVED)
    plan_json = Column(JSON)  # Serialized ExecutionPlan
    ticket_json = Column(JSON)  # Serialized TicketData
    proposed_response = Column(Text, nullable=True)
    human_feedback = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    execution_start_time = Column(DateTime, nullable=True)
    execution_end_time = Column(DateTime, nullable=True)


class AgentExecutionLogModel(Base):
    """ORM model for agent execution logs."""
    __tablename__ = "agent_execution_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String, index=True)
    step_number = Column(Integer)
    agent_role = Column(String)
    task = Column(Text)
    status = Column(SQLEnum(StepStatus))
    result = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    tools_used = Column(JSON, default=list)
    duration_ms = Column(Integer)
    executed_at = Column(DateTime, default=datetime.utcnow)


class ApprovalRecordModel(Base):
    """ORM model for approval decisions."""
    __tablename__ = "approval_records"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_id = Column(String, index=True)
    action = Column(String)  # 'approved' or 'rejected'
    human_feedback = Column(Text, nullable=True)
    suggested_changes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


def create_db_session(postgres_url: str):
    """Create a database session."""
    engine = create_engine(postgres_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()
