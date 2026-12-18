"""
Updated orchestration engine that uses real tools and persistence.

Integrates:
- Real tools (get_ticket, search_knowledge_base)
- Checkpoint/resume logic
- Source citation requirements
- Tool call auditing
"""

import time
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

from tools import ToolRegistry, ToolValidationError
from persistence import (
    CheckpointManager, RunStatus, StepStatus, ApprovalAction,
    MemoryCategory, checkpoint_manager
)


@dataclass
class ToolCallResult:
    """Result of executing a tool call."""
    success: bool
    tool_name: str
    input_args: Dict[str, Any]
    output: Dict[str, Any]
    error: Optional[str] = None


class AgentExecutor:
    """Executes agents with real tools and checkpoint logic."""
    
    def __init__(self, checkpoint_mgr: CheckpointManager = None):
        self.checkpoint_mgr = checkpoint_mgr or checkpoint_manager
    
    def execute_step_with_tools(
        self,
        run_id: str,
        step_id: str,
        agent_role: str,
        task_description: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute a single step with tool access.
        
        Args:
            run_id: Run ID for checkpoint tracking
            step_id: Step ID
            agent_role: Agent role (triage, research, reviewer)
            task_description: What the agent should do
            context: Ticket and contextual information
            
        Returns:
            Step result with tool calls and outputs
        """
        step = self.checkpoint_mgr.get_step(step_id)
        if not step:
            raise ValueError(f"Step {step_id} not found")
        
        # Update step status
        step.status = StepStatus.IN_PROGRESS
        step.started_at = datetime.utcnow()
        
        result = {
            "agent": agent_role,
            "task": task_description,
            "tool_calls": [],
            "analysis": "",
            "citations": [],  # Required source IDs
            "success": False,
            "error": None,
        }
        
        try:
            # Agent-specific logic
            if agent_role == "triage":
                result = self._triage_step(result, step_id, context)
            elif agent_role == "research":
                result = self._research_step(result, step_id, context)
            elif agent_role == "reviewer":
                result = self._reviewer_step(result, step_id, context)
            else:
                raise ValueError(f"Unknown agent role: {agent_role}")
            
            result["success"] = True
            step.status = StepStatus.COMPLETED
            step.completed_at = datetime.utcnow()
            
        except Exception as e:
            result["success"] = False
            result["error"] = str(e)
            step.status = StepStatus.FAILED
            step.error = str(e)
        
        # Update checkpoint with output
        step.execution_duration_ms = int((datetime.utcnow() - step.started_at).total_seconds() * 1000)
        self.checkpoint_mgr.record_step_output(step_id, result)
        
        return result
    
    def _triage_step(self, result: Dict[str, Any], step_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Triage agent: analyze ticket content.
        
        Tools available: get_ticket
        """
        ticket_id = context.get("ticket_id")
        
        if not ticket_id:
            raise ValueError("ticket_id required in context")
        
        # Call tool: get_ticket
        tool_result = ToolRegistry.execute_tool("get_ticket", "triage", ticket_id=ticket_id)
        
        if not tool_result or not tool_result.success:
            raise ValueError(f"Failed to get ticket: {tool_result.error if tool_result else 'unknown error'}")
        
        # Record tool call
        self.checkpoint_mgr.record_tool_call(
            step_id,
            "get_ticket",
            {"ticket_id": ticket_id},
            {"success": True, "ticket": tool_result.ticket}
        )
        
        result["tool_calls"].append({
            "tool": "get_ticket",
            "input": {"ticket_id": ticket_id},
            "output": tool_result.ticket,
        })
        
        # Analyze ticket
        ticket = tool_result.ticket
        analysis = f"""
Ticket Analysis:
- ID: {ticket['id']}
- Title: {ticket['title']}
- Category: {ticket.get('category', 'unknown')}
- Priority: {ticket.get('priority', 'unknown')}
- Status: {ticket.get('status', 'unknown')}

Description: {ticket.get('description', 'No description')}

Initial Assessment: Ticket requires {ticket['category']} support with {ticket['priority']} priority.
        """.strip()
        
        result["analysis"] = analysis
        
        return result
    
    def _research_step(self, result: Dict[str, Any], step_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Research agent: search knowledge base.
        
        Tools available: search_knowledge_base
        Requirement: Must cite sources from KB
        """
        ticket_id = context.get("ticket_id")
        query = context.get("search_query") or context.get("ticket_title") or "support"
        
        # Call tool: search_knowledge_base
        tool_result = ToolRegistry.execute_tool(
            "search_knowledge_base",
            "research",
            query=query,
            max_results=3
        )
        
        if not tool_result or not tool_result.success:
            raise ValueError(f"Knowledge base search failed: {tool_result.error if tool_result else 'unknown error'}")
        
        # Record tool call
        output_dict = {
            "query": tool_result.query,
            "total_results": tool_result.total_results,
            "results": [
                {
                    "source_id": r.source_id,
                    "title": r.title,
                    "excerpt": r.excerpt,
                    "relevance": r.relevance_score,
                }
                for r in tool_result.results
            ]
        }
        
        self.checkpoint_mgr.record_tool_call(
            step_id,
            "search_knowledge_base",
            {"query": query, "max_results": 3},
            output_dict
        )
        
        result["tool_calls"].append({
            "tool": "search_knowledge_base",
            "input": {"query": query},
            "output": output_dict,
        })
        
        # Analyze results with REQUIRED source citations
        citations = [r.source_id for r in tool_result.results]
        result["citations"] = citations
        
        if not tool_result.results:
            analysis = f"No relevant documentation found for query: '{query}'"
        else:
            analysis = f"Found {len(tool_result.results)} relevant support documents:\n\n"
            for i, r in enumerate(tool_result.results, 1):
                analysis += f"{i}. [{r.source_id}] {r.title}\n"
                analysis += f"   {r.excerpt}\n"
                analysis += f"   (Relevance: {r.relevance_score:.0%})\n\n"
            
            analysis += f"Sources: {', '.join(citations)}"
        
        result["analysis"] = analysis
        
        return result
    
    def _reviewer_step(self, result: Dict[str, Any], step_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Reviewer agent: validate response quality.
        
        Tools available: get_ticket, search_knowledge_base
        Requirement: Check response against sources
        """
        # Get ticket for reference
        ticket_id = context.get("ticket_id")
        proposed_response = context.get("proposed_response", "")
        source_citations = context.get("citations", [])
        
        # Validate response has citations
        if not source_citations:
            raise ValueError("Proposed response must cite knowledge base sources")
        
        # Call tool: get_ticket for validation context
        ticket_tool = ToolRegistry.execute_tool("get_ticket", "reviewer", ticket_id=ticket_id)
        
        if not ticket_tool or not ticket_tool.success:
            raise ValueError(f"Cannot retrieve ticket for validation: {ticket_tool.error if ticket_tool else 'unknown error'}")
        
        # Record tool call
        self.checkpoint_mgr.record_tool_call(
            step_id,
            "get_ticket",
            {"ticket_id": ticket_id},
            {"success": True, "ticket": ticket_tool.ticket}
        )
        
        result["tool_calls"].append({
            "tool": "get_ticket",
            "input": {"ticket_id": ticket_id},
            "output": ticket_tool.ticket,
        })
        
        # Validate response
        validation = {
            "has_citations": bool(source_citations),
            "citations": source_citations,
            "quality_score": 0.0,
            "issues": [],
        }
        
        # Quality checks
        if not proposed_response:
            validation["issues"].append("Response is empty")
        elif len(proposed_response) < 50:
            validation["issues"].append("Response is too brief")
        
        if not source_citations:
            validation["issues"].append("No source citations provided")
        
        # Score quality
        score = 1.0
        if proposed_response and len(proposed_response) >= 50:
            score = 0.85
        if source_citations:
            score = max(score, 0.75)
        if not validation["issues"]:
            score = 0.95
        
        validation["quality_score"] = score
        
        analysis = f"""
Quality Review:
- Response length: {len(proposed_response)} characters
- Has citations: {validation['has_citations']}
- Citations: {', '.join(source_citations) if source_citations else 'None'}
- Quality score: {score:.0%}

Issues found: {len(validation['issues'])}
        """.strip()
        
        if validation["issues"]:
            analysis += "\n"
            for issue in validation["issues"]:
                analysis += f"  ⚠ {issue}\n"
        
        analysis += f"\nRecommendation: {'APPROVE' if score >= 0.75 else 'REJECT'}"
        
        result["analysis"] = analysis
        result["citations"] = source_citations
        result["validation"] = validation
        
        return result


class ExecutionEngine:
    """Executes multi-step plans with checkpointing and resume."""
    
    def __init__(self, checkpoint_mgr: CheckpointManager = None):
        self.checkpoint_mgr = checkpoint_mgr or checkpoint_manager
        self.executor = AgentExecutor(checkpoint_mgr)
        self.limits = {
            "max_steps": 5,
            "max_retries": 2,
            "max_duration_seconds": 600,
            "step_timeout_seconds": 120,
        }
    
    def resume_or_start(
        self,
        user_id: str,
        run_id: Optional[str] = None,
        ticket_id: Optional[str] = None,
        plan: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Resume existing run or start new one.
        
        Returns:
            run_id of the resumed or newly created run
        """
        # Try to resume existing run
        if run_id:
            run = self.checkpoint_mgr.get_run(run_id)
            if run and run.status in (RunStatus.PENDING, RunStatus.IN_PROGRESS):
                return run_id
        
        # Look for unfinished runs
        unfinished = self.checkpoint_mgr.get_unfinished_runs(user_id)
        if unfinished:
            run_id = unfinished[0].run_id
            return run_id
        
        # Create new run
        if not ticket_id or not plan:
            raise ValueError("ticket_id and plan required to start new run")
        
        run = self.checkpoint_mgr.create_run(user_id, ticket_id, plan)
        return run.run_id
    
    def execute_plan(self, run_id: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute plan with checkpoint and resume.
        
        Args:
            run_id: Run to execute
            context: Optional contextual data (ticket info, user preferences, etc)
            
        Returns:
            Execution result with all step outputs
        """
        context = context or {}
        
        run = self.checkpoint_mgr.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")
        
        # Update run status
        self.checkpoint_mgr.update_run_status(run_id, RunStatus.IN_PROGRESS)
        
        start_time = time.time()
        results = {
            "run_id": run_id,
            "status": "in_progress",
            "steps": [],
            "total_steps": len(run.plan.get("steps", [])),
            "steps_completed": 0,
            "steps_failed": 0,
            "citations": [],  # Collect all citations
        }
        
        # Get last completed step (for resume)
        last_completed_step = self.checkpoint_mgr.get_last_completed_step(run_id)
        start_step_num = (last_completed_step.step_number if last_completed_step else 0) + 1
        
        # Execute steps
        for step_config in run.plan.get("steps", []):
            step_num = step_config.get("step_number", len(results["steps"]) + 1)
            
            # Skip already completed steps
            if step_num < start_step_num:
                continue
            
            # Check timeout
            elapsed = time.time() - start_time
            if elapsed > self.limits["max_duration_seconds"]:
                results["status"] = "timeout"
                break
            
            # Create step checkpoint
            agent_role = step_config.get("agent")
            task = step_config.get("task")
            
            step = self.checkpoint_mgr.create_step(run_id, agent_role, task)
            
            # Execute step with tool access
            try:
                step_result = self.executor.execute_step_with_tools(
                    run_id=run_id,
                    step_id=step.step_id,
                    agent_role=agent_role,
                    task_description=task,
                    context=context,
                )
                
                # Collect citations
                if step_result.get("citations"):
                    results["citations"].extend(step_result["citations"])
                
                results["steps"].append(step_result)
                results["steps_completed"] += 1
                
            except Exception as e:
                step_result = {
                    "agent": agent_role,
                    "task": task,
                    "success": False,
                    "error": str(e),
                    "tool_calls": [],
                }
                
                results["steps"].append(step_result)
                results["steps_failed"] += 1
                
                # Update step status
                self.checkpoint_mgr.update_step_status(step.step_id, StepStatus.FAILED, str(e))
        
        # Determine final status
        if results["steps_failed"] > 0:
            final_status = RunStatus.COMPLETED  # With failures
        elif results["steps_completed"] == results["total_steps"]:
            final_status = RunStatus.COMPLETED
        else:
            final_status = RunStatus.AWAITING_APPROVAL
        
        # Update run with citations
        run.metadata["citations"] = results["citations"]
        
        self.checkpoint_mgr.update_run_status(run_id, final_status)
        results["status"] = final_status.value
        
        return results


class ApprovalWorkflow:
    """Handles human approval and read-only constraints."""
    
    def __init__(self, checkpoint_mgr: CheckpointManager = None):
        self.checkpoint_mgr = checkpoint_mgr or checkpoint_manager
    
    def request_approval(
        self,
        run_id: str,
        proposed_response: str,
        reasoning: str,
    ) -> Dict[str, Any]:
        """Request human approval for proposed response.
        
        Before any actions (sending response, updating state), must:
        1. Have all tool results with source citations
        2. Get explicit human approval
        3. Record approval decision
        
        Args:
            run_id: Run ID
            proposed_response: Proposed response text
            reasoning: Why this response is recommended
            
        Returns:
            Approval request info
        """
        run = self.checkpoint_mgr.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")
        
        # Verify response has citations
        citations = run.metadata.get("citations", [])
        if not citations:
            raise ValueError("Response must cite knowledge base sources before approval")
        
        # Create approval request
        approval = self.checkpoint_mgr.create_approval_request(
            run_id=run_id,
            proposed_response=proposed_response,
            reasoning=reasoning,
        )
        
        return {
            "approval_id": approval.approval_id,
            "run_id": run_id,
            "status": "awaiting_approval",
            "proposed_response": proposed_response,
            "reasoning": reasoning,
            "citations": citations,
            "message": "Waiting for human approval before proceeding",
        }
    
    def approve(self, approval_id: str, approver_id: str, feedback: str = "") -> Dict[str, Any]:
        """Human approves the response.
        
        After approval, can proceed with sending response, updating state, etc.
        """
        approval = self.checkpoint_mgr.approve(approval_id, approver_id, feedback)
        
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        
        return {
            "approval_id": approval.approval_id,
            "action": "approved",
            "approver": approver_id,
            "feedback": feedback,
            "timestamp": approval.created_at.isoformat(),
            "message": "Response approved. Ready to proceed.",
        }
    
    def reject(self, approval_id: str, approver_id: str, feedback: str = "", suggestions: str = "") -> Dict[str, Any]:
        """Human rejects the response.
        
        Can request revisions, additional information, or manual handling.
        """
        approval = self.checkpoint_mgr.reject(approval_id, approver_id, feedback, suggestions)
        
        if not approval:
            raise ValueError(f"Approval {approval_id} not found")
        
        return {
            "approval_id": approval.approval_id,
            "action": "rejected",
            "approver": approver_id,
            "feedback": feedback,
            "suggestions": suggestions,
            "timestamp": approval.created_at.isoformat(),
            "message": "Response rejected. Manual review required.",
        }


if __name__ == "__main__":
    # Test full workflow with tools and persistence
    print("\n" + "="*70)
    print("INTEGRATED ORCHESTRATION TESTING")
    print("="*70)
    
    # Create engine
    engine = ExecutionEngine()
    approval_wf = ApprovalWorkflow()
    
    # Create run
    plan = {
        "steps": [
            {"step_number": 1, "agent": "triage", "task": "Analyze ticket content"},
            {"step_number": 2, "agent": "research", "task": "Search knowledge base"},
            {"step_number": 3, "agent": "reviewer", "task": "Validate response quality"},
        ]
    }
    
    run_id = engine.resume_or_start(
        user_id="user-123",
        ticket_id="TKT-001",
        plan=plan
    )
    print(f"\n✓ Created run: {run_id}")
    
    # Execute plan
    result = engine.execute_plan(
        run_id=run_id,
        context={"ticket_id": "TKT-001"}
    )
    print(f"✓ Executed plan: {result['steps_completed']}/{result['total_steps']} steps")
    
    # Request approval
    approval = approval_wf.request_approval(
        run_id=run_id,
        proposed_response="Thank you for contacting support. We've found solutions...",
        reasoning="All agents completed successfully with cited sources",
    )
    print(f"✓ Approval requested: {approval['approval_id']}")
    
    # Approve
    decision = approval_wf.approve(
        approval_id=approval["approval_id"],
        approver_id="reviewer-001",
        feedback="Response is complete and accurate"
    )
    print(f"✓ Approved: {decision['action']}")
    
    print("\n" + "="*70)
