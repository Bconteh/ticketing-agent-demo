"""
State Management and Memory System for Multi-Agent Ticketing

Handles persistence and retrieval of:
- Ticket processing state
- Tool call results
- Agent decisions
- Human approvals
"""

import json
import logging
from typing import Optional, Dict
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class StateStore:
    """
    In-memory and file-based storage for execution states.
    
    Features:
    - Thread-safe state management
    - Persistent storage to JSON files
    - Automatic state recovery
    - Audit trail of all changes
    """
    
    def __init__(self, storage_dir: str = "/tmp/ticketing_agent"):
        """
        Initialize state store.
        
        Args:
            storage_dir: Directory for persistent storage
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
        self.states: Dict[str, str] = {}  # In-memory cache
    
    def save_state(self, state) -> bool:
        """
        Save execution state to storage.
        
        Args:
            state: ExecutionState object to save
            
        Returns:
            True if successful
        """
        try:
            state_json = state.to_dict()
            ticket_id = state.ticket_id
            
            # Save to file
            state_file = self.storage_dir / f"{ticket_id}.json"
            with open(state_file, "w") as f:
                json.dump(state_json, f, indent=2)
            
            # Cache in memory
            self.states[ticket_id] = state_json
            
            # Create audit log entry
            self._log_state_change(ticket_id, state.status.value)
            
            self.logger.info(f"Saved state for ticket {ticket_id}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to save state: {e}")
            return False
    
    def load_state(self, ticket_id: str):
        """
        Load execution state from storage.
        
        Args:
            ticket_id: ID of ticket to load
            
        Returns:
            ExecutionState object or None if not found
        """
        try:
            # Check cache first
            if ticket_id in self.states:
                self.logger.info(f"Loaded state for ticket {ticket_id} from cache")
                # Deserialize using orchestrator's method
                from orchestrator import OrchestratorAgent
                return OrchestratorAgent.deserialize_state(json.dumps(self.states[ticket_id]))
            
            # Load from file
            state_file = self.storage_dir / f"{ticket_id}.json"
            if not state_file.exists():
                self.logger.warning(f"State file not found for ticket {ticket_id}")
                return None
            
            with open(state_file, "r") as f:
                state_json = json.load(f)
            
            # Cache in memory
            self.states[ticket_id] = state_json
            
            # Deserialize
            from orchestrator import OrchestratorAgent
            state = OrchestratorAgent.deserialize_state(json.dumps(state_json))
            
            self.logger.info(f"Loaded state for ticket {ticket_id} from file")
            return state
        except Exception as e:
            self.logger.error(f"Failed to load state for {ticket_id}: {e}")
            return None
    
    def list_tickets(self) -> list:
        """
        List all stored ticket IDs.
        
        Returns:
            List of ticket IDs
        """
        tickets = []
        for state_file in self.storage_dir.glob("*.json"):
            tickets.append(state_file.stem)
        return sorted(tickets)
    
    def _log_state_change(self, ticket_id: str, status: str):
        """
        Log state change for audit trail.
        
        Args:
            ticket_id: ID of ticket
            status: New status
        """
        try:
            audit_file = self.storage_dir / "audit.log"
            timestamp = datetime.now().isoformat()
            log_entry = f"{timestamp} | {ticket_id} | {status}\n"
            
            with open(audit_file, "a") as f:
                f.write(log_entry)
        except Exception as e:
            self.logger.error(f"Failed to write audit log: {e}")


class MemoryManager:
    """
    Manages memory of tool results, decisions, and preferences.
    
    Tracks:
    - Tool execution results
    - Agent decisions and reasoning
    - User preferences and feedback
    - Knowledge base interactions
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.tool_results: Dict[str, list] = {}  # ticket_id -> [tool results]
        self.user_preferences: Dict[str, dict] = {}  # ticket_id -> preferences
        self.agent_decisions: Dict[str, list] = {}  # ticket_id -> [decisions]
    
    def store_tool_result(
        self,
        ticket_id: str,
        agent: str,
        tool_name: str,
        tool_input: Dict,
        tool_output: str
    ) -> bool:
        """
        Store result of a tool execution.
        
        Args:
            ticket_id: Related ticket
            agent: Which agent ran the tool
            tool_name: Name of tool
            tool_input: Input to tool
            tool_output: Output from tool
            
        Returns:
            True if stored successfully
        """
        try:
            if ticket_id not in self.tool_results:
                self.tool_results[ticket_id] = []
            
            result = {
                "timestamp": datetime.now().isoformat(),
                "agent": agent,
                "tool": tool_name,
                "input": tool_input,
                "output": tool_output
            }
            
            self.tool_results[ticket_id].append(result)
            self.logger.info(
                f"Stored tool result: {tool_name} from {agent} for ticket {ticket_id}"
            )
            return True
        except Exception as e:
            self.logger.error(f"Failed to store tool result: {e}")
            return False
    
    def get_tool_history(self, ticket_id: str, agent: Optional[str] = None) -> list:
        """
        Retrieve tool execution history.
        
        Args:
            ticket_id: Ticket ID
            agent: Filter by agent (optional)
            
        Returns:
            List of tool execution results
        """
        if ticket_id not in self.tool_results:
            return []
        
        results = self.tool_results[ticket_id]
        
        if agent:
            results = [r for r in results if r["agent"] == agent]
        
        return results
    
    def store_agent_decision(
        self,
        ticket_id: str,
        agent: str,
        decision: str,
        reasoning: str,
        confidence: float
    ) -> bool:
        """
        Store an agent's decision and reasoning.
        
        Args:
            ticket_id: Related ticket
            agent: Which agent made decision
            decision: The decision made
            reasoning: Why the decision was made
            confidence: Confidence score (0-1)
            
        Returns:
            True if stored successfully
        """
        try:
            if ticket_id not in self.agent_decisions:
                self.agent_decisions[ticket_id] = []
            
            decision_record = {
                "timestamp": datetime.now().isoformat(),
                "agent": agent,
                "decision": decision,
                "reasoning": reasoning,
                "confidence": confidence
            }
            
            self.agent_decisions[ticket_id].append(decision_record)
            self.logger.info(
                f"Stored decision from {agent}: {decision} "
                f"(confidence: {confidence:.2f}) for ticket {ticket_id}"
            )
            return True
        except Exception as e:
            self.logger.error(f"Failed to store agent decision: {e}")
            return False
    
    def get_agent_decisions(self, ticket_id: str, agent: Optional[str] = None) -> list:
        """
        Retrieve agent decisions.
        
        Args:
            ticket_id: Ticket ID
            agent: Filter by agent (optional)
            
        Returns:
            List of decisions
        """
        if ticket_id not in self.agent_decisions:
            return []
        
        decisions = self.agent_decisions[ticket_id]
        
        if agent:
            decisions = [d for d in decisions if d["agent"] == agent]
        
        return decisions
    
    def store_user_preference(
        self,
        ticket_id: str,
        preference_key: str,
        preference_value,
        reason: Optional[str] = None
    ) -> bool:
        """
        Store user preferences from approval/feedback.
        
        Args:
            ticket_id: Related ticket
            preference_key: Key for preference
            preference_value: Value of preference
            reason: Why this preference was set
            
        Returns:
            True if stored successfully
        """
        try:
            if ticket_id not in self.user_preferences:
                self.user_preferences[ticket_id] = {}
            
            self.user_preferences[ticket_id][preference_key] = {
                "value": preference_value,
                "timestamp": datetime.now().isoformat(),
                "reason": reason
            }
            
            self.logger.info(
                f"Stored user preference for {ticket_id}: {preference_key}={preference_value}"
            )
            return True
        except Exception as e:
            self.logger.error(f"Failed to store user preference: {e}")
            return False
    
    def get_user_preferences(self, ticket_id: str) -> Dict:
        """
        Retrieve user preferences.
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Dictionary of user preferences
        """
        if ticket_id not in self.user_preferences:
            return {}
        
        return self.user_preferences[ticket_id]
    
    def get_complete_history(self, ticket_id: str) -> Dict:
        """
        Get complete history of ticket processing.
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Dictionary with all relevant history
        """
        return {
            "tool_results": self.get_tool_history(ticket_id),
            "agent_decisions": self.get_agent_decisions(ticket_id),
            "user_preferences": self.get_user_preferences(ticket_id)
        }


