"""Restrict routed actions to supported approval-gated operation types."""
ALLOWED={"task.create","calendar.create","email.send"}
def route_action(action:dict)->dict:
    kind=action.get("action_type")
    if kind not in ALLOWED:raise ValueError("Unsupported action type")
    return {"action_type":kind,"source":str(action.get("source","manual"))[:200],"proposed":action.get("proposed",{}),"status":"awaiting_approval"}
