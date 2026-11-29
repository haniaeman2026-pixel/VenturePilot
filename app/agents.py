import json, re
from groq import Groq
from app.config import settings

AGENTS = {
 "validation": ("Startup Idea Validation Agent", "Assess the idea, problem clarity, customer, value proposition, feasibility, assumptions and validation experiments."),
 "market_research": ("Market Research Agent", "Analyze market context, trends, customer needs, opportunities, and estimate TAM/SAM/SOM using transparent assumptions. Never invent sourced facts."),
 "competitor_analysis": ("Competitor Analysis Agent", "Identify likely direct and indirect competitor categories, compare alternatives, strengths, weaknesses, and differentiation. Label examples as hypotheses if not verified."),
 "business_model": ("Business Model Agent", "Recommend business model, revenue streams, pricing hypotheses, acquisition channels, retention and key operating metrics."),
 "financial_plan": ("Financial Planning Agent", "Build a transparent illustrative financial model: one-time startup costs, monthly expenses, revenue assumptions, break-even calculation, runway and sensitivities."),
 "investor_pitch": ("Investor Pitch Agent", "Synthesize prior agent findings into investor-ready executive summary, value proposition, strategy, GTM, funding recommendation and 10-slide pitch outline.")
}

def _demo_output(key, request, previous):
    idea = request.get("idea", "")
    currency = request.get("currency", "USD")
    budget = float(request.get("budget", 10000) or 0)
    common = {"basis": "Demo mode — illustrative analysis, not verified market data."}
    if key == "validation":
        return {**common, "problem_statement": f"Potential problem addressed by: {idea[:180]}", "target_audience": request.get("target_market") or "Define a narrow early-adopter segment", "value_proposition": "A focused solution that reduces customer friction, time, or cost.", "feasibility": "Promising but requires customer discovery and a small MVP.", "improvements": ["Narrow the first customer segment", "Define one measurable outcome", "Test willingness to pay before scaling"], "risks": ["Problem urgency may be overstated", "Customer acquisition costs are unknown"], "experiments": ["Interview 15 target customers", "Run a landing-page test", "Pilot with 3–5 design partners"], "validation_score": 62}
    if key == "market_research":
        return {**common, "market_trends": ["Digitization of workflows", "Demand for measurable productivity gains", "Preference for low-friction subscription products"], "customer_needs": ["Reliability", "Transparent pricing", "Fast onboarding"], "tam_sam_som": {"TAM": "Not responsibly quantifiable without geography and industry data", "SAM": "Define using reachable customer segment", "SOM": "Model from realistic first-year sales capacity"}, "opportunities": ["Underserved niche segment", "Partnership-led distribution"], "assumptions": ["All market sizing requires independent source validation."]}
    if key == "competitor_analysis":
        return {**common, "competitor_categories": ["Established full-service providers", "Low-cost specialist tools", "Manual or spreadsheet-based alternatives"], "comparison": [{"category":"Established providers","strengths":"Trust and breadth","weaknesses":"May be costly or complex"},{"category":"Specialist tools","strengths":"Focused experience","weaknesses":"Narrow functionality"},{"category":"Manual alternatives","strengths":"Low initial cost","weaknesses":"Time-consuming and inconsistent"}], "differentiation": ["Win a narrow use case first", "Offer faster onboarding", "Prove ROI with customer outcomes"], "research_actions": ["Build a named competitor list for the target geography", "Compare public pricing and feature pages"]}
    if key == "business_model":
        return {**common, "recommended_model": "Freemium-to-paid subscription or usage-based pilot, depending on customer buying behavior.", "revenue_streams": ["Monthly subscription", "Premium features", "Enterprise or implementation plans"], "pricing_hypothesis": f"Test 3 price points in {currency}; do not treat these as validated prices.", "acquisition_channels": ["Founder-led outreach", "Content and search", "Industry partnerships", "Product-led referrals"], "retention_strategy": ["Onboarding milestones", "Usage insights", "Responsive customer support"], "key_metrics": ["Activation rate", "Trial-to-paid conversion", "Monthly recurring revenue", "Churn", "CAC payback"]}
    if key == "financial_plan":
        monthly = max(500, round(budget * .12, 2))
        return {**common, "currency": currency, "startup_costs": [{"item":"Product development","amount":round(budget*.35,2)},{"item":"Launch and marketing","amount":round(budget*.2,2)},{"item":"Operations and legal","amount":round(budget*.15,2)},{"item":"Contingency","amount":round(budget*.1,2)}], "monthly_expenses": [{"item":"Team and contractors","amount":round(monthly*.55,2)},{"item":"Software and infrastructure","amount":round(monthly*.15,2)},{"item":"Marketing and sales","amount":round(monthly*.3,2)}], "monthly_expense_total": monthly, "revenue_forecast": [{"period":"Month 1–3","revenue":round(monthly*.25,2)},{"period":"Month 4–6","revenue":round(monthly*.7,2)},{"period":"Month 7–12","revenue":round(monthly*1.25,2)}], "break_even": "Break-even = fixed monthly costs ÷ contribution margin ratio. Insert validated price, variable cost and volume assumptions.", "runway_months": round(budget/monthly,1) if monthly else 0, "caveat":"Illustrative planning assumptions only. Replace with supplier quotes, payroll and customer evidence."}
    return {**common, "executive_summary": f"{idea[:300]}. The opportunity should be validated through customer discovery and a focused MVP.", "value_proposition":"Deliver a measurable customer outcome with a focused, easy-to-adopt solution.", "business_strategy":"Start with one segment, validate demand, build a minimum viable product, then scale repeatable acquisition.", "go_to_market":["Customer interviews","Design-partner pilot","Case studies","Repeatable digital acquisition"], "funding_recommendation":"Use a milestone-based budget; consider bootstrapping or a small pre-seed raise only after evidence of demand.", "pitch_deck_outline":["Problem","Solution","Why now","Target market","Product","Business model","Go-to-market","Competition","Financial plan","Team and ask"], "swot_analysis":{"strengths":["Focused customer problem hypothesis","Opportunity to validate a narrow MVP"],"weaknesses":["Early assumptions require customer evidence","Distribution economics are not yet validated"],"opportunities":["Pilot partnerships","Underserved customer segments"],"threats":["Established alternatives","Slow adoption or high acquisition costs"]}, "business_model_canvas":{"customer_segments":request.get("target_market") or "To be validated","value_propositions":"A focused solution to the stated customer problem","channels":["Founder-led outreach","Partnerships","Digital acquisition"],"customer_relationships":["Guided onboarding","Customer success"],"revenue_streams":["Subscription","Usage-based or service fees"],"key_resources":["Product and engineering","Domain expertise","Customer relationships"],"key_activities":["Product development","Customer discovery","Sales and support"],"key_partners":["Pilot customers","Technology providers","Distribution partners"],"cost_structure":["Product development","Operations","Sales and marketing"]}}