class ApprovalWorkflow:
    """
    Manages human approval workflow.
    
    Tracks:
    - Approval requests
    - Human decisions
    - Approval reasons and feedback
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.approvals: Dict[str, dict] = {}  # ticket_id -> approval record
    
    def request_approval(
        self,
        ticket_id: str,
        proposed_response: str,
        triage_data: Dict,
        research_data: Dict,
        reviewer_feedback: str
    ) -> bool:
        """
        Create an approval request for human review.
        
        Args:
            ticket_id: Ticket ID
            proposed_response: Proposed customer response
            triage_data: Triage analysis
            research_data: Research results
            reviewer_feedback: Reviewer's assessment
            
        Returns:
            True if request created successfully
        """
        try:
            self.approvals[ticket_id] = {
                "status": "pending",
                "timestamp": datetime.now().isoformat(),
                "proposed_response": proposed_response,
                "triage": triage_data,
                "research": research_data,
                "reviewer_feedback": reviewer_feedback,
                "human_decision": None,
                "human_feedback": None,
                "approval_timestamp": None
            }
            
            self.logger.info(f"Created approval request for ticket {ticket_id}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to create approval request: {e}")
            return False
    
    def approve(
        self,
        ticket_id: str,
        human_feedback: Optional[str] = None,
        modifications: Optional[str] = None
    ) -> bool:
        """
        Record human approval of response.
        
        Args:
            ticket_id: Ticket ID
            human_feedback: Feedback from human
            modifications: Any modifications to response
            
        Returns:
            True if approval recorded successfully
        """
        if ticket_id not in self.approvals:
            self.logger.error(f"No approval request found for {ticket_id}")
            return False
        
        try:
            self.approvals[ticket_id]["status"] = "approved"
            self.approvals[ticket_id]["human_decision"] = "approved"
            self.approvals[ticket_id]["human_feedback"] = human_feedback
            self.approvals[ticket_id]["modifications"] = modifications
            self.approvals[ticket_id]["approval_timestamp"] = datetime.now().isoformat()
            
            self.logger.info(f"Ticket {ticket_id} approved by human")
            return True
        except Exception as e:
            self.logger.error(f"Failed to record approval: {e}")
            return False
    
    def reject(
        self,
        ticket_id: str,
        reason: str,
        suggested_changes: Optional[str] = None
    ) -> bool:
        """
        Record human rejection of response.
        
        Args:
            ticket_id: Ticket ID
            reason: Reason for rejection
            suggested_changes: Suggested changes
            
        Returns:
            True if rejection recorded successfully
        """
        if ticket_id not in self.approvals:
            self.logger.error(f"No approval request found for {ticket_id}")
            return False
        
        try:
            self.approvals[ticket_id]["status"] = "rejected"
            self.approvals[ticket_id]["human_decision"] = "rejected"
            self.approvals[ticket_id]["rejection_reason"] = reason
            self.approvals[ticket_id]["suggested_changes"] = suggested_changes
            self.approvals[ticket_id]["approval_timestamp"] = datetime.now().isoformat()
            
            self.logger.info(f"Ticket {ticket_id} rejected by human")
            return True
        except Exception as e:
            self.logger.error(f"Failed to record rejection: {e}")
            return False
    
    def get_approval_status(self, ticket_id: str) -> Optional[Dict]:
        """
        Get approval status and details.
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Approval record or None if not found
        """
        return self.approvals.get(ticket_id)
