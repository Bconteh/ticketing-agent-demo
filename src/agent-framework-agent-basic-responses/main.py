# Copyright (c) Microsoft. All rights reserved.

import os
import json
import logging
from typing import Optional

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from agent_framework_foundry_hosting import ResponsesHostServer
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

# Import Azure-integrated components
try:
    from config import AzureConfig
    from orchestration import PlanOrchestrator, ExecutionEngine, ApprovalManager
    from observability import AppInsightsLogger
    from models import TicketData
    logger.info("Successfully imported Azure-integrated components")
except ImportError as e:
    logger.warning(f"Azure components not available: {e}")
    AzureConfig = None


class AzureTicketingAgent:
    """
    Production-grade ticketing agent with Azure integration.
    
    Uses:
    - Microsoft Foundry for model access and agent runtime
    - Azure Database for PostgreSQL for durable state
    - Application Insights for observability
    - Azure Key Vault for secrets
    - Managed Identity for auth
    """
    
    def __init__(self, azure_config: Optional[AzureConfig] = None):
        """Initialize Azure ticketing agent."""
        try:
            self.config = azure_config or AzureConfig.from_environment()
            self.orchestrator = PlanOrchestrator(self.config.get_postgres_url())
            self.engine = ExecutionEngine(self.config.get_postgres_url())
            self.approval_manager = ApprovalManager(self.config.get_postgres_url())
            self.logger_insights = AppInsightsLogger(self.config.instrumentation_key)
            
            logger.info("Azure ticketing agent initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Azure ticketing agent: {e}")
            self.orchestrator = None
            self.engine = None
    
    def handle_request(self, message: str) -> str:
        """
        Process incoming requests through the Azure ticketing system.
        
        Uses structured plan validation and bounded execution.
        """
        if not self.engine or not self.orchestrator:
            return json.dumps({
                "error": "Agent not initialized",
                "message": "Please check system logs"
            })
        
        try:
            data = json.loads(message)
            
            if "ticket_id" in data and "title" in data:
                return self._process_new_ticket(data)
            elif "action" in data:
                return self._handle_action(data)
            
        except json.JSONDecodeError:
            return self._handle_text_query(message)
        except Exception as e:
            logger.error(f"Error processing request: {e}", exc_info=True)
            return json.dumps({"error": str(e)})
    
    def _process_new_ticket(self, data: dict) -> str:
        """Process a new support ticket through the Azure-integrated system."""
        try:
            ticket = TicketData(
                id=data.get("ticket_id", ""),
                title=data.get("title", ""),
                description=data.get("description", ""),
                requester_email=data.get("requester_email", ""),
            )
            
            if not all([ticket.id, ticket.title, ticket.description]):
                return json.dumps({
                    "error": "Missing required fields",
                    "required": ["ticket_id", "title", "description"]
                })
            
            logger.info(f"Processing ticket: {ticket.id} - {ticket.title}")
            self.logger_insights.log_ticket_started(ticket.id, ticket.title)
            
            # Create structured plan
            plan = self.orchestrator.create_plan(ticket)
            self.logger_insights.log_plan_validation(
                ticket.id, plan.is_valid, plan.validation_errors
            )
            
            if not plan.is_valid:
                return json.dumps({
                    "error": "Plan validation failed",
                    "ticket_id": ticket.id,
                    "validation_errors": plan.validation_errors
                })
            
            # Execute plan with limits
            success, proposed_response, agent_responses = self.engine.execute_plan(
                ticket, plan
            )
            
            # Log step executions
            for response in agent_responses:
                self.logger_insights.log_step_executed(
                    ticket.id,
                    response.step_number,
                    response.agent_role,
                    response.success,
                    response.duration_ms,
                    response.error,
                )
            
            # Request human approval
            if success and proposed_response:
                self.approval_manager.request_approval(
                    ticket.id,
                    proposed_response,
                    {"agent_responses": [
                        {
                            "step": r.step_number,
                            "agent": r.agent_role,
                            "success": r.success,
                            "duration_ms": r.duration_ms
                        }
                        for r in agent_responses
                    ]}
                )
            
            response = {
                "ticket_id": ticket.id,
                "status": "pending_approval" if success else "error",
                "plan_steps": len(plan.steps),
                "steps_completed": sum(1 for r in agent_responses if r.success),
                "steps_failed": sum(1 for r in agent_responses if not r.success),
                "proposed_response_preview": (
                    proposed_response[:300] + "..."
                    if proposed_response and len(proposed_response) > 300
                    else proposed_response
                ) if proposed_response else None,
            }
            
            logger.info(f"Ticket {ticket.id} processing complete")
            return json.dumps(response, indent=2)
        
        except Exception as e:
            logger.error(f"Error processing ticket: {e}", exc_info=True)
            return json.dumps({"error": str(e)})
    
    def _handle_action(self, data: dict) -> str:
        """Handle action commands (approve, reject)."""
        action = data.get("action")
        ticket_id = data.get("ticket_id")
        
        if not ticket_id:
            return json.dumps({"error": "ticket_id is required"})
        
        try:
            if action == "approve":
                success = self.approval_manager.approve(
                    ticket_id,
                    feedback=data.get("feedback"),
                )
                self.logger_insights.log_approval_decision(
                    ticket_id, "approved", data.get("feedback")
                )
                logger.info(f"Ticket {ticket_id} approved")
                return json.dumps({"status": "approved" if success else "failed"})
            
            elif action == "reject":
                success = self.approval_manager.reject(
                    ticket_id,
                    reason=data.get("reason", ""),
                    suggestions=data.get("suggested_changes")
                )
                self.logger_insights.log_approval_decision(
                    ticket_id, "rejected", data.get("reason")
                )
                logger.info(f"Ticket {ticket_id} rejected")
                return json.dumps({"status": "rejected" if success else "failed"})
            
            else:
                return json.dumps({"error": f"Unknown action: {action}"})
        
        except Exception as e:
            logger.error(f"Error handling action {action}: {e}", exc_info=True)
            return json.dumps({"error": str(e)})
    
    def _handle_text_query(self, message: str) -> str:
        """Handle plain text queries."""
        return json.dumps({
            "message": "Azure-Integrated Multi-Agent Ticketing System Ready",
            "components": {
                "compute": "Microsoft Foundry hosted agents",
                "state": "Azure Database for PostgreSQL",
                "observability": "Application Insights",
                "secrets": "Azure Key Vault",
                "authentication": "Managed Identity"
            },
            "limits": {
                "max_plan_steps": 5,
                "max_retries_per_step": 2,
                "max_run_duration_seconds": 600,
                "step_timeout_seconds": 120
            }
        })


