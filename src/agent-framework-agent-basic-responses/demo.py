#!/usr/bin/env python3
"""
Demonstration of the Multi-Agent Ticketing System

This script showcases the complete workflow:
1. Submit a support ticket
2. Orchestrator creates a bounded plan
3. Research agent searches knowledge base
4. Triage agent categorizes and prioritizes
5. Reviewer agent validates response
6. Human approves the response
7. System records the result
"""

import json
import logging
from pathlib import Path

from orchestrator import TicketData
from engine import TicketingSystemEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def print_section(title: str):
    """Print a formatted section header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_state_summary(state) -> None:
    """Print a summary of execution state."""
    print(f"\nTicket ID: {state.ticket_id}")
    print(f"Status: {state.status.value}")
    print(f"Priority: {state.ticket_data.priority.value if state.ticket_data and state.ticket_data.priority else 'N/A'}")
    print(f"Category: {state.ticket_data.category if state.ticket_data else 'N/A'}")
    print(f"\nPlan Progress:")
    for step in state.plan:
        status_symbol = "✓" if step.status == "completed" else "✗" if step.status == "failed" else "○"
        print(f"  {status_symbol} Step {step.step_number}: {step.agent.upper()} - {step.task}")
        if step.result:
            print(f"      Result: {step.result}")


def demo_basic_ticket():
    """Demonstrate basic ticket processing flow."""
    print_section("DEMO 1: Login Issue Ticket")
    
    # Initialize engine
    engine = TicketingSystemEngine()
    
    # Create a sample ticket
    ticket = TicketData(
        id="TKT-001",
        title="Cannot login to account",
        description="I've been trying to log in for the past hour but keep getting 'Access Denied' error. I tried resetting my password but still can't access the account.",
        requester_email="john.doe@example.com"
    )
    
    print(f"\n📝 Submitting ticket: {ticket.id}")
    print(f"   Title: {ticket.title}")
    print(f"   Description: {ticket.description}")
    
    # Process through the multi-agent system
    print("\n🔄 Processing ticket through multi-agent system...")
    state = engine.process_ticket(ticket)
    
    # Display results
    print_state_summary(state)
    
    if state.proposed_response:
        print(f"\n📋 Proposed Response:")
        print("-" * 70)
        print(state.proposed_response)
        print("-" * 70)
    
    if state.review_results:
        print(f"\n✓ Reviewer Assessment:")
        print(f"   Quality Score: {state.review_results.get('quality_score', 0):.2f}/1.0")
        print(f"   Acceptable: {'Yes' if state.review_results.get('is_acceptable') else 'No'}")
        feedback = state.review_results.get('feedback', [])
        if feedback:
            print(f"   Feedback: {'; '.join(feedback)}")
    
    return ticket.id


def demo_billing_issue():
    """Demonstrate processing a billing issue ticket."""
    print_section("DEMO 2: Payment Processing Issue")
    
    engine = TicketingSystemEngine()
    
    ticket = TicketData(
        id="TKT-002",
        title="Payment transaction failed",
        description="Tried to purchase a subscription but payment keeps failing. Error says 'Transaction declined'. I've tried 3 different payment methods.",
        requester_email="jane.smith@example.com"
    )
    
    print(f"\n📝 Submitting ticket: {ticket.id}")
    print(f"   Title: {ticket.title}")
    
    state = engine.process_ticket(ticket)
    print_state_summary(state)
    
    if state.triage_results:
        print(f"\n📊 Triage Analysis:")
        print(f"   Category: {state.triage_results.get('category', 'N/A')}")
        print(f"   Priority: {state.triage_results.get('priority', 'N/A')}")
        print(f"   Impact: {state.triage_results.get('impact_assessment', 'N/A')}")
    
    if state.research_results:
        print(f"\n🔍 Research Results:")
        print(f"   Confidence Score: {state.research_results.get('confidence_score', 0):.2f}")
        similar = state.research_results.get('similar_issues', [])
        if similar:
            print(f"   Similar Issues Found: {len(similar)}")
            for issue in similar[:3]:
                print(f"      - {issue['title']} (relevance: {issue['relevance']:.1%})")
        solutions = state.research_results.get('suggested_solutions', [])
        if solutions:
            print(f"   Suggested Solutions:")
            for i, sol in enumerate(solutions[:3], 1):
                print(f"      {i}. {sol}")
    
    return ticket.id


def demo_approval_workflow(ticket_id: str):
    """Demonstrate human approval workflow."""
    print_section("DEMO 3: Human Approval Workflow")
    
    engine = TicketingSystemEngine()
    
    print(f"\n📋 Retrieved ticket {ticket_id} for approval")
    
    # Get current status
    status = engine.get_ticket_status(ticket_id)
    if status:
        print(f"\nCurrent Status: {status['status']}")
        print(f"Proposed Response Preview: {status['proposed_response'][:200]}..." if status.get('proposed_response') else "No response yet")
        
        # Simulate approval
        print("\n✅ Human reviewer approves the response...")
        success = engine.approve_ticket(
            ticket_id=ticket_id,
            human_feedback="Good response with clear steps. Ready to send to customer.",
            modifications=None
        )
        
        if success:
            print(f"   ✓ Ticket approved and recorded")
        
        # Get final status
        final_status = engine.get_ticket_status(ticket_id)
        if final_status:
            print(f"\nFinal Status: {final_status['status']}")
            if final_status.get('approval_status'):
                print(f"Approved by: Human Reviewer")
                print(f"Feedback: {final_status['approval_status'].get('human_feedback', 'N/A')}")


def demo_rejection_workflow(ticket_id: str):
    """Demonstrate human rejection/request for improvement workflow."""
    print_section("DEMO 4: Rejection and Improvement Workflow")
    
    engine = TicketingSystemEngine()
    
    print(f"\n📋 Retrieved ticket {ticket_id} for review")
    
    # Simulate rejection with suggestions
    print("\n❌ Human reviewer requests improvements...")
    success = engine.reject_ticket(
        ticket_id=ticket_id,
        reason="Response lacks specific step-by-step instructions for the customer.",
        suggested_changes="Please add a numbered list of steps to follow and mention expected timeframe for resolution."
    )
    
    if success:
        print(f"   ✓ Feedback recorded")
        status = engine.get_ticket_status(ticket_id)
        if status and status.get('approval_status'):
            print(f"   Rejection reason: {status['approval_status'].get('rejection_reason', 'N/A')}")
            print(f"   Suggested changes: {status['approval_status'].get('suggested_changes', 'N/A')}")


def demo_ticket_tracking():
    """Demonstrate ticket tracking and history."""
    print_section("DEMO 5: Ticket Tracking and History")
    
    engine = TicketingSystemEngine()
    
    # List all processed tickets
    all_tickets = engine.list_all_tickets()
    print(f"\n📊 Processed Tickets ({len(all_tickets)} total):")
    for ticket_id in all_tickets[:5]:  # Show first 5
        status = engine.get_ticket_status(ticket_id)
        if status:
            print(f"\n  Ticket: {ticket_id}")
            print(f"    Status: {status['status']}")
            print(f"    Priority: {status.get('triage_results', {}).get('priority', 'N/A')}")
            print(f"    Category: {status.get('triage_results', {}).get('category', 'N/A')}")
            
            # Show tool history
            tools_used = status.get('tool_history', [])
            if tools_used:
                print(f"    Tools Used: {len(tools_used)}")
                agents_involved = set(t['agent'] for t in tools_used)
                print(f"    Agents: {', '.join(agents_involved)}")
            
            # Show plan completion
            plan = status.get('plan', [])
            completed = sum(1 for step in plan if step.get('status') == 'completed')
            print(f"    Plan: {completed}/{len(plan)} steps completed")


def demo_agent_memory():
    """Demonstrate agent memory and decision tracking."""
    print_section("DEMO 6: Agent Memory and Decision Tracking")
    
    engine = TicketingSystemEngine()
    ticket_id = "TKT-003"
    
    # Create and process a ticket first
    ticket = TicketData(
        id=ticket_id,
        title="Application running slowly",
        description="The app has been extremely slow since yesterday. Takes 30+ seconds to load a page.",
        requester_email="slow.user@example.com"
    )
    
    print(f"\n📝 Processing ticket for memory demo: {ticket_id}")
    state = engine.process_ticket(ticket)
    
    # Show memory contents
    print(f"\n💾 Memory Contents for {ticket_id}:")
    
    # Tool history
    tool_history = engine.memory.get_tool_history(ticket_id)
    print(f"\n  Tool Calls by Agent:")
    for tool_result in tool_history:
        print(f"    - {tool_result['agent'].upper()}: {tool_result['tool']} called")
        print(f"      Input: {json.dumps(tool_result['input'], indent=16)[:60]}...")
    
    # Agent decisions
    decisions = engine.memory.get_agent_decisions(ticket_id)
    print(f"\n  Agent Decisions:")
    for decision in decisions:
        print(f"    - {decision['agent'].upper()}: {decision['decision']}")
        print(f"      Confidence: {decision['confidence']:.2f}")
        print(f"      Reasoning: {decision['reasoning']}")
    
    # Complete history
    complete_history = engine.memory.get_complete_history(ticket_id)
    print(f"\n  History Summary:")
    print(f"    Tool Results: {len(complete_history['tool_results'])}")
    print(f"    Agent Decisions: {len(complete_history['agent_decisions'])}")
    print(f"    User Preferences: {len(complete_history['user_preferences'])}")


def demo_multi_agent_coordination():
    """Demonstrate multi-agent coordination and information flow."""
    print_section("DEMO 7: Multi-Agent Coordination")
    
    engine = TicketingSystemEngine()
    ticket_id = "TKT-004"
    
    ticket = TicketData(
        id=ticket_id,
        title="Cannot access my account after changing security settings",
        description="I updated my two-factor authentication settings and now I'm locked out. How do I regain access?",
        requester_email="locked.out@example.com"
    )
    
    print(f"\n📝 Processing complex ticket: {ticket_id}")
    print("   This ticket flows through multiple agents in sequence:\n")
    
    state = engine.process_ticket(ticket)
    
    print("\n🔀 Information Flow Across Agents:")
    print("\n  1️⃣  RESEARCH AGENT:")
    print("     → Searches knowledge base for 'account access' + '2FA' + 'locked out'")
    if state.research_results:
        print(f"     → Found {len(state.research_results.get('similar_issues', []))} similar issues")
        print(f"     → Confidence: {state.research_results.get('confidence_score', 0):.1%}")
    
    print("\n  2️⃣  TRIAGE AGENT (uses research results):")
    print("     → Receives research output: similar issues and solutions")
    if state.triage_results:
        print(f"     → Categorizes as: {state.triage_results.get('category', 'unknown')}")
        print(f"     → Sets priority: {state.triage_results.get('priority', 'unknown')}")
        print(f"     → Assessment: {state.triage_results.get('impact_assessment', 'N/A')}")
    
    print("\n  3️⃣  REVIEWER AGENT (uses all previous results):")
    print("     → Receives: research solutions + triage priority + composed response")
    if state.review_results:
        print(f"     → Quality Score: {state.review_results.get('quality_score', 0):.2f}")
        feedback = state.review_results.get('feedback', [])
        if feedback:
            print(f"     → Feedback: {feedback[0]}")
    
    print("\n  4️⃣  HUMAN APPROVAL:")
    print("     → Receives: full context from all agents")
    print("     → Makes final decision: Approve or Request Changes")
    
    print("\n  5️⃣  RECORDING:")
    print(f"     → Status: {state.status.value}")


def run_all_demos():
    """Run all demonstration scenarios."""
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 68 + "║")
    print("║" + "  MULTI-AGENT TICKETING SYSTEM DEMONSTRATION".center(68) + "║")
    print("║" + " " * 68 + "║")
    print("╚" + "=" * 68 + "╝")
    
    # Store ticket IDs for use in later demos
    ticket_ids = []
    
    try:
        # Demo 1: Basic ticket
        ticket_ids.append(demo_basic_ticket())
        input("\nPress Enter to continue to Demo 2...")
        
        # Demo 2: Billing issue
        ticket_ids.append(demo_billing_issue())
        input("\nPress Enter to continue to Demo 3...")
        
        # Demo 3: Approval workflow
        if ticket_ids:
            demo_approval_workflow(ticket_ids[0])
            input("\nPress Enter to continue to Demo 4...")
        
        # Demo 4: Rejection workflow
        if len(ticket_ids) > 1:
            demo_rejection_workflow(ticket_ids[1])
            input("\nPress Enter to continue to Demo 5...")
        
        # Demo 5: Ticket tracking
        demo_ticket_tracking()
        input("\nPress Enter to continue to Demo 6...")
        
        # Demo 6: Agent memory
        demo_agent_memory()
        input("\nPress Enter to continue to Demo 7...")
        
        # Demo 7: Multi-agent coordination
        demo_multi_agent_coordination()
        
        print_section("DEMONSTRATION COMPLETE")
        print("\n✅ All agents coordinated successfully!")
        print("🎯 Key Features Demonstrated:")
        print("   • Multi-step planning with bounded 5-step workflow")
        print("   • Tool use for knowledge base search and analysis")
        print("   • State persistence and memory management")
        print("   • Multi-agent coordination (research → triage → review)")
        print("   • Human approval workflow")
        print("   • Complete audit trail and decision history")
        
    except Exception as e:
        logger.error(f"Demo error: {e}", exc_info=True)
        print(f"\n❌ Error during demo: {e}")


if __name__ == "__main__":
    run_all_demos()
