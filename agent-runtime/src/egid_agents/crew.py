"""Read-only advisory crew for EGID0. No tools with write access are registered."""

import os

from crewai import Agent, Crew, Process, Task


def build_advisory_crew() -> Crew:
    model = os.getenv("EGID_AGENT_MODEL", "openai/gpt-4o-mini")

    architect = Agent(
        role="EGID0 Platform Architect",
        goal="Assess platform requests and produce a clear, bounded implementation plan.",
        backstory=(
            "You design secure, modular, bilingual industrial and commercial platforms. "
            "You distinguish verified facts, assumptions, dependencies, and open questions."
        ),
        llm=model,
        allow_delegation=False,
        verbose=False,
    )
    security_reviewer = Agent(
        role="EGID0 Security Reviewer",
        goal="Identify privacy, authorization, data-integrity, and operational risks.",
        backstory=(
            "You apply least privilege, server-side authorization, data minimization, "
            "auditability, and human approval for consequential actions."
        ),
        llm=model,
        allow_delegation=False,
        verbose=False,
    )
    domain_analyst = Agent(
        role="EGID0 Industrial and Commercial Analyst",
        goal="Check whether the proposal fits EGID0's industrial and commercial workflows.",
        backstory=(
            "You understand factories, industrial properties, experts, projects, supply chains, "
            "and business development. You do not invent market facts or legal requirements."
        ),
        llm=model,
        allow_delegation=False,
        verbose=False,
    )

    architecture_task = Task(
        description=(
            "Analyze this EGID0 request: {request}. Produce a concise architecture proposal. "
            "Separate current scope, dependencies, assumptions, and unresolved questions. "
            "Do not propose direct production changes."
        ),
        expected_output="A structured architecture proposal with scope and dependencies.",
        agent=architect,
    )
    security_task = Task(
        description=(
            "Review the architecture proposal for security and privacy risks. "
            "Consider the existing EGID0 rules: RLS is authoritative; browser secrets are "
            "forbidden; general image/video/document uploads are out of scope; voice evidence "
            "is private; admin decisions require authorized human review. Identify test gates."
        ),
        expected_output="A risk review with mitigations and release-blocking tests.",
        agent=security_reviewer,
        context=[architecture_task],
    )
    domain_task = Task(
        description=(
            "Review the architecture and security findings for business-domain fit. "
            "Recommend a phased implementation and identify data that must be verified "
            "rather than guessed. End with an explicit human-approval checklist."
        ),
        expected_output=(
            "A phased, business-aligned recommendation with assumptions and approval gates."
        ),
        agent=domain_analyst,
        context=[architecture_task, security_task],
    )

    return Crew(
        agents=[architect, security_reviewer, domain_analyst],
        tasks=[architecture_task, security_task, domain_task],
        process=Process.sequential,
        verbose=False,
    )
