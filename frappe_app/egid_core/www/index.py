"""Public EGID interface; account data is loaded separately through authorized APIs."""

no_cache = 1


def get_context(context):
    from egid_core import seo
    from egid_core.interface_language import get_interface_language
    from egid_core.api.v1.rc7_content import interface_stages
    from egid_core.site_content import get_payload

    context.interface_language = language = get_interface_language()
    context.seo = seo.homepage(language)
    context.project_stages = interface_stages()
    context.site_content = get_payload()
    context.title = seo.SITE_NAME[language]
    return context
