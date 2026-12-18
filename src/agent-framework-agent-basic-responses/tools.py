"""
Real tools for the ticketing system.

Implements read-only tools:
1. get_ticket(ticket_id) - retrieves ticket from sample database
2. search_knowledge_base(query) - searches synthetic support documents

Each tool defines inputs/outputs, validates arguments, and returns
source IDs with excerpts. Tools are untrusted data sources.
"""

import json
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from enum import Enum


class ToolValidationError(Exception):
    """Raised when tool input validation fails."""
    pass


@dataclass
class ToolInput:
    """Base class for tool inputs."""
    pass


@dataclass
class ToolOutput:
    """Base class for tool outputs."""
    success: bool
    error: Optional[str] = None


# ============================================================================
# SAMPLE DATA
# ============================================================================

SAMPLE_TICKETS = {
    "TKT-001": {
        "id": "TKT-001",
        "title": "Cannot login to account",
        "description": "User reports inability to log in. Last successful login was 3 days ago. No error message shown.",
        "category": "Account",
        "priority": "high",
        "created_at": "2024-12-17T10:00:00Z",
        "status": "open",
    },
    "TKT-002": {
        "id": "TKT-002",
        "title": "Billing discrepancy",
        "description": "User charged twice for subscription. Last charge was yesterday. Amount: $29.99",
        "category": "Billing",
        "priority": "high",
        "created_at": "2024-12-17T09:30:00Z",
        "status": "open",
    },
    "TKT-003": {
        "id": "TKT-003",
        "title": "Feature request: dark mode",
        "description": "User requests dark mode for UI. Would improve usability in low-light environments.",
        "category": "Feature",
        "priority": "low",
        "created_at": "2024-12-17T08:00:00Z",
        "status": "open",
    },
}

# Knowledge base: synthetic support documents
# Format: {source_id: {title, content}}
KNOWLEDGE_BASE = {
    "KB-LOGIN-001": {
        "title": "Password Reset Procedures",
        "content": "If you cannot log in, follow these steps: 1. Click 'Forgot Password' on login page. 2. Enter your email address. 3. Check email for reset link (may take 5 min). 4. Click link and create new password. 5. Log in with new password. If you still cannot receive email, contact support.",
        "category": "Account",
        "tags": ["login", "password", "reset"],
    },
    "KB-LOGIN-002": {
        "title": "Account Lockout After Failed Attempts",
        "content": "Your account is temporarily locked after 5 failed login attempts for security. The lockout lasts 30 minutes. During lockout, you will see message 'Account temporarily locked'. After 30 minutes, attempt login again. To avoid lockout, ensure caps lock is off and check password spelling carefully.",
        "category": "Account",
        "tags": ["login", "lockout", "security"],
    },
    "KB-BILLING-001": {
        "title": "Double Charge Resolution",
        "content": "If you were charged twice for subscription: 1. Check billing history in account settings. 2. If duplicate charge confirmed, contact billing support immediately. 3. Provide screenshots of charges. 4. Billing team will investigate within 24 hours. 5. Refund issued within 3-5 business days if approved. Duplicate charges typically result from browser refresh or connection timeout during payment processing.",
        "category": "Billing",
        "tags": ["billing", "charge", "refund", "duplicate"],
    },
    "KB-BILLING-002": {
        "title": "Subscription Billing Cycles",
        "content": "Subscriptions renew on the anniversary of your subscription date. For example, if you subscribed on Dec 1, your next charge will be Jan 1. You will receive email reminder 7 days before renewal. You can manage subscription in Account > Billing > Subscriptions. Cancel anytime before renewal to avoid next charge.",
        "category": "Billing",
        "tags": ["subscription", "billing", "renewal", "cycle"],
    },
    "KB-FEATURES-001": {
        "title": "Current UI Themes and Customization",
        "content": "Currently available themes: Light (default), High Contrast. Dark mode is on our roadmap for Q2 2025. You can customize colors in Settings > Appearance. We are currently accepting feature requests at feedback.example.com. Vote on features you want to see prioritized. Dark mode has received 500+ upvotes and is planned for release in April 2025.",
        "category": "Features",
        "tags": ["theme", "appearance", "dark-mode", "ui"],
    },
}


# ============================================================================
# TOOL INPUT/OUTPUT DEFINITIONS
# ============================================================================

