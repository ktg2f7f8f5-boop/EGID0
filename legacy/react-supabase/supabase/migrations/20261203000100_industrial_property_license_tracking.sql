-- EGID0: track industrial operating-licence review state and expiry.
ALTER TABLE public.industrial_properties
  ADD COLUMN IF NOT EXISTS license_status text NOT NULL DEFAULT 'under_review'
    CHECK (license_status IN ('valid','renewed','renewal_required','expired','unavailable','under_review')),
  ADD COLUMN IF NOT EXISTS license_expiry_date date;

COMMENT ON COLUMN public.industrial_properties.license_status IS
  'Administrative verification state for the industrial operating licence; not a legal certification.';
COMMENT ON COLUMN public.industrial_properties.license_expiry_date IS
  'Expiry date recorded from reviewed licence evidence; NULL when unknown or not applicable.';
