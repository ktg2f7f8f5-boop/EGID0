"""Flow-first orchestration for EGID0 advisory requests."""

from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, listen, start

from egid_agents.crew import build_advisory_crew


class EGIDAgentState(BaseModel):
    request: str = ""
    status: str = "received"
    result: str = ""
    errors: list[str] = Field(default_factory=list)


class EGIDAdvisoryFlow(Flow[EGIDAgentState]):
    @start()
    def validate_request(self) -> str:
        cleaned = self.state.request.strip()
        if not cleaned:
            self.state.status = "rejected"
            raise ValueError("Request must not be empty.")
        if len(cleaned) > 8000:
            self.state.status = "rejected"
            raise ValueError("Request exceeds the 8000-character limit.")
        self.state.request = cleaned
        self.state.status = "processing"
        return cleaned

    @listen(validate_request)
    def run_advisory_crew(self, request: str) -> str:
        try:
            output = build_advisory_crew().kickoff(inputs={"request": request})
            self.state.result = getattr(output, "raw", str(output))
            self.state.status = "awaiting_admin_review"
            return self.state.result
        except Exception as exc:
            self.state.status = "failed"
            self.state.errors.append(type(exc).__name__)
            raise