ticket_agent = None


def main():
    """Main entry point for the Azure-integrated ticketing agent."""
    global ticket_agent
    
    try:
        model_name = os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME") or os.getenv("FOUNDRY_MODEL_NAME")
        if not model_name:
            raise RuntimeError("Model deployment name required")
        
        project_endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT")
        if not project_endpoint:
            raise RuntimeError("FOUNDRY_PROJECT_ENDPOINT required")
        
        logger.info(f"Initializing agent with model: {model_name}")
        
        credential = DefaultAzureCredential()
        
        client = FoundryChatClient(
            project_endpoint=project_endpoint,
            model=model_name,
            credential=credential,
        )
        
        ticket_agent = AzureTicketingAgent()
        
        agent = Agent(
            client=client,
            instructions="""You are an Azure-integrated support ticket orchestrator.

System Components:
- Microsoft Foundry: Model access and agent runtime
- PostgreSQL: Durable application state
- Application Insights: Observability and telemetry
- Key Vault: Secrets management
- Managed Identity: Secure authentication

Your responsibilities:
1. Accept support tickets in JSON format
2. Create validated 5-step execution plans
3. Execute agents (triage, research, reviewer) with limits:
   - Max 5 steps per plan
   - Max 2 retries per step  
   - Max 10 minute execution
   - Each step times out at 2 minutes
4. Record failures (never invent answers)
5. Request human approval for responses
6. Maintain complete audit trail

Supported Commands:
- Process: {"ticket_id": "...", "title": "...", "description": "..."}
- Approve: {"action": "approve", "ticket_id": "...", "feedback": "..."}
- Reject: {"action": "reject", "ticket_id": "...", "reason": "..."}

Always respond with structured JSON.""",
            default_options={"store": False},
        )
        
        logger.info("Azure-integrated ticketing system initialized")
        
        server = ResponsesHostServer(agent)
        logger.info("Starting server on http://localhost:8088")
        server.run()
    
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
