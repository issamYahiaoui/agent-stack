"""Boundary schemas for the series contracts."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_stack.domain.trajectory import Step, StopReason, Trajectory, Usage


class StepModel(BaseModel):
    model_config = ConfigDict(extra="allow")

    index: int = Field(ge=0)
    type: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict[str, Any])
    result: Any = None
    error: str | None = None
    duration_ms: int = Field(ge=0)


class UsageModel(BaseModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0)


class TrajectoryModel(BaseModel):
    """Contract C1, schema version 1, owned by agent-trajectory-evals."""

    model_config = ConfigDict(extra="allow")

    schema_version: Literal["1"]
    run_id: str
    task_id: str
    harness: str
    model: str
    steps: list[StepModel]
    final_answer: str
    stop_reason: StopReason
    usage: UsageModel = Field(default_factory=UsageModel)
    duration_ms: int = Field(default=0, ge=0)

    def to_domain(self) -> Trajectory:
        return Trajectory(
            run_id=self.run_id,
            task_id=self.task_id,
            harness=self.harness,
            model=self.model,
            steps=tuple(
                Step(s.index, s.type, s.name, s.arguments, s.result, s.error, s.duration_ms)
                for s in self.steps
            ),
            final_answer=self.final_answer,
            stop_reason=self.stop_reason,
            usage=Usage(**self.usage.model_dump()),
            duration_ms=self.duration_ms,
        )

    @classmethod
    def from_domain(cls, t: Trajectory) -> "TrajectoryModel":
        return cls(
            schema_version="1",
            run_id=t.run_id,
            task_id=t.task_id,
            harness=t.harness,
            model=t.model,
            steps=[
                StepModel(
                    index=s.index,
                    type=s.type,
                    name=s.name,
                    arguments=s.arguments,
                    result=s.result,
                    error=s.error,
                    duration_ms=s.duration_ms,
                )
                for s in t.steps
            ],
            final_answer=t.final_answer,
            stop_reason=t.stop_reason,
            usage=UsageModel(
                input_tokens=t.usage.input_tokens,
                output_tokens=t.usage.output_tokens,
                cached_tokens=t.usage.cached_tokens,
                cost_usd=t.usage.cost_usd,
            ),
            duration_ms=t.duration_ms,
        )


class RunRequest(BaseModel):
    """Body of POST /runs on Shootout. PLACEHOLDER until the sibling publishes its API."""

    task_id: str
    harness: str
    prompt: str
    context_budget: int = Field(gt=0)


class Chunk(BaseModel):
    id: str
    text: str
    source: str
    score: float


class RetrieveRequest(BaseModel):
    """Body of POST /retrieve on Gatekeeper. PLACEHOLDER until the sibling publishes its API."""

    query: str = Field(min_length=1)
    k: int = Field(default=3, gt=0, le=20)


class RetrieveResponse(BaseModel):
    chunks: list[Chunk]


class PendingApprovalModel(BaseModel):
    seq: int = Field(default=0, ge=0)
    token: str = Field(min_length=1)
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict[str, Any])


class ApprovalsResponse(BaseModel):
    """Body of GET /approvals on Shootout. PLACEHOLDER until the sibling publishes its API."""

    approver: str
    pending: list[PendingApprovalModel]


class ApprovalDecision(BaseModel):
    """Body of POST /approvals/{token} on Shootout. PLACEHOLDER, like the endpoint."""

    approve: bool


class ApprovalResult(PendingApprovalModel):
    decision: Literal["approved", "refused"]
