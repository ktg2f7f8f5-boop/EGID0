# Supabase migrations

The remote EGID0 project already has 12 migrations recorded. Do not create duplicate migrations from the inventory list. Export the authoritative schema using the Supabase CLI after linking the EGID0 project, review it, and commit a clean baseline before adding new migrations.

This folder intentionally contains no speculative SQL migration. Security changes must be reviewed against the live RLS policies and PostGIS dependencies before applying.
