from frappe import _


def get_data():
    return [
        {
            "module_name": "EGID Core",
            "type": "module",
            "label": _("EGID Core"),
            "color": "blue",
            "icon": "octicon octicon-briefcase",
            "links": [
                {
                    "label": _("AI Operations"),
                    "type": "page",
                    "name": "egid-ai-operations",
                }
            ],
        }
    ]
