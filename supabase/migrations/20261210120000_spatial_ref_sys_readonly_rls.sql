-- Keep PostGIS reference data publicly readable but never writable by API roles.
-- The table contains coordinate-system metadata, not application records.
ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES ON TABLE public.spatial_ref_sys FROM anon, authenticated;
GRANT SELECT ON TABLE public.spatial_ref_sys TO anon, authenticated;

DROP POLICY IF EXISTS spatial_ref_sys_public_read ON public.spatial_ref_sys;
CREATE POLICY spatial_ref_sys_public_read
  ON public.spatial_ref_sys
  FOR SELECT
  TO public
  USING (true);
