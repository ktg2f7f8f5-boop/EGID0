"""Flow-first orchestration for EGID0's four-model review process."""
from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, listen, start

from egid_agents.crew import run_four_model_review


class EGIDAgentState(BaseModel):
    request: str = ""
    repository_context: str = ""
    status: str = "received"
    result: dict = Field(default_factory=dict)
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
        if len(self.state.repository_context) > 30000:
            self.state.status = "rejected"
            raise ValueError("Repository context exceeds the 30000-character limit.")
        self.state.request = cleaned
        self.state.status = "processing"
        return cleaned

    @listen(validate_request)
    def run_independent_reviews(self, request: str) -> dict:
        try:
            self.state.result = run_four_model_review(
                request=request,
                repository_context=self.state.repository_context,
            )
            self.state.status = self.state.result["status"]
            return self.state.result
        except Exception as exc:
            self.state.status = "failed"
            self.state.errors.append(type(exc).__name__)
            raise
