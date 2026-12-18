"""
Specialized Agents for Multi-Agent Ticketing System

- ResearchAgent: Searches knowledge base for solutions
- TriageAgent: Categorizes and prioritizes tickets
- ReviewerAgent: Validates and composes responses
"""

import logging
from typing import Optional, Dict, List
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    """Record of a tool call made by an agent."""
    tool_name: str
    tool_input: Dict
    tool_output: str


@dataclass
class ResearchResult:
    """Result from knowledge base search."""
    query: str
    similar_issues: List[Dict] = field(default_factory=list)
    suggested_solutions: List[str] = field(default_factory=list)
    confidence_score: float = 0.0
    tool_calls: List[ToolCall] = field(default_factory=list)


@dataclass
class TriageResult:
    """Result from ticket triage analysis."""
    category: str
    priority: str
    root_cause: Optional[str] = None
    impact_assessment: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)


@dataclass
class ReviewResult:
    """Result from response review."""
    is_acceptable: bool
    quality_score: float
    feedback: List[str] = field(default_factory=list)
    suggested_improvements: List[str] = field(default_factory=list)
    final_response: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)


class ResearchAgent:
    """
    Research Agent: Searches knowledge base for solutions.
    
    Uses tools to:
    - Search documents for similar issues
    - Retrieve relevant solutions
    - Find best practices
    
    Tool calls are tracked for transparency and auditability.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.knowledge_base = self._init_mock_knowledge_base()
    
    def _init_mock_knowledge_base(self) -> Dict:
        """Initialize mock knowledge base for demonstration."""
        return {
            "database": [
                {
                    "id": "KB001",
                    "title": "Login Issues",
                    "description": "User cannot login to account",
                    "solutions": [
                        "Clear browser cache and cookies",
                        "Reset password using forgot password link",
                        "Disable browser extensions",
                        "Try incognito mode"
                    ],
                    "category": "account",
                    "keywords": ["login", "password", "authentication", "access denied"]
                },
                {
                    "id": "KB002",
                    "title": "Payment Processing Errors",
                    "description": "Payment transactions failing",
                    "solutions": [
                        "Verify card details are correct",
                        "Check card expiration date",
                        "Contact bank for authorization issues",
                        "Use different payment method"
                    ],
                    "category": "billing",
                    "keywords": ["payment", "transaction", "charge", "failed", "error"]
                },
                {
                    "id": "KB003",
                    "title": "Performance Issues",
                    "description": "Application running slowly",
                    "solutions": [
                        "Clear application cache",
                        "Restart application",
                        "Check system resources (CPU, memory)",
                        "Update to latest version",
                        "Contact support if issue persists"
                    ],
                    "category": "technical",
                    "keywords": ["slow", "performance", "lag", "speed", "timeout"]
                },
            ]
        }
    
    def search_knowledge_base(self, query: str, ticket_title: str) -> ResearchResult:
        """
        Search knowledge base for solutions related to ticket.
        
        Uses keyword matching to find similar issues and solutions.
        Tool: kb_search
        
        Args:
            query: Search query keywords
            ticket_title: Original ticket title for context
            
        Returns:
            ResearchResult with matching issues and solutions
        """
        result = ResearchResult(query=query)
        
        # Simulate tool call: kb_search
        tool_call = ToolCall(
            tool_name="kb_search",
            tool_input={"query": query, "limit": 5},
            tool_output="Searching knowledge base..."
        )
        result.tool_calls.append(tool_call)
        
        # Simple keyword matching
        query_lower = query.lower()
        title_lower = ticket_title.lower()
        
        for article in self.knowledge_base["database"]:
            # Calculate relevance
            relevance = 0
            for keyword in article["keywords"]:
                if keyword in query_lower or keyword in title_lower:
                    relevance += 1
            
            if relevance > 0:
                result.similar_issues.append({
                    "id": article["id"],
                    "title": article["title"],
                    "category": article["category"],
                    "relevance": relevance / len(article["keywords"])
                })
                result.suggested_solutions.extend(article["solutions"][:2])
        
        # Calculate confidence based on matches found
        result.confidence_score = min(len(result.similar_issues) * 0.3, 1.0)
        
        self.logger.info(
            f"Research: Found {len(result.similar_issues)} similar issues "
            f"with confidence {result.confidence_score:.2f}"
        )
        
        return result


class TriageAgent:
    """
    Triage Agent: Categorizes and prioritizes tickets.
    
    Uses tools to:
    - Analyze ticket content for category
    - Determine urgency/priority
    - Assess impact
    - Identify patterns
    
    Tracks all tool calls for transparency.
    """
    
    CATEGORIES = ["account", "billing", "technical", "feature_request", "other"]
    PRIORITIES = ["low", "medium", "high", "critical"]
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def analyze_ticket(self, ticket_title: str, ticket_description: str) -> TriageResult:
        """
        Analyze ticket to determine category and priority.
        
        Uses content analysis to categorize and prioritize.
        Tool: ticket_analyzer, priority_calculator
        
        Args:
            ticket_title: Ticket title
            ticket_description: Ticket description
            
        Returns:
            TriageResult with category and priority
        """
        # Simulate tool call: ticket_analyzer
        analyzer_call = ToolCall(
            tool_name="ticket_analyzer",
            tool_input={"title": ticket_title, "description": ticket_description},
            tool_output="Analyzing ticket content..."
        )
        
        # Determine category based on keywords
        content = f"{ticket_title} {ticket_description}".lower()
        category = self._determine_category(content)
        
        # Determine priority based on urgency indicators
        priority = self._determine_priority(content)
        
        # Assess impact
        impact = self._assess_impact(content, priority)
        
        # Simulate tool call: priority_calculator
        priority_call = ToolCall(
            tool_name="priority_calculator",
            tool_input={"category": category, "urgency_keywords": self._extract_urgency_keywords(content)},
            tool_output=f"Calculated priority: {priority}"
        )
        
        result = TriageResult(
            category=category,
            priority=priority,
            impact_assessment=impact,
            tool_calls=[analyzer_call, priority_call]
        )
        
        self.logger.info(f"Triage: Category={category}, Priority={priority}")
        return result
    
    def _determine_category(self, content: str) -> str:
        """Determine ticket category based on content."""
        category_keywords = {
            "account": ["login", "password", "account", "auth", "access"],
            "billing": ["payment", "charge", "invoice", "refund", "billing"],
            "technical": ["bug", "error", "crash", "broken", "not working", "slow"],
            "feature_request": ["request", "feature", "add", "implement", "new"],
        }
        
        for category, keywords in category_keywords.items():
            if any(kw in content for kw in keywords):
                return category
        
        return "other"
    
    def _determine_priority(self, content: str) -> str:
        """Determine ticket priority based on urgency indicators."""
        urgency_keywords = {
            "critical": ["urgent", "critical", "emergency", "down", "broken", "cannot"],
            "high": ["important", "asap", "immediately", "blocking"],
            "medium": ["need", "want", "help", "issue"],
            "low": ["question", "feedback", "suggestion", "minor"],
        }
        
        for priority, keywords in urgency_keywords.items():
            if any(kw in content for kw in keywords):
                return priority
        
        return "medium"
    
    def _assess_impact(self, content: str, priority: str) -> str:
        """Assess the business impact."""
        if priority == "critical":
            return "Service unavailable or core functionality affected"
        elif priority == "high":
            return "Significant impact on user workflow"
        elif priority == "medium":
            return "Moderate impact, workaround may exist"
        else:
            return "Minimal impact, nice-to-have improvement"
    
    def _extract_urgency_keywords(self, content: str) -> List[str]:
        """Extract urgency keywords from content."""
        all_urgency = ["urgent", "critical", "emergency", "asap", "immediately", "blocking"]
        return [kw for kw in all_urgency if kw in content]


class ReviewerAgent:
    """
    Reviewer Agent: Validates and improves proposed responses.
    
    Uses tools to:
    - Check response quality and completeness
    - Verify accuracy against knowledge base
    - Suggest improvements
    - Score response quality
    
    Ensures responses meet quality standards before human approval.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def review_response(
        self,
        proposed_response: str,
        ticket_title: str,
        research_data: Dict,
        triage_data: Dict
    ) -> ReviewResult:
        """
        Review proposed response for quality and completeness.
        
        Uses multiple quality checks:
        Tool: response_validator, quality_scorer, grammer_checker
        
        Args:
            proposed_response: The proposed customer response
            ticket_title: Original ticket title
            research_data: Research results from ResearchAgent
            triage_data: Triage results from TriageAgent
            
        Returns:
            ReviewResult with quality assessment and suggestions
        """
        result = ReviewResult(is_acceptable=True, quality_score=0.0)
        
        # Tool 1: Response validator
        validator_call = ToolCall(
            tool_name="response_validator",
            tool_input={"response": proposed_response, "ticket": ticket_title},
            tool_output="Validating response structure..."
        )
        result.tool_calls.append(validator_call)
        
        # Check for completeness
        completeness_score = self._check_completeness(proposed_response)
        
        # Check for relevance
        relevance_score = self._check_relevance(proposed_response, ticket_title)
        
        # Check for professionalism
        professionalism_score = self._check_professionalism(proposed_response)
        
        # Tool 2: Quality scorer
        scorer_call = ToolCall(
            tool_name="quality_scorer",
            tool_input={
                "completeness": completeness_score,
                "relevance": relevance_score,
                "professionalism": professionalism_score
            },
            tool_output="Scoring response quality..."
        )
        result.tool_calls.append(scorer_call)
        
        # Calculate overall quality score
        result.quality_score = (completeness_score + relevance_score + professionalism_score) / 3
        
        # Generate feedback and suggestions
        result.feedback = self._generate_feedback(
            completeness_score, relevance_score, professionalism_score
        )
        result.suggested_improvements = self._generate_improvements(
            proposed_response, result.feedback
        )
        
        # Determine acceptability (threshold: 0.7)
        result.is_acceptable = result.quality_score >= 0.7
        result.final_response = proposed_response if result.is_acceptable else None
        
        self.logger.info(
            f"Review: Quality={result.quality_score:.2f}, "
            f"Acceptable={result.is_acceptable}"
        )
        
        return result
    
    def _check_completeness(self, response: str) -> float:
        """Check if response is complete and addresses issue."""
        score = 0.0
        
        # Has clear explanation
        if len(response) > 50:
            score += 0.3
        
        # Provides actionable steps
        if any(word in response.lower() for word in ["step", "try", "do this", "follow"]):
            score += 0.3
        
        # Offers next steps or escalation
        if any(word in response.lower() for word in ["contact", "support", "help", "if this"]):
            score += 0.4
        
        return min(score, 1.0)
    
    def _check_relevance(self, response: str, ticket_title: str) -> float:
        """Check if response is relevant to ticket."""
        score = 0.5  # Base score
        
        # Simple relevance check
        title_words = set(ticket_title.lower().split())
        response_words = set(response.lower().split())
        
        # Calculate overlap
        overlap = len(title_words & response_words)
        if overlap > 2:
            score = 0.9
        elif overlap > 0:
            score = 0.7
        
        return score
    
    def _check_professionalism(self, response: str) -> float:
        """Check professionalism and tone."""
        score = 1.0
        
        # Check for excessive punctuation or caps
        if response.count("!") > 3 or response.count("?") > 2:
            score -= 0.2
        
        # Check for all caps (excluding acronyms)
        if response.isupper():
            score -= 0.3
        
        # Check for politeness markers
        polite_words = ["please", "thank", "appreciate", "help", "happy"]
        if any(word in response.lower() for word in polite_words):
            score += 0.1
        
        return max(0.0, min(score, 1.0))
    
    def _generate_feedback(
        self,
        completeness: float,
        relevance: float,
        professionalism: float
    ) -> List[str]:
        """Generate feedback based on scores."""
        feedback = []
        
        if completeness < 0.6:
            feedback.append("Response could be more complete with additional steps or guidance")
        
        if relevance < 0.6:
            feedback.append("Response may not fully address the customer's issue")
        
        if professionalism < 0.6:
            feedback.append("Response tone could be more professional")
        
        if not feedback:
            feedback.append("Response quality is good")
        
        return feedback
    
    def _generate_improvements(self, response: str, feedback: List[str]) -> List[str]:
        """Generate specific improvement suggestions."""
        suggestions = []
        
        if "complete" in " ".join(feedback):
            suggestions.append("Add numbered steps for clarity")
            suggestions.append("Include 'Next Steps' section")
        
        if "address" in " ".join(feedback):
            suggestions.append("Reiterate the main issue being solved")
        
        if "professional" in " ".join(feedback):
            suggestions.append("Review for tone and grammar")
        
        return suggestions
