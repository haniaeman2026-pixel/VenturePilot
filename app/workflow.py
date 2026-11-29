from langgraph.graph import StateGraph, END
from app.state import StrategyState
from app.agents import run_agent, AGENTS
from app.database import log_event, save_session
from app.controls import wait_if_paused

ORDER = ["validation", "market_research", "competitor_analysis", "business_model", "financial_plan", "investor_pitch"]

def build_workflow():
    graph = StateGraph(StrategyState)

    def make_node(key):
        def node(state: StrategyState):
            if wait_if_paused(state["session_id"]):
                state["status"] = "cancelled"
                log_event(state["session_id"], AGENTS[key][0], "cancelled", "Workflow stopped by founder.")
                return state
            log_event(state["session_id"], AGENTS[key][0], "running", "Specialist analysis in progress.")
            previous = {k: state.get(k, {}) for k in ORDER if k in state}
            try:
                output, mode = run_agent(key, state["request"], previous, state.get("knowledge_context", ""))
                state[key] = output
                state.setdefault("agent_modes", {})[key] = mode
                state.setdefault("agent_status", {})[key] = "completed" if mode != "fallback" else "completed_with_fallback"
                log_event(state["session_id"], AGENTS[key][0], state["agent_status"][key],
                          f"Analysis generated ({mode} mode)")
            except Exception as exc:
                state.setdefault("errors", []).append(f"{key}: {exc}")
                state[key] = {"error": str(exc), "status": "Agent failed"}
                state.setdefault("agent_status", {})[key] = "failed"
                log_event(state["session_id"], AGENTS[key][0], "failed", str(exc))
            state["status"] = "running"
            save_session(state["session_id"], state["request"]["idea"], "running", state)
            return state
        return node

    for key in ORDER:
        graph.add_node(key, make_node(key))
    graph.set_entry_point(ORDER[0])
    for current, nxt in zip(ORDER, ORDER[1:]):
        graph.add_conditional_edges(current, lambda s, next_node=nxt: END if s.get("status") == "cancelled" else next_node)
    graph.add_edge(ORDER[-1], END)
    return graph.compile()

workflow = build_workflow()
