# EGID0 user interface foundation

Date: 2026-12-07

## Delivered
- Global persistent dark/light theme toggle, defaulting to the operating-system preference on first visit.
- Theme applied at document root and across application surfaces, cards, dialogs, forms, tables, navigation, and footer.
- Arabic/English switch retained and synchronized with RTL/LTR document direction.
- Glossary panel now consumes approved `dictionary_terms` rows already loaded by the application; includes bilingual search and definitions, with a 30-term local starter glossary when the database dictionary is unavailable.
- Official contact panel supports environment-configured business email, WhatsApp, LinkedIn, Facebook, Instagram and YouTube.
- Unconfigured contact channels remain hidden; no fake phone numbers or social URLs are displayed.
- Responsive bottom utility dock with safe-area spacing, keyboard Escape close, visible focus states and reduced-motion support.
- Added UI contract tests and documented public deployment environment variables.

## Public contact configuration
Set only approved, public values in the hosting environment:
`VITE_EGID_CONTACT_EMAIL`, `VITE_EGID_WHATSAPP_URL`, `VITE_EGID_LINKEDIN_URL`, `VITE_EGID_FACEBOOK_URL`, `VITE_EGID_INSTAGRAM_URL`, `VITE_EGID_YOUTUBE_URL`.

Values prefixed with `VITE_` are delivered to every browser visitor. Never place private contact information, API secrets, admin credentials or personal phone numbers here without explicit approval.

## Validation boundaries
- This change does not alter Supabase schema, RLS, authentication or production records.
- Contact links appear only after the public values are supplied in deployment settings.
- CI build and automated test results must pass before merging.
