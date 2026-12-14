from frappe import _


def get_data():
    return [
        {
            "label": _("Project Control"),
            "icon": "octicon octicon-project",
            "items": [
                {
                    "type": "page",
                    "name": "egid-project-control",
                    "label": _("Project Control Dashboard"),
                    "description": _("Role-scoped overview of the EGID project portfolio"),
                    "onboard": 1,
                },
                {
                    "type": "doctype",
                    "name": "EGID Project",
                    "label": _("Projects"),
                    "description": _("Canonical industrial project lifecycle records"),
                    "onboard": 1,
                },
                {
                    "type": "doctype",
                    "name": "EGID Project Milestone",
                    "label": _("Project Milestones"),
                    "description": _("Accountable project milestones and due dates"),
                    "onboard": 1,
                },
                {
                    "type": "doctype",
                    "name": "EGID Project Reference",
                    "label": _("Project References"),
                    "description": _("Typed links to records owned by EGID domain modules"),
                    "onboard": 0,
                },
                {
                    "type": "doctype",
                    "name": "EGID Project Stage Template",
                    "label": _("Project Stage Templates"),
                    "description": _("Governed RC7 stage content mapped to canonical V16 lifecycle stages"),
                    "onboard": 0,
                },
                {
                    "type": "doctype",
                    "name": "EGID Operating Workflow Template",
                    "label": _("Operating Workflow Templates"),
                    "description": _("Governed reference workflows for industrial service delivery"),
                    "onboard": 0,
                },
            ],
        },
        {
            "label": _("Lifecycle Intake and Delivery"),
            "icon": "octicon octicon-workflow",
            "items": [
                {
                    "type": "doctype",
                    "name": "EGID Service Request",
                    "label": _("Service Requests"),
                    "description": _("Review and convert qualified requests into projects"),
                    "onboard": 1,
                },
                {
                    "type": "doctype",
                    "name": "EGID License Compliance Record",
                    "label": _("Licensing and Compliance"),
                    "description": _("Track authority requirements, submissions and decisions"),
                    "onboard": 0,
                },
                {
                    "type": "doctype",
                    "name": "EGID Brokerage Deal",
                    "label": _("Brokerage Deals"),
                    "description": _("Completed industrial deals eligible for project conversion"),
                    "onboard": 0,
                },
                {
                    "type": "page",
                    "name": "egid-asset-review",
                    "label": _("Industrial Asset & CAD Review"),
                    "description": _("Restricted human review queue for industrial assets, CAD calibration and cadastral boundary approval"),
                    "onboard": 0,
                },
            ],
        },
    ]