def run_agent(key: str, request: dict, previous: dict, knowledge_context: str):
    name, responsibility = AGENTS[key]
    if not settings.groq_api_key:
        return _demo_output(key, request, previous), "demo"
    prompt = f"""You are {name}, a specialist in startup strategy.
Task: {responsibility}
Return ONLY valid JSON object. Be specific, practical and concise. For the investor_pitch agent, include additional structured keys swot_analysis (strengths, weaknesses, opportunities, threats) and business_model_canvas (customer_segments, value_propositions, channels, customer_relationships, revenue_streams, key_resources, key_activities, key_partners, cost_structure). Do not claim live web research or verified statistics. If evidence is missing, state assumptions and validation steps. Use {request.get('currency','USD')} where relevant.
STARTUP INPUT:
{json.dumps(request, ensure_ascii=False)}
PRIOR AGENT FINDINGS:
{json.dumps(previous, ensure_ascii=False)[:12000]}
LOCAL KNOWLEDGE CONTEXT:
{knowledge_context[:5000]}
"""
    try:
        client = Groq(api_key=settings.groq_api_key)
        response = client.chat.completions.create(
            model=settings.groq_model,
            messages=[{"role":"system","content":"You produce evidence-aware business analysis. Output JSON only."},{"role":"user","content":prompt}],
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
            response_format={"type":"json_object"}
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(content), "groq"
    except Exception as exc:
        fallback = _demo_output(key, request, previous)
        fallback["ai_error"] = str(exc)[:300]
        return fallback, "fallback"
