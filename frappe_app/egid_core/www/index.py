"""Public EGID interface; account data is loaded separately through authorized APIs."""

no_cache = 1


def get_context(context):
    from egid_core.api.v1.rc7_content import interface_stages

    context.project_stages = interface_stages()
    context.title = "EGID — بوابة مصر للتنمية الصناعية"
    return context
