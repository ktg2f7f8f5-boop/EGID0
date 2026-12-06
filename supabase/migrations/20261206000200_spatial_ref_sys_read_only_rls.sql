-- Restrict spatial reference metadata to read-only access for API client roles.
-- The service role and database owner retain their administrative privileges.
REVOKE ALL ON TABLE public.spatial_ref_sys FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.spatial_ref_sys TO anon, authenticated;

ALTER TABLE public.spatial_ref_sys ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS spatial_ref_sys_read_only ON public.spatial_ref_sys;
CREATE POLICY spatial_ref_sys_read_only
ON public.spatial_ref_sys
FOR SELECT
TO anon, authenticated
USING (true);
