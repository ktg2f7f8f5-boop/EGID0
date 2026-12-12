# EGID Core module

Shared Frappe module foundation for platform settings, common contracts, context APIs and cross-module services.

**Status:** active foundation. Keep domain ownership in the designated EGID module; do not duplicate canonical business records. Add DocTypes, controllers, permissions, workflows and tests only when their domain scope and migration gates are approved.

The current 12-DocType foundation is maintained in this module during the initial reconciliation. Domain-specific relocation is a separate migration requiring compatibility tests.