@dataclass
class GetTicketInput(ToolInput):
    """Input for get_ticket tool."""
    ticket_id: str
    
    def validate(self):
        """Validate input arguments."""
        ticket_id = self.ticket_id
        if not ticket_id:
            raise ToolValidationError("ticket_id is required")
        if not isinstance(ticket_id, str):
            raise ToolValidationError(f"ticket_id must be string, got {type(ticket_id)}")
        if not ticket_id.startswith("TKT-"):
            raise ToolValidationError(f"ticket_id must start with 'TKT-', got {ticket_id}")


@dataclass
class GetTicketOutput(ToolOutput):
    """Output for get_ticket tool."""
    ticket: Optional[Dict[str, Any]] = None
    
    def to_json(self) -> str:
        """Serialize to JSON."""
        return json.dumps(asdict(self), indent=2)


@dataclass
class SearchKnowledgeBaseInput(ToolInput):
    """Input for search_knowledge_base tool."""
    query: str
    max_results: int = 3
    
    def validate(self):
        """Validate input arguments."""
        query = self.query
        if not query:
            raise ToolValidationError("query is required")
        if not isinstance(query, str):
            raise ToolValidationError(f"query must be string, got {type(query)}")
        if len(query) < 2:
            raise ToolValidationError("query must be at least 2 characters")
        if len(query) > 200:
            raise ToolValidationError("query must be at most 200 characters")
        if not (0 < self.max_results <= 10):
            raise ToolValidationError("max_results must be between 1 and 10")


@dataclass
class SearchResult:
    """Single search result."""
    source_id: str
    title: str
    excerpt: str
    relevance_score: float


@dataclass
class SearchKnowledgeBaseOutput(ToolOutput):
    """Output for search_knowledge_base tool."""
    results: List[SearchResult] = None
    query: str = ""
    total_results: int = 0
    
    def __post_init__(self):
        if self.results is None:
            self.results = []
    
    def to_json(self) -> str:
        """Serialize to JSON."""
        return json.dumps({
            "success": self.success,
            "error": self.error,
            "query": self.query,
            "total_results": self.total_results,
            "results": [
                {
                    "source_id": r.source_id,
                    "title": r.title,
                    "excerpt": r.excerpt,
                    "relevance_score": r.relevance_score,
                }
                for r in self.results
            ]
        }, indent=2)


# ============================================================================
# TOOL IMPLEMENTATIONS
# ============================================================================

class TicketTool:
    """Tool: get_ticket(ticket_id)"""
    
    name = "get_ticket"
    description = "Retrieve a ticket from the database by ticket ID"
    input_schema = {
        "type": "object",
        "properties": {
            "ticket_id": {
                "type": "string",
                "description": "Ticket ID (format: TKT-XXX)",
            }
        },
        "required": ["ticket_id"],
    }
    allowed_agents = ["triage", "reviewer"]  # Only triage and reviewer can get tickets
    
    @staticmethod
    def execute(ticket_id: str) -> GetTicketOutput:
        """Execute get_ticket tool.
        
        Args:
            ticket_id: Ticket ID to retrieve
            
        Returns:
            GetTicketOutput with ticket data or error
        """
        try:
            # Validate input
            input_obj = GetTicketInput(ticket_id=ticket_id)
            input_obj.validate()
            
            # Look up ticket in sample database
            if ticket_id not in SAMPLE_TICKETS:
                return GetTicketOutput(
                    success=False,
                    error=f"Ticket {ticket_id} not found",
                )
            
            ticket = SAMPLE_TICKETS[ticket_id].copy()
            return GetTicketOutput(success=True, ticket=ticket)
            
        except ToolValidationError as e:
            return GetTicketOutput(success=False, error=str(e))
        except Exception as e:
            return GetTicketOutput(success=False, error=f"Internal error: {str(e)}")


