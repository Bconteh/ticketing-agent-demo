# Copyright (c) Microsoft. All rights reserved.

from typing import Dict, List, Optional, Any
from datetime import datetime
from dataclasses import dataclass
import logging
import json

logger = logging.getLogger(__name__)


@dataclass
class AgentRole:
    """Configuration for an agent role."""
    name: str  # 'triage', 'research', 'reviewer'
    instructions: str
    allowed_tools: List[str]
    model: str = "gpt-4"
    max_retries: int = 2
    timeout_seconds: int = 120
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "instructions": self.instructions,
            "allowed_tools": self.allowed_tools,
            "model": self.model,
            "max_retries": self.max_retries,
            "timeout_seconds": self.timeout_seconds,
        }


class AgentRoleRegistry:
    """Registry of configured agent roles."""
    
    TRIAGE_ROLE = AgentRole(
        name="triage",
        instructions="""You are a ticket triage agent. Your responsibilities:
1. Analyze the support ticket for clarity and completeness
2. Identify the core issue
3. Flag any missing information needed for resolution
4. Suggest a preliminary category and priority
5. Provide a brief triage analysis

Format your response as JSON:
{
    "issue_summary": "Brief summary",
    "category": "account|billing|technical|feature_request|other",
    "priority": "low|medium|high|critical",
    "missing_info": ["list of missing details if any"],
    "preliminary_analysis": "Your analysis"
}

If you cannot complete this task, return error field with explanation.""",
        allowed_tools=["analyze_ticket_content", "classify_issue"],
        model="gpt-4",
        max_retries=2,
        timeout_seconds=120,
    )
    
    RESEARCH_ROLE = AgentRole(
        name="research",
        instructions="""You are a knowledge base research agent. Your responsibilities:
1. Search for relevant support documentation
2. Find similar resolved tickets
3. Extract applicable solutions
4. Rate solution applicability (0-1 scale)
5. Identify any warnings or prerequisites

Format your response as JSON:
{
    "search_results": [
        {"title": "...", "relevance": 0.9, "solution": "..."},
        ...
    ],
    "recommended_solutions": ["...", "..."],
    "confidence": 0.8,
    "warnings": ["any warnings if applicable"],
    "source_references": ["doc_id_1", "doc_id_2"]
}

If no relevant documentation found, return error field with explanation.""",
        allowed_tools=["search_knowledge_base", "retrieve_documentation", "find_similar_tickets"],
        model="gpt-4",
        max_retries=2,
        timeout_seconds=120,
    )
    
    REVIEWER_ROLE = AgentRole(
        name="reviewer",
        instructions="""You are a quality reviewer agent. Your responsibilities:
1. Assess the proposed response for completeness
2. Verify accuracy against provided sources
3. Check tone and professionalism
4. Identify any gaps or issues
5. Provide a quality score

Input includes: proposed response, ticket details, research findings, triage analysis

Format your response as JSON:
{
    "is_acceptable": true,
    "quality_score": 0.85,
    "feedback": ["Good response", "Could be clearer"],
    "issues": [],
    "suggested_improvements": ["Add step numbers", "Include timeframe"],
    "verification_status": "verified_against_sources"
}

If response has critical issues, return is_acceptable: false and explain in issues.""",
        allowed_tools=["validate_response", "check_accuracy", "score_quality"],
        model="gpt-4",
        max_retries=2,
        timeout_seconds=120,
    )
    
    @classmethod
    def get_role(cls, role_name: str) -> Optional[AgentRole]:
        """Get a role by name."""
        roles = {
            "triage": cls.TRIAGE_ROLE,
            "research": cls.RESEARCH_ROLE,
            "reviewer": cls.REVIEWER_ROLE,
        }
        return roles.get(role_name)
    
    @classmethod
    def all_roles(cls) -> Dict[str, AgentRole]:
        """Get all configured roles."""
        return {
            "triage": cls.TRIAGE_ROLE,
            "research": cls.RESEARCH_ROLE,
            "reviewer": cls.REVIEWER_ROLE,
        }


