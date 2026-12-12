-- EGID0: additive industrial property technical and legal metadata.
-- Nullable by design: unknown evidence remains unknown, never silently treated as compliant.
ALTER TABLE public.industrial_properties
  ADD COLUMN IF NOT EXISTS plot_number text,
  ADD COLUMN IF NOT EXISTS block_number text,
  ADD COLUMN IF NOT EXISTS plot_length_m numeric(12,2),
  ADD COLUMN IF NOT EXISTS plot_width_m numeric(12,2),
  ADD COLUMN IF NOT EXISTS building_height_m numeric(12,2),
  ADD COLUMN IF NOT EXISTS clear_height_m numeric(12,2),
  ADD COLUMN IF NOT EXISTS building_structure_type text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS electrical_capacity_kva numeric(14,2),
  ADD COLUMN IF NOT EXISTS electrical_connection_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS water_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS drainage_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS natural_gas_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS telecom_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS fire_safety_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS fire_safety_notes text,
  ADD COLUMN IF NOT EXISTS ownership_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS ownership_reference text,
  ADD COLUMN IF NOT EXISTS building_permit_status text NOT NULL DEFAULT 'unknown',
  ADD COLUMN IF NOT EXISTS building_permit_reference text;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_plot_dimensions_positive' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_plot_dimensions_positive
      CHECK ((plot_length_m IS NULL OR plot_length_m > 0) AND (plot_width_m IS NULL OR plot_width_m > 0)
        AND (building_height_m IS NULL OR building_height_m > 0) AND (clear_height_m IS NULL OR clear_height_m > 0)
        AND (electrical_capacity_kva IS NULL OR electrical_capacity_kva > 0)) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_structure_type_allowed' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_structure_type_allowed
      CHECK (building_structure_type IN ('unknown','steel','reinforced_concrete','mixed','other')) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_utility_statuses_allowed' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_utility_statuses_allowed
      CHECK (electrical_connection_status IN ('unknown','available','connected','not_available','planned','not_applicable')
        AND water_status IN ('unknown','available','connected','not_available','planned','not_applicable')
        AND drainage_status IN ('unknown','available','connected','not_available','planned','not_applicable')
        AND natural_gas_status IN ('unknown','available','connected','not_available','planned','not_applicable')
        AND telecom_status IN ('unknown','available','connected','not_available','planned','not_applicable')) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_fire_safety_status_allowed' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_fire_safety_status_allowed
      CHECK (fire_safety_status IN ('unknown','compliant','under_review','non_compliant','not_applicable')) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_ownership_status_allowed' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_ownership_status_allowed
      CHECK (ownership_status IN ('unknown','owner_confirmed','documents_received','under_legal_review','verified','disputed')) NOT VALID;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='industrial_properties_building_permit_status_allowed' AND conrelid='public.industrial_properties'::regclass) THEN
    ALTER TABLE public.industrial_properties ADD CONSTRAINT industrial_properties_building_permit_status_allowed
      CHECK (building_permit_status IN ('unknown','not_required','documents_received','under_review','verified','missing')) NOT VALID;
  END IF;
END $$;

ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_plot_dimensions_positive;
ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_structure_type_allowed;
ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_utility_statuses_allowed;
ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_fire_safety_status_allowed;
ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_ownership_status_allowed;
ALTER TABLE public.industrial_properties VALIDATE CONSTRAINT industrial_properties_building_permit_status_allowed;

COMMENT ON COLUMN public.industrial_properties.ownership_status IS
  'Workflow evidence state only; not a legal title certification or substitute for lawyer review.';
COMMENT ON COLUMN public.industrial_properties.fire_safety_status IS
  'Recorded review state; compliant means documented review outcome, not an independent safety certification.';
COMMENT ON COLUMN public.industrial_properties.ownership_reference IS
  'Internal evidence reference only. Never expose raw document URLs in public property projections.';
COMMENT ON COLUMN public.industrial_properties.building_permit_reference IS
  'Internal evidence reference only. Never expose raw document URLs in public property projections.';
