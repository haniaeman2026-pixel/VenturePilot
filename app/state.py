from typing import TypedDict, Any

class StrategyState(TypedDict, total=False):
    request: dict
    session_id: str
    validation: dict
    market_research: dict
    competitor_analysis: dict
    business_model: dict
    financial_plan: dict
    investor_pitch: dict
    knowledge_context: str
    errors: list
    status: str
    approval: dict
    final_report: dict
    agent_modes: dict
    agent_status: dict