class PlanValidator:
    """Validates execution plans."""
    
    MAX_STEPS = 5
    VALID_AGENTS = {"triage", "research", "reviewer"}
    
    @classmethod
    def validate(cls, plan: Dict[str, Any], max_steps: int = MAX_STEPS) -> tuple[bool, List[str]]:
        """
        Validate a plan.
        
        Returns:
            (is_valid, error_messages)
        """
        errors = []
        
        # Check steps exist
        steps = plan.get("steps", [])
        if not steps:
            errors.append("Plan must contain at least one step")
            return False, errors
        
        # Check step count
        if len(steps) > max_steps:
            errors.append(f"Plan cannot exceed {max_steps} steps (got {len(steps)})")
        
        # Validate each step
        for i, step in enumerate(steps):
            step_errors = cls._validate_step(step, i)
            errors.extend(step_errors)
        
        return len(errors) == 0, errors
    
    @classmethod
    def _validate_step(cls, step: Dict[str, Any], index: int) -> List[str]:
        """Validate a single step."""
        errors = []
        
        # Check required fields
        if not step.get("agent"):
            errors.append(f"Step {index}: missing 'agent' field")
        elif step.get("agent") not in cls.VALID_AGENTS:
            errors.append(f"Step {index}: invalid agent '{step.get('agent')}'")
        
        if not step.get("task"):
            errors.append(f"Step {index}: missing 'task' field")
        elif len(step.get("task", "")) < 10:
            errors.append(f"Step {index}: task description too short")
        
        # Validate tools if provided
        tools = step.get("tools", [])
        if tools and not isinstance(tools, list):
            errors.append(f"Step {index}: 'tools' must be a list")
        
        # Check agent role configuration
        role = AgentRoleRegistry.get_role(step.get("agent"))
        if role and tools:
            invalid_tools = [t for t in tools if t not in role.allowed_tools]
            if invalid_tools:
                errors.append(
                    f"Step {index}: agent '{step.get('agent')}' "
                    f"cannot use tools {invalid_tools}"
                )
        
        return errors


class ToolRegistry:
    """Registry of available tools for agents."""
    
    TOOLS = {
        # Triage tools
        "analyze_ticket_content": {
            "description": "Analyze ticket content for issue classification",
            "agent_role": "triage",
            "params": ["ticket_title", "ticket_description"],
        },
        "classify_issue": {
            "description": "Classify issue into category and priority",
            "agent_role": "triage",
            "params": ["issue_description"],
        },
        
        # Research tools
        "search_knowledge_base": {
            "description": "Search knowledge base for relevant articles",
            "agent_role": "research",
            "params": ["query", "limit"],
        },
        "retrieve_documentation": {
            "description": "Retrieve specific documentation by ID",
            "agent_role": "research",
            "params": ["doc_id"],
        },
        "find_similar_tickets": {
            "description": "Find similar resolved tickets",
            "agent_role": "research",
            "params": ["issue_category"],
        },
        
        # Reviewer tools
        "validate_response": {
            "description": "Validate response structure and completeness",
            "agent_role": "reviewer",
            "params": ["response_text"],
        },
        "check_accuracy": {
            "description": "Check response accuracy against sources",
            "agent_role": "reviewer",
            "params": ["response_text", "source_references"],
        },
        "score_quality": {
            "description": "Score response quality",
            "agent_role": "reviewer",
            "params": ["response_text", "quality_criteria"],
        },
    }
    
    @classmethod
    def get_tools_for_role(cls, role_name: str) -> List[str]:
        """Get tools available for a role."""
        role = AgentRoleRegistry.get_role(role_name)
        if not role:
            return []
        return role.allowed_tools
    
    @classmethod
    def validate_tool(cls, tool_name: str, role_name: str) -> bool:
        """Check if a tool is valid for a role."""
        if tool_name not in cls.TOOLS:
            return False
        tool = cls.TOOLS[tool_name]
        return tool.get("agent_role") == role_name
