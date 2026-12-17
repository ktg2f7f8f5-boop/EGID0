-- Optional Google Maps links for EGID project files and industrial property records.
-- This stores a URL only; no embedded map, API key, coordinates, or GIS dependency is introduced.

ALTER TABLE public.industrial_properties
  ADD COLUMN IF NOT EXISTS google_maps_url text;

ALTER TABLE public.projects
  ADD COLUMN IF NOT EXISTS google_maps_url text;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'industrial_properties_google_maps_url_check'
      AND conrelid = 'public.industrial_properties'::regclass
  ) THEN
    ALTER TABLE public.industrial_properties
      ADD CONSTRAINT industrial_properties_google_maps_url_check
      CHECK (
        google_maps_url IS NULL OR (
          char_length(google_maps_url) <= 2048
          AND google_maps_url ~* '^https://(maps\.app\.goo\.gl/|goo\.gl/maps/|maps\.google\.com([/?#]|$)|www\.google\.com/maps([/?#]|$)|google\.com/maps([/?#]|$))'
        )
      ) NOT VALID;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'projects_google_maps_url_check'
      AND conrelid = 'public.projects'::regclass
  ) THEN
    ALTER TABLE public.projects
      ADD CONSTRAINT projects_google_maps_url_check
      CHECK (
        google_maps_url IS NULL OR (
          char_length(google_maps_url) <= 2048
          AND google_maps_url ~* '^https://(maps\.app\.goo\.gl/|goo\.gl/maps/|maps\.google\.com([/?#]|$)|www\.google\.com/maps([/?#]|$)|google\.com/maps([/?#]|$))'
        )
      ) NOT VALID;
  END IF;
END
$$;

ALTER TABLE public.industrial_properties
  VALIDATE CONSTRAINT industrial_properties_google_maps_url_check;

ALTER TABLE public.projects
  VALIDATE CONSTRAINT projects_google_maps_url_check;