class KnowledgeBaseTool:
    """Tool: search_knowledge_base(query)"""
    
    name = "search_knowledge_base"
    description = "Search the knowledge base for support documents related to query"
    input_schema = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query (2-200 characters)",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum results to return (1-10, default 3)",
                "default": 3,
            }
        },
        "required": ["query"],
    }
    allowed_agents = ["research", "reviewer"]  # Only research and reviewer can search KB
    
    @staticmethod
    def execute(query: str, max_results: int = 3) -> SearchKnowledgeBaseOutput:
        """Execute search_knowledge_base tool.
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            SearchKnowledgeBaseOutput with matching documents
        """
        try:
            # Validate input
            input_obj = SearchKnowledgeBaseInput(query=query, max_results=max_results)
            input_obj.validate()
            
            # Simple keyword matching (untrusted data)
            query_lower = query.lower()
            matches = []
            
            for source_id, doc in KNOWLEDGE_BASE.items():
                # Score by keyword matches
                title_match = query_lower in doc["title"].lower()
                content_match = query_lower in doc["content"].lower()
                tags_match = any(query_lower in tag for tag in doc.get("tags", []))
                
                relevance = 0.0
                if tags_match:
                    relevance = 1.0  # Exact tag match
                elif title_match:
                    relevance = 0.8  # Title match
                elif content_match:
                    relevance = 0.5  # Content match
                else:
                    continue  # Skip non-matching
                
                # Extract excerpt (first 150 chars)
                excerpt = doc["content"][:150] + "..." if len(doc["content"]) > 150 else doc["content"]
                
                matches.append(SearchResult(
                    source_id=source_id,
                    title=doc["title"],
                    excerpt=excerpt,
                    relevance_score=relevance,
                ))
            
            # Sort by relevance and limit results
            matches.sort(key=lambda x: x.relevance_score, reverse=True)
            matches = matches[:max_results]
            
            return SearchKnowledgeBaseOutput(
                success=True,
                results=matches,
                query=query,
                total_results=len(matches),
            )
            
        except ToolValidationError as e:
            return SearchKnowledgeBaseOutput(success=False, error=str(e), query=query)
        except Exception as e:
            return SearchKnowledgeBaseOutput(success=False, error=f"Internal error: {str(e)}", query=query)


# ============================================================================
# TOOL REGISTRY
# ============================================================================

class ToolRegistry:
    """Registry of available tools with role-based access control."""
    
    TOOLS = {
        "get_ticket": TicketTool,
        "search_knowledge_base": KnowledgeBaseTool,
    }
    
    @classmethod
    def get_tool(cls, tool_name: str):
        """Get tool by name."""
        return cls.TOOLS.get(tool_name)
    
    @classmethod
    def tool_allowed_for_agent(cls, tool_name: str, agent_role: str) -> bool:
        """Check if agent role is allowed to use tool."""
        tool = cls.get_tool(tool_name)
        if not tool:
            return False
        return agent_role in tool.allowed_agents
    
    @classmethod
    def get_allowed_tools_for_agent(cls, agent_role: str) -> List[str]:
        """Get list of tools allowed for agent role."""
        allowed = []
        for tool_name, tool_class in cls.TOOLS.items():
            if agent_role in tool_class.allowed_agents:
                allowed.append(tool_name)
        return allowed
    
    @classmethod
    def execute_tool(cls, tool_name: str, agent_role: str, **kwargs) -> Optional[ToolOutput]:
        """Execute a tool with role checking.
        
        Args:
            tool_name: Name of tool to execute
            agent_role: Agent role attempting to use tool
            **kwargs: Tool arguments
            
        Returns:
            Tool output or None if tool/agent combo not allowed
        """
        # Check tool exists
        tool = cls.get_tool(tool_name)
        if not tool:
            return None  # Tool not found
        
        # Check agent permission
        if not cls.tool_allowed_for_agent(tool_name, agent_role):
            return None  # Agent not allowed
        
        # Execute tool
        return tool.execute(**kwargs)


# ============================================================================
# TEST HELPER
# ============================================================================

def test_tools():
    """Quick test of tools."""
    print("\n" + "="*70)
    print("TOOL TESTING")
    print("="*70)
    
    # Test 1: get_ticket
    print("\n1. get_ticket('TKT-001'):")
    result = TicketTool.execute("TKT-001")
    print(f"   Success: {result.success}")
    if result.success:
        print(f"   Ticket: {result.ticket['title']}")
    
    # Test 2: search_knowledge_base
    print("\n2. search_knowledge_base('password reset'):")
    result = KnowledgeBaseTool.execute("password reset", max_results=2)
    print(f"   Success: {result.success}")
    print(f"   Found: {result.total_results} results")
    for r in result.results:
        print(f"     • {r.source_id}: {r.title} ({r.relevance_score:.1%})")
    
    # Test 3: Role-based access
    print("\n3. Role-based access control:")
    
    test_cases = [
        ("triage", "get_ticket", True),
        ("triage", "search_knowledge_base", False),
        ("research", "get_ticket", False),
        ("research", "search_knowledge_base", True),
        ("reviewer", "get_ticket", True),
        ("reviewer", "search_knowledge_base", True),
    ]
    
    for agent, tool, should_allow in test_cases:
        allowed = ToolRegistry.tool_allowed_for_agent(tool, agent)
        status = "✓" if allowed == should_allow else "✗"
        expected = "allow" if should_allow else "deny"
        actual = "allow" if allowed else "deny"
        print(f"   {status} {agent} → {tool}: {actual} (expected {expected})")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    test_tools()
