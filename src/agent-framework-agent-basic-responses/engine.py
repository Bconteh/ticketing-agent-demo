"""
Multi-Agent Ticketing System Engine

Orchestrates the complete workflow:
1. Accept support ticket
2. Create execution plan
3. Execute specialized agents
4. Manage state and memory
5. Request human approval
6. Record final result
"""

import logging
from typing import Optional, Dict
from datetime import datetime

from orchestrator import (
    OrchestratorAgent,
    TicketData,
    ExecutionState,
    TicketStatus,
    Priority
)
from agents import (
    ResearchAgent,
    TriageAgent,
    ReviewerAgent,
)
from memory import (
    StateStore,
    MemoryManager,
    ApprovalWorkflow
)

logger = logging.getLogger(__name__)


class TicketingSystemEngine:
    """
    Main engine for multi-agent ticketing system.
    
    Orchestrates workflow:
    - Accepts tickets
    - Creates bounded execution plans
    - Coordinates specialist agents
    - Manages state and memory
    - Handles human approvals
    """
    
    def __init__(self, storage_dir: str = "/tmp/ticketing_agent"):
        """Initialize the ticketing system engine."""
        self.orchestrator = OrchestratorAgent()
        self.research_agent = ResearchAgent()
        self.triage_agent = TriageAgent()
        self.reviewer_agent = ReviewerAgent()
        
        self.state_store = StateStore(storage_dir)
        self.memory = MemoryManager()
        self.approval_workflow = ApprovalWorkflow()
        
        self.logger = logging.getLogger(__name__)
    
    def process_ticket(self, ticket: TicketData) -> ExecutionState:
        """
        Process a support ticket through the multi-agent system.
        
        Workflow:
        1. Create execution plan (bounded to 5 steps)
        2. Run Research Agent to search knowledge base
        3. Run Triage Agent to categorize and prioritize
        4. Run Reviewer Agent to validate response
        5. Request human approval
        6. Record approved response
        
        Args:
            ticket: The support ticket to process
            
        Returns:
            Updated ExecutionState with complete processing history
        """
        self.logger.info(f"Starting ticket processing for {ticket.id}: {ticket.title}")
        
        # Step 1: Create bounded execution plan
        state = self.orchestrator.create_plan(ticket)
        self.state_store.save_state(state)
        
        # Step 2: Research Agent - Search knowledge base
        self.logger.info(f"Step 1/5: Research agent searching knowledge base...")
        state = self._execute_research_step(state)
        self.state_store.save_state(state)
        
        # Step 3: Triage Agent - Categorize and prioritize
        self.logger.info(f"Step 2/5: Triage agent analyzing ticket...")
        state = self._execute_triage_step(state)
        self.state_store.save_state(state)
        
        # Step 4: Reviewer Agent - Validate and compose response
        self.logger.info(f"Step 3/5: Reviewer agent checking response quality...")
        state = self._execute_review_step(state)
        self.state_store.save_state(state)
        
        # Step 5: Request human approval
        self.logger.info(f"Step 4/5: Requesting human approval...")
        state = self._execute_approval_step(state)
        self.state_store.save_state(state)
        
        # Step 6: Record final result
        self.logger.info(f"Step 5/5: Recording approved response...")
        state = self._execute_recording_step(state)
        self.state_store.save_state(state)
        
        self.logger.info(f"Ticket {ticket.id} processing complete. Status: {state.status.value}")
        return state
    
    def _execute_research_step(self, state: ExecutionState) -> ExecutionState:
        """Execute research agent step."""
        try:
            ticket = state.ticket_data
            
            # Run research agent
            research_result = self.research_agent.search_knowledge_base(
                query=f"{ticket.title} {ticket.description}",
                ticket_title=ticket.title
            )
            
            # Store results
            state.research_results = {
                "query": research_result.query,
                "similar_issues": research_result.similar_issues,
                "suggested_solutions": research_result.suggested_solutions,
                "confidence_score": research_result.confidence_score
            }
            
            # Store tool calls in memory
            for tool_call in research_result.tool_calls:
                self.memory.store_tool_result(
                    ticket_id=ticket.id,
                    agent="research",
                    tool_name=tool_call.tool_name,
                    tool_input=tool_call.tool_input,
                    tool_output=tool_call.tool_output
                )
            
            # Store decision
            self.memory.store_agent_decision(
                ticket_id=ticket.id,
                agent="research",
                decision=f"Found {len(research_result.similar_issues)} similar issues",
                reasoning="Knowledge base search completed with keyword matching",
                confidence=research_result.confidence_score
            )
            
            # Update state
            state = self.orchestrator.update_plan_step(
                state,
                step_number=1,
                status="completed",
                result=f"Found {len(research_result.similar_issues)} similar issues with {len(research_result.suggested_solutions)} solutions",
                tool_calls=[(tc.tool_name, tc.tool_input) for tc in research_result.tool_calls]
            )
            
            return state
        except Exception as e:
            self.logger.error(f"Research step failed: {e}")
            return self.orchestrator.update_plan_step(
                state,
                step_number=1,
                status="failed",
                result=f"Error: {str(e)}"
            )
    
    def _execute_triage_step(self, state: ExecutionState) -> ExecutionState:
        """Execute triage agent step."""
        try:
            ticket = state.ticket_data
            
            # Run triage agent
            triage_result = self.triage_agent.analyze_ticket(
                ticket_title=ticket.title,
                ticket_description=ticket.description
            )
            
            # Store results
            state.triage_results = {
                "category": triage_result.category,
                "priority": triage_result.priority,
                "impact_assessment": triage_result.impact_assessment
            }
            
            # Update ticket priority
            state.ticket_data.priority = Priority(triage_result.priority)
            state.ticket_data.category = triage_result.category
            
            # Store tool calls in memory
            for tool_call in triage_result.tool_calls:
                self.memory.store_tool_result(
                    ticket_id=ticket.id,
                    agent="triage",
                    tool_name=tool_call.tool_name,
                    tool_input=tool_call.tool_input,
                    tool_output=tool_call.tool_output
                )
            
            # Store decision
            self.memory.store_agent_decision(
                ticket_id=ticket.id,
                agent="triage",
                decision=f"Categorized as {triage_result.category}, Priority: {triage_result.priority}",
                reasoning=f"Impact: {triage_result.impact_assessment}",
                confidence=0.85
            )
            
            # Update state
            state = self.orchestrator.update_plan_step(
                state,
                step_number=2,
                status="completed",
                result=f"Category: {triage_result.category}, Priority: {triage_result.priority}",
                tool_calls=[(tc.tool_name, tc.tool_input) for tc in triage_result.tool_calls]
            )
            
            return state
        except Exception as e:
            self.logger.error(f"Triage step failed: {e}")
            return self.orchestrator.update_plan_step(
                state,
                step_number=2,
                status="failed",
                result=f"Error: {str(e)}"
            )
    
    def _execute_review_step(self, state: ExecutionState) -> ExecutionState:
        """Execute reviewer agent step."""
        try:
            ticket = state.ticket_data
            
            # Compose proposed response from research results
            proposed_response = self._compose_response(state)
            state.proposed_response = proposed_response
            
            # Run reviewer agent
            review_result = self.reviewer_agent.review_response(
                proposed_response=proposed_response,
                ticket_title=ticket.title,
                research_data=state.research_results or {},
                triage_data=state.triage_results or {}
            )
            
            # Store results
            state.review_results = {
                "is_acceptable": review_result.is_acceptable,
                "quality_score": review_result.quality_score,
                "feedback": review_result.feedback,
                "suggested_improvements": review_result.suggested_improvements
            }
            
            # Store tool calls in memory
            for tool_call in review_result.tool_calls:
                self.memory.store_tool_result(
                    ticket_id=ticket.id,
                    agent="reviewer",
                    tool_name=tool_call.tool_name,
                    tool_input=tool_call.tool_input,
                    tool_output=tool_call.tool_output
                )
            
            # Store decision
            self.memory.store_agent_decision(
                ticket_id=ticket.id,
                agent="reviewer",
                decision="acceptable" if review_result.is_acceptable else "needs_improvement",
                reasoning="; ".join(review_result.feedback),
                confidence=review_result.quality_score
            )
            
            # Update state
            state = self.orchestrator.update_plan_step(
                state,
                step_number=3,
                status="completed",
                result=f"Quality Score: {review_result.quality_score:.2f}, Acceptable: {review_result.is_acceptable}",
                tool_calls=[(tc.tool_name, tc.tool_input) for tc in review_result.tool_calls]
            )
            
            return state
        except Exception as e:
            self.logger.error(f"Review step failed: {e}")
            return self.orchestrator.update_plan_step(
                state,
                step_number=3,
                status="failed",
                result=f"Error: {str(e)}"
            )
    
    def _execute_approval_step(self, state: ExecutionState) -> ExecutionState:
        """Execute human approval step."""
        try:
            ticket = state.ticket_data
            
            # Create approval request
            self.approval_workflow.request_approval(
                ticket_id=ticket.id,
                proposed_response=state.proposed_response or "",
                triage_data=state.triage_results or {},
                research_data=state.research_results or {},
                reviewer_feedback="; ".join(state.review_results.get("feedback", []) if state.review_results else [])
            )
            
            # Update state
            state = self.orchestrator.update_plan_step(
                state,
                step_number=4,
                status="completed",
                result="Approval request created and awaiting human review"
            )
            
            return state
        except Exception as e:
            self.logger.error(f"Approval step failed: {e}")
            return self.orchestrator.update_plan_step(
                state,
                step_number=4,
                status="failed",
                result=f"Error: {str(e)}"
            )
    
    def _execute_recording_step(self, state: ExecutionState) -> ExecutionState:
        """Execute recording step (placeholder for approved responses)."""
        try:
            ticket = state.ticket_data
            approval_status = self.approval_workflow.get_approval_status(ticket.id)
            
            if approval_status and approval_status.get("human_decision") == "approved":
                state.status = TicketStatus.COMPLETED
                result_msg = "Response approved and recorded"
            else:
                state.status = TicketStatus.PENDING_APPROVAL
                result_msg = "Awaiting human approval"
            
            # Update state
            state = self.orchestrator.update_plan_step(
                state,
                step_number=5,
                status="completed",
                result=result_msg
            )
            
            return state
        except Exception as e:
            self.logger.error(f"Recording step failed: {e}")
            return self.orchestrator.update_plan_step(
                state,
                step_number=5,
                status="failed",
                result=f"Error: {str(e)}"
            )
    
    def _compose_response(self, state: ExecutionState) -> str:
        """Compose a customer response from research and triage results."""
        solutions = state.research_results.get("suggested_solutions", []) if state.research_results else []
        priority = state.ticket_data.priority.value if state.ticket_data.priority else "medium"
        
        response_parts = [
            f"Thank you for contacting support regarding: {state.ticket_data.title}",
            "",
            "We've analyzed your request and found the following solutions:"
        ]
        
        for i, solution in enumerate(solutions[:3], 1):
            response_parts.append(f"{i}. {solution}")
        
        response_parts.extend([
            "",
            "If these steps don't resolve your issue, please let us know and we'll escalate to our specialist team.",
            "Your ticket has been marked as priority: " + priority.upper()
        ])
        
        return "\n".join(response_parts)
    
    def approve_ticket(
        self,
        ticket_id: str,
        human_feedback: Optional[str] = None,
        modifications: Optional[str] = None
    ) -> bool:
        """
        Record human approval of a ticket response.
        
        Args:
            ticket_id: Ticket ID to approve
            human_feedback: Optional feedback from human
            modifications: Optional modifications to response
            
        Returns:
            True if approval recorded successfully
        """
        success = self.approval_workflow.approve(
            ticket_id=ticket_id,
            human_feedback=human_feedback,
            modifications=modifications
        )
        
        if success:
            # Update state if stored
            state = self.state_store.load_state(ticket_id)
            if state:
                state.status = TicketStatus.APPROVED
                state.human_feedback = human_feedback
                self.state_store.save_state(state)
        
        return success
    
    def reject_ticket(
        self,
        ticket_id: str,
        reason: str,
        suggested_changes: Optional[str] = None
    ) -> bool:
        """
        Record human rejection of a ticket response.
        
        Args:
            ticket_id: Ticket ID to reject
            reason: Reason for rejection
            suggested_changes: Optional suggestions for improvement
            
        Returns:
            True if rejection recorded successfully
        """
        success = self.approval_workflow.reject(
            ticket_id=ticket_id,
            reason=reason,
            suggested_changes=suggested_changes
        )
        
        if success:
            # Update state if stored
            state = self.state_store.load_state(ticket_id)
            if state:
                state.status = TicketStatus.REJECTED
                state.human_feedback = reason
                self.state_store.save_state(state)
        
        return success
    
    def get_ticket_status(self, ticket_id: str) -> Optional[Dict]:
        """
        Get current status and history of a ticket.
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Dictionary with ticket status and processing history
        """
        state = self.state_store.load_state(ticket_id)
        if not state:
            return None
        
        history = self.memory.get_complete_history(ticket_id)
        approval = self.approval_workflow.get_approval_status(ticket_id)
        
        return {
            "ticket_id": ticket_id,
            "status": state.status.value,
            "plan": [step.to_dict() for step in state.plan],
            "research_results": state.research_results,
            "triage_results": state.triage_results,
            "review_results": state.review_results,
            "proposed_response": state.proposed_response,
            "tool_history": history["tool_results"],
            "agent_decisions": history["agent_decisions"],
            "approval_status": approval,
            "created_at": state.created_at,
            "updated_at": state.updated_at
        }
    
    def list_all_tickets(self) -> list:
        """Get list of all processed tickets."""
        return self.state_store.list_tickets()
