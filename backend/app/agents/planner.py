"""Build a reviewable, approval-first action plan from a validated draft."""
from app.routes.tasks import TaskIn

def plan(task:dict)->dict:
    validated=TaskIn.model_validate(task)
    return {"steps":[{"kind":"review","status":"required"},{"kind":"task.create","status":"awaiting_user_approval","proposed":validated.model_dump(mode="json")},{"kind":"verify","status":"after_execution"}],"requires_explicit_approval":True}
