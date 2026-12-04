"""Flow-first orchestration for EGID0's independent four-model reviews."""
from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, listen, start
from egid_agents.crew import run_four_model_review

MAX_REQUEST_CHARS = 8000
MAX_REPOSITORY_CONTEXT_CHARS = 30000


class EGIDAgentState(BaseModel):
    request: str = ""
    repository_context: str = ""
    status: str = "received"
    result: dict = Field(default_factory=dict)


class EGIDAdvisoryFlow(Flow[EGIDAgentState]):
    @start()
    def validate_request(self) -> str:
        request = self.state.request.strip()
        if not request or len(request) > MAX_REQUEST_CHARS:
            self.state.status = "rejected"
            raise ValueError(f"Request must contain 1-{MAX_REQUEST_CHARS} characters.")
        if len(self.state.repository_context) > MAX_REPOSITORY_CONTEXT_CHARS:
            self.state.status = "rejected"
            raise ValueError(
                f"Repository context exceeds {MAX_REPOSITORY_CONTEXT_CHARS} characters."
            )
        self.state.request = request
        self.state.status = "processing"
        return request

    @listen(validate_request)
    def run_reviews(self, request: str) -> dict:
        self.state.result = run_four_model_review(request, self.state.repository_context)
        self.state.status = self.state.result["status"]
        return self.state.result
