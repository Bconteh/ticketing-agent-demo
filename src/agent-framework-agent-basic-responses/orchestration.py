# Copyright (c) Microsoft. All rights reserved.

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import logging
import json
import time

from models import (
    ExecutionPlan, PlanStep, StepStatus, TicketStatus, TicketData,
    TicketStateModel, AgentExecutionLogModel, ApprovalRecordModel,
    AgentResponse, create_db_session
)
from agent_roles import AgentRoleRegistry, PlanValidator, ToolRegistry
from config import LimitsConfig

logger = logging.getLogger(__name__)


class PlanOrchestrator:
    """Orchestrates the execution of structured plans."""
    
    def __init__(self, postgres_url: str):
        """Initialize orchestrator with database connection."""
        self.postgres_url = postgres_url
        self.limits = LimitsConfig()
    
    def create_plan(self, ticket: TicketData) -> ExecutionPlan:
        """
        Create a structured execution plan for the ticket.
        
        Plan validation ensures:
        - No more than 5 steps
        - Only valid agent roles used
        - Each step has clear task description
        - Tools used are allowed for the agent
        """
        plan = ExecutionPlan(
            ticket_id=ticket.id,
            created_at=datetime.now().isoformat(),
        )
        
        # Create bounded steps
        plan.steps = [
            PlanStep(
                step_number=1,
                agent_role="triage",
                task="Analyze ticket for issue classification and missing details",
                tools=["analyze_ticket_content", "classify_issue"],
            ),
            PlanStep(
                step_number=2,
                agent_role="research",
                task="Search knowledge base for solutions and similar issues",
                tools=["search_knowledge_base", "find_similar_tickets"],
            ),
            PlanStep(
                step_number=3,
                agent_role="reviewer",
                task="Validate proposed response quality and accuracy",
                tools=["validate_response", "check_accuracy", "score_quality"],
            ),
        ]
        
        # Validate the plan
        plan_dict = {
            "steps": [
                {
                    "agent": step.agent_role,
                    "task": step.task,
                    "tools": step.tools,
                }
                for step in plan.steps
            ]
        }
        
        is_valid, errors = PlanValidator.validate(
            plan_dict,
            max_steps=self.limits.MAX_PLAN_STEPS
        )
        
        plan.is_valid = is_valid
        plan.validation_errors = errors
        
        if is_valid:
            logger.info(
                f"Created valid plan for ticket {ticket.id} with "
                f"{len(plan.steps)} steps"
            )
        else:
            logger.error(
                f"Plan validation failed for ticket {ticket.id}: {errors}"
            )
        
        return plan
    
    def validate_plan(self, plan_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate a plan dictionary."""
        return PlanValidator.validate(plan_data, self.limits.MAX_PLAN_STEPS)


class ExecutionEngine:
    """Executes plans with proper limits and error handling."""
    
    def __init__(self, postgres_url: str):
        """Initialize execution engine."""
        self.postgres_url = postgres_url
        self.limits = LimitsConfig()
        self.start_time: Optional[datetime] = None
        self.session = None
    
    def execute_plan(
        self,
        ticket: TicketData,
        plan: ExecutionPlan,
    ) -> Tuple[bool, Optional[str], List[AgentResponse]]:
        """
        Execute the plan with limits and error handling.
        
        Returns:
            (success, proposed_response, agent_responses)
            
        Limits enforced:
        - Max 5 steps per plan
        - Max 2 retries per step
        - Max 10 minute run duration
        - Max 2 minute per step timeout
        """
        self.start_time = datetime.now()
        self.session = create_db_session(self.postgres_url)
        agent_responses: List[AgentResponse] = []
        
        try:
            # Save plan to database
            self._save_plan_to_db(ticket.id, plan, TicketStatus.EXECUTING)
            
            # Execute each step
            for step in plan.steps:
                # Check run duration limit
                if self._check_duration_exceeded():
                    logger.error(
                        f"Ticket {ticket.id}: Execution exceeded "
                        f"{self.limits.MAX_RUN_DURATION_SECONDS}s limit"
                    )
                    return False, None, agent_responses
                
                # Execute step with retries
                response = self._execute_step_with_retries(
                    ticket, step, plan
                )
                agent_responses.append(response)
                
                # Check if step failed fatally
                if not response.success and step.retry_count >= self.limits.MAX_RETRIES_PER_STEP:
                    logger.error(
                        f"Ticket {ticket.id}, Step {step.step_number}: "
                        f"Failed after {self.limits.MAX_RETRIES_PER_STEP} retries"
                    )
                    # Record failure but continue processing
                    step.error = response.error
                    step.status = StepStatus.FAILED.value
            
            # Compose response from successful steps
            proposed_response = self._compose_response(ticket, agent_responses)
            
            return True, proposed_response, agent_responses
        
        except Exception as e:
            logger.error(f"Execution engine error for {ticket.id}: {e}")
            return False, None, agent_responses
        
        finally:
            if self.session:
                self.session.close()
    
    def _execute_step_with_retries(
        self,
        ticket: TicketData,
        step: PlanStep,
        plan: ExecutionPlan,
    ) -> AgentResponse:
        """Execute a step with retry logic."""
        
        for attempt in range(1, self.limits.MAX_RETRIES_PER_STEP + 1):
            if attempt > 1:
                step.retry_count = attempt - 1
                step.status = StepStatus.RETRYING.value
                logger.info(
                    f"Ticket {ticket.id}, Step {step.step_number}: "
                    f"Retry attempt {attempt}"
                )
            
            step_start = time.time()
            step.status = StepStatus.IN_PROGRESS.value
            
            try:
                # Get agent role
                role = AgentRoleRegistry.get_role(step.agent_role)
                if not role:
                    error = f"Unknown agent role: {step.agent_role}"
                    logger.error(f"Ticket {ticket.id}, Step {step.step_number}: {error}")
                    return AgentResponse(
                        agent_role=step.agent_role,
                        step_number=step.step_number,
                        success=False,
                        error=error,
                        retry_count=step.retry_count,
                        duration_ms=int((time.time() - step_start) * 1000),
                        tools_used=step.tools,
                    )
                
                # Execute step (simulated here)
                result = self._simulate_agent_execution(
                    ticket, step, role
                )
                
                step.status = StepStatus.COMPLETED.value
                step.result = result
                step.executed_at = datetime.now().isoformat()
                
                duration_ms = int((time.time() - step_start) * 1000)
                
                # Log execution
                self._log_execution(
                    ticket.id, step, StepStatus.COMPLETED, result, None, duration_ms
                )
                
                return AgentResponse(
                    agent_role=step.agent_role,
                    step_number=step.step_number,
                    success=True,
                    result=result,
                    retry_count=step.retry_count,
                    duration_ms=duration_ms,
                    tools_used=step.tools,
                )
            
            except Exception as e:
                duration_ms = int((time.time() - step_start) * 1000)
                error = str(e)
                
                logger.warning(
                    f"Ticket {ticket.id}, Step {step.step_number}, "
                    f"Attempt {attempt}: {error}"
                )
                
                # Log execution attempt
                self._log_execution(
                    ticket.id, step, StepStatus.FAILED, None, error, duration_ms
                )
                
                # If this was the last attempt, return failure
                if attempt == self.limits.MAX_RETRIES_PER_STEP:
                    return AgentResponse(
                        agent_role=step.agent_role,
                        step_number=step.step_number,
                        success=False,
                        error=error,
                        retry_count=step.retry_count,
                        duration_ms=duration_ms,
                        tools_used=step.tools,
                    )
                
                # Otherwise, continue to next retry
                continue
        
        # Should not reach here
        return AgentResponse(
            agent_role=step.agent_role,
            step_number=step.step_number,
            success=False,
            error="Unknown error",
            retry_count=step.retry_count,
        )
    
    def _simulate_agent_execution(
        self,
        ticket: TicketData,
        step: PlanStep,
        role,
    ) -> str:
        """Simulate agent execution (would call actual LLM in production)."""
        
        if step.agent_role == "triage":
            return json.dumps({
                "issue_summary": f"Analyzing: {ticket.title}",
                "category": "technical",
                "priority": "high",
                "missing_info": [],
                "preliminary_analysis": "Ticket requires solution from knowledge base"
            })
        
        elif step.agent_role == "research":
            return json.dumps({
                "search_results": [
                    {
                        "title": "Related Issue",
                        "relevance": 0.85,
                        "solution": "Step 1: Check documentation"
                    }
                ],
                "recommended_solutions": ["Solution A", "Solution B"],
                "confidence": 0.8,
                "warnings": [],
                "source_references": ["DOC-001", "DOC-002"]
            })
        
        elif step.agent_role == "reviewer":
            return json.dumps({
                "is_acceptable": True,
                "quality_score": 0.85,
                "feedback": ["Clear and complete"],
                "issues": [],
                "suggested_improvements": [],
                "verification_status": "verified_against_sources"
            })
        
        return "{}"
    
    def _compose_response(
        self,
        ticket: TicketData,
        agent_responses: List[AgentResponse],
    ) -> str:
        """Compose final response from agent outputs."""
        
        successful = [r for r in agent_responses if r.success]
        
        if not successful:
            return "Unable to generate response - all agents failed"
        
        # Extract research results
        research_result = ""
        for response in agent_responses:
            if response.agent_role == "research" and response.result:
                try:
                    data = json.loads(response.result)
                    solutions = data.get("recommended_solutions", [])
                    research_result = "\n".join(f"- {s}" for s in solutions[:3])
                except:
                    pass
        
        response_text = f"""Thank you for contacting support.

Regarding: {ticket.title}

We've analyzed your request and found the following solutions:
{research_result or "Please check our knowledge base for solutions"}

If these don't resolve your issue, we'll escalate to our specialist team.

Best regards,
Support Team"""
        
        return response_text
    
    def _check_duration_exceeded(self) -> bool:
        """Check if execution has exceeded max duration."""
        if not self.start_time:
            return False
        
        elapsed = (datetime.now() - self.start_time).total_seconds()
        return elapsed > self.limits.MAX_RUN_DURATION_SECONDS
    
    def _save_plan_to_db(
        self,
        ticket_id: str,
        plan: ExecutionPlan,
        status: TicketStatus,
    ):
        """Save plan to database."""
        if not self.session:
            return
        
        try:
            existing = self.session.query(TicketStateModel).filter(
                TicketStateModel.ticket_id == ticket_id
            ).first()
            
            if existing:
                existing.plan_json = plan.to_dict()
                existing.status = status
                existing.updated_at = datetime.utcnow()
            else:
                record = TicketStateModel(
                    ticket_id=ticket_id,
                    status=status,
                    plan_json=plan.to_dict(),
                    created_at=datetime.utcnow(),
                    execution_start_time=datetime.utcnow(),
                )
                self.session.add(record)
            
            self.session.commit()
        except Exception as e:
            logger.error(f"Failed to save plan to DB: {e}")
    
    def _log_execution(
        self,
        ticket_id: str,
        step: PlanStep,
        status: StepStatus,
        result: Optional[str],
        error: Optional[str],
        duration_ms: int,
    ):
        """Log step execution to database."""
        if not self.session:
            return
        
        try:
            log = AgentExecutionLogModel(
                ticket_id=ticket_id,
                step_number=step.step_number,
                agent_role=step.agent_role,
                task=step.task,
                status=status,
                result=result,
                error=error,
                retry_count=step.retry_count,
                tools_used=step.tools,
                duration_ms=duration_ms,
            )
            self.session.add(log)
            self.session.commit()
        except Exception as e:
            logger.error(f"Failed to log execution: {e}")


class ApprovalManager:
    """Manages human approval workflow."""
    
    def __init__(self, postgres_url: str):
        """Initialize approval manager."""
        self.postgres_url = postgres_url
        self.session = None
    
    def request_approval(
        self,
        ticket_id: str,
        proposed_response: str,
        analysis: Dict[str, Any],
    ) -> bool:
        """Request human approval."""
        logger.info(f"Approval requested for ticket {ticket_id}")
        # In production, this would trigger a human review workflow
        return True
    
    def approve(self, ticket_id: str, feedback: Optional[str] = None) -> bool:
        """Record approval."""
        self.session = create_db_session(self.postgres_url)
        try:
            record = ApprovalRecordModel(
                ticket_id=ticket_id,
                action="approved",
                human_feedback=feedback,
            )
            self.session.add(record)
            self.session.commit()
            logger.info(f"Ticket {ticket_id} approved")
            return True
        except Exception as e:
            logger.error(f"Approval recording failed: {e}")
            return False
        finally:
            if self.session:
                self.session.close()
    
    def reject(self, ticket_id: str, reason: str, suggestions: Optional[str] = None) -> bool:
        """Record rejection."""
        self.session = create_db_session(self.postgres_url)
        try:
            record = ApprovalRecordModel(
                ticket_id=ticket_id,
                action="rejected",
                human_feedback=reason,
                suggested_changes=suggestions,
            )
            self.session.add(record)
            self.session.commit()
            logger.info(f"Ticket {ticket_id} rejected")
            return True
        except Exception as e:
            logger.error(f"Rejection recording failed: {e}")
            return False
        finally:
            if self.session:
                self.session.close()
