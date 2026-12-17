-- EGID0: link service requests to project delivery and controlled evidence records.
-- Additive branch migration. Apply to Staging only after schema/RLS review.
CREATE OR REPLACE FUNCTION private.is_current_egid_operations()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, auth, pg_temp
AS $function$
  SELECT EXISTS (
    SELECT 1 FROM public.user_roles ur
    WHERE ur.user_id = auth.uid() AND ur.role = 'operations'
  );
$function$;

REVOKE ALL ON FUNCTION private.is_current_egid_operations() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.is_current_egid_operations() TO authenticated;

ALTER TABLE public.service_requests
  ADD COLUMN IF NOT EXISTS project_id uuid REFERENCES public.projects(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS responsibility_owner text NOT NULL DEFAULT 'deferred',
  ADD COLUMN IF NOT EXISTS assigned_user_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS estimated_cost numeric(18,2),
  ADD COLUMN IF NOT EXISTS currency char(3) NOT NULL DEFAULT 'EGP',
  ADD COLUMN IF NOT EXISTS target_date date;

ALTER TABLE public.service_requests
  DROP CONSTRAINT IF EXISTS service_requests_responsibility_owner_check,
  ADD CONSTRAINT service_requests_responsibility_owner_check
    CHECK (responsibility_owner IN ('egid','client','external_provider','not_required','deferred')) NOT VALID,
  DROP CONSTRAINT IF EXISTS service_requests_estimated_cost_check,
  ADD CONSTRAINT service_requests_estimated_cost_check
    CHECK (estimated_cost IS NULL OR estimated_cost >= 0) NOT VALID,
  DROP CONSTRAINT IF EXISTS service_requests_currency_check,
  ADD CONSTRAINT service_requests_currency_check
    CHECK (currency ~ '^[A-Z]{3}$') NOT VALID;

ALTER TABLE public.service_requests
  VALIDATE CONSTRAINT service_requests_responsibility_owner_check,
  VALIDATE CONSTRAINT service_requests_estimated_cost_check,
  VALIDATE CONSTRAINT service_requests_currency_check;

CREATE INDEX IF NOT EXISTS service_requests_project_id_idx
  ON public.service_requests (project_id) WHERE project_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS service_requests_assigned_user_idx
  ON public.service_requests (assigned_user_id, status) WHERE assigned_user_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.service_request_documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  service_request_id uuid NOT NULL REFERENCES public.service_requests(id) ON DELETE CASCADE,
  uploaded_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  document_name text NOT NULL CHECK (length(btrim(document_name)) BETWEEN 1 AND 180),
  storage_path text NOT NULL CHECK (length(btrim(storage_path)) BETWEEN 1 AND 500),
  mime_type text,
  file_size_bytes bigint CHECK (file_size_bytes IS NULL OR file_size_bytes BETWEEN 1 AND 26214400),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (service_request_id, storage_path)
);

CREATE INDEX IF NOT EXISTS service_request_documents_request_created_idx
  ON public.service_request_documents (service_request_id, created_at DESC);

ALTER TABLE public.service_request_documents ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS service_request_documents_scoped_read ON public.service_request_documents;
CREATE POLICY service_request_documents_scoped_read
  ON public.service_request_documents
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.service_requests sr
      WHERE sr.id = service_request_documents.service_request_id
        AND (
          sr.requester_user_id = (SELECT auth.uid())
          OR sr.assigned_user_id = (SELECT auth.uid())
          OR private.is_current_egid_operations()
          OR private.is_platform_admin()
        )
    )
  );

DROP POLICY IF EXISTS service_request_documents_scoped_insert ON public.service_request_documents;
CREATE POLICY service_request_documents_scoped_insert
  ON public.service_request_documents
  FOR INSERT TO authenticated
  WITH CHECK (
    uploaded_by = (SELECT auth.uid())
    AND EXISTS (
      SELECT 1 FROM public.service_requests sr
      WHERE sr.id = service_request_documents.service_request_id
        AND (
          sr.requester_user_id = (SELECT auth.uid())
          OR sr.assigned_user_id = (SELECT auth.uid())
          OR private.is_current_egid_operations()
          OR private.is_platform_admin()
        )
    )
  );

REVOKE ALL ON TABLE public.service_request_documents FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON TABLE public.service_request_documents TO authenticated;

COMMENT ON TABLE public.service_request_documents IS
  'Private document metadata and storage references scoped to the request owner, assigned human, operations, and platform administrators. File bytes remain in a separately protected storage bucket.';
COMMENT ON COLUMN public.service_requests.responsibility_owner IS
  'Execution responsibility: egid, client, external_provider, not_required, or deferred.';
