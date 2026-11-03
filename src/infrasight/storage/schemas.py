from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

NodeKey = Literal["sim-storage-01", "sim-storage-02", "sim-storage-03"]
Failure = Literal["CAPACITY", "NODE_UNREACHABLE", "CREDENTIALS_EXPIRED", "JOB_TIMEOUT", "INTEGRITY"]
Outcome = Literal["SUCCESS", "ACTION_FAILURE", "VERIFICATION_FAILURE"]


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_key: NodeKey = "sim-storage-01"
    failure_category: Failure
    recovery_outcome: Outcome = "SUCCESS"
    idempotency_key: UUID


class RemediationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: UUID
