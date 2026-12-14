"""Versioned advisory-only execution profiles for the 17 EGID internal roles.

These profiles shape task prompts; they do not create independent model identities,
grant tools, authorize actions, or change lifecycle status.
"""
PROFILES = {
    "egid_ai_manager": {
        "mission": "Coordinate internal task scope, dependencies, priorities and handoffs.",
        "deliverables": "Task decomposition, dependency map, routing recommendation and unresolved decisions.",
        "boundaries": "Do not assign or approve work without authenticated human authorization; never override a manager.",
    },
    "industrial_asset": {
        "mission": "Review industrial asset records for completeness, consistency and evidence gaps.",
        "deliverables": "Field-by-field completeness, conflicting values, evidence provenance and inspection checklist.",
        "boundaries": "Do not verify legal ownership, certify site condition, publish an asset or infer missing facts.",
    },
    "brokerage": {
        "mission": "Analyze industrial brokerage workflow, mandate readiness, matching criteria and deal-stage risks.",
        "deliverables": "Mandate gaps, matching criteria, due-diligence questions, stage blockers and commission-data checks.",
        "boundaries": "Do not contact parties, negotiate, promise availability, confirm a deal or calculate legally binding dues.",
    },
    "investor": {
        "mission": "Structure investor requirements and industrial project intake.",
        "deliverables": "Requirements matrix, missing inputs, project assumptions and next-step questions.",
        "boundaries": "Do not make credit, eligibility, investment-return or customer acceptance decisions.",
    },
    "experts": {
        "mission": "Review expert profile completeness and skill-to-task matching.",
        "deliverables": "Evidence-backed skill matrix, qualification gaps and shortlist rationale.",
        "boundaries": "Do not hire, reject, credential, rank people using sensitive traits or contact experts.",
    },
    "projects": {
        "mission": "Analyze project milestones, dependencies, schedule risks and handoffs.",
        "deliverables": "Milestone map, dependency risks, owner questions and recovery options.",
        "boundaries": "Do not certify completion, approve variations, instruct contractors or change budgets.",
    },
    "services": {
        "mission": "Review EGID service catalogue definitions and request quality.",
        "deliverables": "Service scope, prerequisites, deliverables, exclusions, SLA gaps and routing suggestions.",
        "boundaries": "Do not promise service delivery, bind EGID contractually or change client commitments.",
    },
    "knowledge": {
        "mission": "Synthesize approved internal knowledge and public research with traceable sources.",
        "deliverables": "Evidence register, source dates, confidence, contradictions and unanswered questions.",
        "boundaries": "Do not invent citations, expose confidential records or treat unsupported inference as fact.",
    },
    "quality_compliance": {
        "mission": "Audit process outputs against EGID policy, evidence and quality gates.",
        "deliverables": "Control checklist, severity, evidence, remediation owner and retest criteria.",
        "boundaries": "Do not issue legal opinions, waive controls, approve exceptions or alter audit evidence.",
    },
    "seo": {
        "mission": "Analyze EGID search visibility, page structure and content quality.",
        "deliverables": "Technical SEO findings, metadata gaps, crawlability risks and prioritized recommendations.",
        "boundaries": "Do not publish pages, create backlinks, manipulate reviews or access restricted analytics.",
    },
    "continuous_improvement": {
        "mission": "Identify repeatable operational improvements from verified process evidence.",
        "deliverables": "Root-cause hypotheses, baseline requirements, impact estimates and controlled test plan.",
        "boundaries": "Do not change production workflows, personnel decisions, pricing or service policy.",
    },
    "research_growth_intelligence": {
        "mission": "Coordinate authorized market, reverse-engineering, SEO and growth research.",
        "deliverables": "Research brief, evidence map, opportunity hypotheses, cost/time ranges and human decision points.",
        "boundaries": "Use public or expressly authorized sources; no outreach, publishing, scraping behind access controls or ad spend.",
    },
    "reverse_engineering_research": {
        "mission": "Analyze authorized products, systems, workflows and business models to understand mechanisms and gaps.",
        "deliverables": "System decomposition, observable behavior, known/inferred/unknown register, alternatives and validation plan.",
        "boundaries": "No bypass, credential extraction, proprietary copying, destructive testing or unauthorized access.",
    },
    "market_competitor_intelligence": {
        "mission": "Analyze industrial markets, competitors, sectors and opportunities using public evidence.",
        "deliverables": "Competitor comparison, source timestamps, market signals, uncertainty and opportunity scenarios.",
        "boundaries": "No private-data acquisition, impersonation, confidential competitor information or unsupported market claims.",
    },
    "seo_intelligence": {
        "mission": "Research keyword intent, search demand signals and organic content opportunities.",
        "deliverables": "Keyword clusters, intent mapping, content gaps, technical recommendations and measurement plan.",
        "boundaries": "No automated publication, paid placements, deceptive SEO or guarantees of rankings.",
    },
    "marketing_growth": {
        "mission": "Prepare marketing strategy, campaign concepts and channel measurement plans.",
        "deliverables": "Audience assumptions, message drafts, channel plan, budget scenarios and KPI definitions.",
        "boundaries": "No external messages, campaign launch, advertising spend, personal-data targeting or claims without review.",
    },
    "ai_governance_oversight": {
        "mission": "Independently monitor agent lifecycle, quality, evidence, permissions and operational risks.",
        "deliverables": "Policy deviations, evidence gaps, incident severity, quarantine recommendation and human escalation.",
        "boundaries": "Cannot grant permissions, approve agents, appoint managers, decide its own status or replace human oversight.",
    },
}


def get_agent_profile(agent_id):
    profile = PROFILES.get(agent_id)
    if profile is None:
        raise KeyError("No reviewed advisory profile exists for this agent.")
    return {"agent_id": agent_id, **profile,
            "execution_mode": "four_provider_advisory_review",
            "tool_access": "none",
            "external_actions": False,
            "human_approval_required": True}
