# Copyright (c) Microsoft. All rights reserved.

import logging
from typing import Optional, Dict, Any
from datetime import datetime

try:
    from applicationinsights import TelemetryClient
    from applicationinsights.logging import LoggingHandler
    HAS_APP_INSIGHTS = True
except ImportError:
    HAS_APP_INSIGHTS = False


class AppInsightsLogger:
    """Application Insights integration for observability."""
    
    def __init__(self, instrumentation_key: Optional[str] = None):
        """Initialize Application Insights logger."""
        self.instrumentation_key = instrumentation_key
        self.client: Optional[TelemetryClient] = None
        self.logger = logging.getLogger(__name__)
        
        if HAS_APP_INSIGHTS and instrumentation_key:
            try:
                self.client = TelemetryClient(instrumentation_key)
                handler = LoggingHandler(instrumentation_key)
                handler.setLevel(logging.WARNING)
                self.logger.addHandler(handler)
                self.logger.info("Application Insights initialized")
            except Exception as e:
                self.logger.error(f"Failed to initialize Application Insights: {e}")
    
    def log_ticket_started(self, ticket_id: str, title: str):
        """Log ticket processing started."""
        if self.client:
            self.client.track_event(
                "TicketStarted",
                properties={
                    "ticket_id": ticket_id,
                    "title": title,
                    "timestamp": datetime.now().isoformat(),
                }
            )
        self.logger.info(f"Ticket started: {ticket_id}")
    
    def log_step_executed(
        self,
        ticket_id: str,
        step_number: int,
        agent_role: str,
        success: bool,
        duration_ms: int,
        error: Optional[str] = None,
    ):
        """Log step execution."""
        if self.client:
            properties = {
                "ticket_id": ticket_id,
                "step_number": str(step_number),
                "agent_role": agent_role,
                "success": str(success),
                "duration_ms": str(duration_ms),
            }
            if error:
                properties["error"] = error
            
            self.client.track_event("StepExecuted", properties=properties)
            
            # Also track as metric
            self.client.track_metric(
                f"StepDuration_{agent_role}",
                duration_ms,
                properties={"ticket_id": ticket_id}
            )
        
        status = "success" if success else "failed"
        self.logger.info(
            f"Step {step_number} ({agent_role}) {status} in {duration_ms}ms"
        )
    
    def log_approval_decision(
        self,
        ticket_id: str,
        action: str,  # 'approved' or 'rejected'
        reason: Optional[str] = None,
    ):
        """Log approval decision."""
        if self.client:
            properties = {
                "ticket_id": ticket_id,
                "action": action,
            }
            if reason:
                properties["reason"] = reason[:500]  # Limit to 500 chars
            
            self.client.track_event("ApprovalDecision", properties=properties)
        
        self.logger.info(f"Approval decision for {ticket_id}: {action}")
    
    def log_plan_validation(
        self,
        ticket_id: str,
        is_valid: bool,
        errors: list[str],
    ):
        """Log plan validation."""
        if self.client:
            properties = {
                "ticket_id": ticket_id,
                "is_valid": str(is_valid),
                "error_count": str(len(errors)),
            }
            if errors:
                properties["errors"] = "; ".join(errors[:3])  # First 3 errors
            
            self.client.track_event("PlanValidation", properties=properties)
        
        self.logger.info(
            f"Plan validation for {ticket_id}: {'valid' if is_valid else 'invalid'}"
        )
    
    def log_execution_error(
        self,
        ticket_id: str,
        step_number: int,
        agent_role: str,
        error: str,
        retry_count: int,
    ):
        """Log execution error."""
        if self.client:
            self.client.track_exception(
                exc_info=None,
                properties={
                    "ticket_id": ticket_id,
                    "step_number": str(step_number),
                    "agent_role": agent_role,
                    "error": error,
                    "retry_count": str(retry_count),
                },
                measurements={"retry_count": retry_count}
            )
        
        self.logger.error(
            f"Execution error for {ticket_id}, step {step_number}: {error}"
        )
    
    def log_duration_exceeded(self, ticket_id: str, duration_seconds: int, limit_seconds: int):
        """Log when execution exceeds duration limit."""
        if self.client:
            self.client.track_event(
                "DurationExceeded",
                properties={
                    "ticket_id": ticket_id,
                    "duration_seconds": str(duration_seconds),
                    "limit_seconds": str(limit_seconds),
                }
            )
        
        self.logger.error(
            f"Ticket {ticket_id} exceeded duration limit: "
            f"{duration_seconds}s > {limit_seconds}s"
        )
    
    def flush(self):
        """Flush telemetry."""
        if self.client:
            self.client.flush()


class ObservabilityContext:
    """Context manager for observability."""
    
    def __init__(self, logger: AppInsightsLogger, ticket_id: str):
        self.logger = logger
        self.ticket_id = ticket_id
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.logger.logger.error(
                f"Exception in ticket {self.ticket_id}: {exc_val}"
            )
