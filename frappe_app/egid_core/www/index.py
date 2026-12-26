"""Public EGID interface; account data is loaded separately through authorized APIs."""

no_cache = 1


def get_context(context):
    context.title = "EGID — بوابة مصر للتنمية الصناعية"
    return context
