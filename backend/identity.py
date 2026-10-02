"""Local MVP identity: an opaque browser token, not account authentication."""
from uuid import UUID
from fastapi import Header


def learner_id(x_learner_id: UUID = Header()) -> str:
    return str(x_learner_id)
