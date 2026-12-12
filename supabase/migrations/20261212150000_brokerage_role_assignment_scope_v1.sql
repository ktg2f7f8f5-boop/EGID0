-- EGID0: least-privilege brokerage assignment and scoped read access.
-- Development-branch artifact only. NOT applied to the live Supabase project.
-- Broker/supervisor access is read-only in this phase; workflow writes remain
-- behind existing platform controls until dedicated server-side actions are added.

ALTER TABLE public.user_roles
  DROP CONSTRAINT IF EXISTS user_roles_role_check;
ALTER TABLE public.user_roles
  ADD CONSTRAINT user_roles_role_check CHECK (
    role = ANY (ARRAY[
      'platform_owner'::text,
      'platform_admin'::text,
      'operations'::text,
      'finance'::text,
      'expert'::text,
      'client'::text,
      'brokerage_supervisor'::text,
      'brokerage_agent'::text,
      'verification_officer'::text,
      'project_manager'::text
    ])
  );

CREATE OR REPLACE FUNCTION private.has_current_egid_role(p_role text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, auth, pg_temp
AS $function$
  SELECT EXISTS (
    SELECT 1
    FROM public.user_roles ur
    WHERE ur.user_id = auth.uid()
      AND ur.role = p_role
  );
$function$;

REVOKE ALL ON FUNCTION private.has_current_egid_role(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.has_current_egid_role(text) TO authenticated;

CREATE TABLE IF NOT EXISTS public.brokerage_case_assignment_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id uuid NOT NULL REFERENCES public.brokerage_cases(id) ON DELETE RESTRICT,
  broker_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  supervisor_user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  assigned_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  assignment_reason text NOT NULL CHECK (length(btrim(assignment_reason)) BETWEEN 8 AND 1000),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (broker_user_id <> supervisor_user_id)
);

CREATE INDEX IF NOT EXISTS brokerage_case_assignment_events_case_history_idx
  ON public.brokerage_case_assignment_events (case_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS brokerage_case_assignment_events_broker_idx
  ON public.brokerage_case_assignment_events (broker_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS brokerage_case_assignment_events_supervisor_idx
  ON public.brokerage_case_assignment_events (supervisor_user_id, created_at DESC);

ALTER TABLE public.brokerage_case_assignment_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS brokerage_assignment_events_scoped_read
  ON public.brokerage_case_assignment_events;
CREATE POLICY brokerage_assignment_events_scoped_read
  ON public.brokerage_case_assignment_events
  FOR SELECT TO authenticated
  USING (
    private.is_platform_admin()
    OR EXISTS (
      SELECT 1
      FROM public.brokerage_cases c
      WHERE c.id = brokerage_case_assignment_events.case_id
        AND c.assigned_to = (SELECT auth.uid())
    )
    OR EXISTS (
      SELECT 1
      FROM public.brokerage_case_assignment_events current_assignment
      WHERE current_assignment.case_id = brokerage_case_assignment_events.case_id
        AND current_assignment.supervisor_user_id = (SELECT auth.uid())
        AND NOT EXISTS (
          SELECT 1
          FROM public.brokerage_case_assignment_events newer
          WHERE newer.case_id = current_assignment.case_id
            AND (newer.created_at, newer.id) > (current_assignment.created_at, current_assignment.id)
        )
    )
  );

REVOKE ALL ON TABLE public.brokerage_case_assignment_events FROM anon, authenticated;
GRANT SELECT ON TABLE public.brokerage_case_assignment_events TO authenticated;

CREATE OR REPLACE FUNCTION private.prevent_brokerage_assignment_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp
AS $function$
BEGIN
  RAISE EXCEPTION 'Brokerage assignment history is append-only; % is not permitted', TG_OP
    USING ERRCODE = 'insufficient_privilege';
END;
$function$;

REVOKE ALL ON FUNCTION private.prevent_brokerage_assignment_event_mutation() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS brokerage_assignment_events_no_mutation
  ON public.brokerage_case_assignment_events;
CREATE TRIGGER brokerage_assignment_events_no_mutation
  BEFORE UPDATE OR DELETE ON public.brokerage_case_assignment_events
  FOR EACH ROW EXECUTE FUNCTION private.prevent_brokerage_assignment_event_mutation();

CREATE OR REPLACE FUNCTION public.assign_brokerage_case(
  p_case_id uuid,
  p_broker_user_id uuid,
  p_supervisor_user_id uuid,
  p_reason text,
  p_expected_broker_user_id uuid DEFAULT NULL
)
RETURNS public.brokerage_case_assignment_events
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, private, auth, pg_temp
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_status text;
  v_current_broker_user_id uuid;
  v_event public.brokerage_case_assignment_events;
BEGIN
  IF v_actor IS NULL THEN
    RAISE EXCEPTION 'Authenticated human actor required'
      USING ERRCODE = 'insufficient_privilege';
  END IF;

  IF p_case_id IS NULL OR p_broker_user_id IS NULL OR p_supervisor_user_id IS NULL
     OR p_reason IS NULL OR length(btrim(p_reason)) < 8 THEN
    RAISE EXCEPTION 'Case, broker, supervisor and a reason of at least 8 characters are required'
      USING ERRCODE = 'invalid_parameter_value';
  END IF;

  IF p_broker_user_id = p_supervisor_user_id THEN
    RAISE EXCEPTION 'Broker and direct supervisor must be different human users'
      USING ERRCODE = 'check_violation';
  END IF;

  IF NOT private.is_platform_admin() THEN
    IF NOT private.has_current_egid_role('brokerage_supervisor')
       OR p_supervisor_user_id <> v_actor THEN
      RAISE EXCEPTION 'Only an assigned brokerage supervisor or platform administrator may assign cases'
        USING ERRCODE = 'insufficient_privilege';
    END IF;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM public.user_roles ur
    JOIN public.profiles pr ON pr.id = ur.user_id
    WHERE ur.user_id = p_broker_user_id
      AND ur.role = 'brokerage_agent'
      AND pr.account_status = 'active'
  ) THEN
    RAISE EXCEPTION 'Target user must have an active profile and approved brokerage_agent role'
      USING ERRCODE = 'check_violation';
  END IF;

  IF NOT EXISTS (
       SELECT 1
       FROM public.profiles pr
       WHERE pr.id = p_supervisor_user_id
         AND pr.account_status = 'active'
     )
     OR (
       NOT EXISTS (
         SELECT 1 FROM public.user_roles ur
         WHERE ur.user_id = p_supervisor_user_id
           AND ur.role IN ('brokerage_supervisor', 'platform_owner', 'platform_admin')
       )
       AND NOT EXISTS (
         SELECT 1 FROM public.platform_ownership po
         WHERE po.user_id = p_supervisor_user_id
       )
     ) THEN
    RAISE EXCEPTION 'Direct supervisor must be an active brokerage supervisor or platform owner/admin'
      USING ERRCODE = 'check_violation';
  END IF;

  SELECT status, assigned_to INTO v_status, v_current_broker_user_id
  FROM public.brokerage_cases
  WHERE id = p_case_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Brokerage case not found'
      USING ERRCODE = 'no_data_found';
  END IF;

  IF v_current_broker_user_id IS DISTINCT FROM p_expected_broker_user_id THEN
    RAISE EXCEPTION 'Brokerage assignment changed concurrently; refresh and retry'
      USING ERRCODE = 'serialization_failure';
  END IF;

  IF NOT private.is_platform_admin()
     AND v_current_broker_user_id IS NOT NULL
     AND NOT EXISTS (
       SELECT 1
       FROM public.brokerage_case_assignment_events current_assignment
       WHERE current_assignment.case_id = p_case_id
         AND current_assignment.supervisor_user_id = v_actor
         AND NOT EXISTS (
           SELECT 1
           FROM public.brokerage_case_assignment_events newer
           WHERE newer.case_id = current_assignment.case_id
             AND (newer.created_at, newer.id) > (current_assignment.created_at, current_assignment.id)
         )
     ) THEN
    RAISE EXCEPTION 'Supervisor may only reassign cases under their current direct supervision'
      USING ERRCODE = 'insufficient_privilege';
  END IF;

  IF v_status IN ('won', 'lost', 'cancelled') THEN
    RAISE EXCEPTION 'Closed brokerage cases cannot be reassigned'
      USING ERRCODE = 'check_violation';
  END IF;

  UPDATE public.brokerage_cases
  SET assigned_to = p_broker_user_id,
      updated_at = now()
  WHERE id = p_case_id;

  INSERT INTO public.brokerage_case_assignment_events (
    case_id, broker_user_id, supervisor_user_id, assigned_by, assignment_reason
  ) VALUES (
    p_case_id, p_broker_user_id, p_supervisor_user_id, v_actor, btrim(p_reason)
  )
  RETURNING * INTO v_event;

  RETURN v_event;
END;
$function$;

REVOKE ALL ON FUNCTION public.assign_brokerage_case(uuid, uuid, uuid, text, uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.assign_brokerage_case(uuid, uuid, uuid, text, uuid) TO authenticated;

-- Current assignment access is intentionally read-only for brokerage staff.
DROP POLICY IF EXISTS brokerage_cases_assigned_staff_read ON public.brokerage_cases;
CREATE POLICY brokerage_cases_assigned_staff_read
  ON public.brokerage_cases
  FOR SELECT TO authenticated
  USING (
    assigned_to = (SELECT auth.uid())
    OR EXISTS (
      SELECT 1
      FROM public.brokerage_case_assignment_events e
      WHERE e.case_id = brokerage_cases.id
        AND e.supervisor_user_id = (SELECT auth.uid())
        AND NOT EXISTS (
          SELECT 1
          FROM public.brokerage_case_assignment_events newer
          WHERE newer.case_id = e.case_id
            AND (newer.created_at, newer.id) > (e.created_at, e.id)
        )
    )
  );

DROP POLICY IF EXISTS brokerage_viewings_assigned_staff_read ON public.brokerage_viewings;
CREATE POLICY brokerage_viewings_assigned_staff_read
  ON public.brokerage_viewings
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.brokerage_cases c
      WHERE c.id = brokerage_viewings.case_id
        AND (
          c.assigned_to = (SELECT auth.uid())
          OR EXISTS (
            SELECT 1
            FROM public.brokerage_case_assignment_events e
            WHERE e.case_id = c.id
              AND e.supervisor_user_id = (SELECT auth.uid())
              AND NOT EXISTS (
                SELECT 1 FROM public.brokerage_case_assignment_events newer
                WHERE newer.case_id = e.case_id
                  AND (newer.created_at, newer.id) > (e.created_at, e.id)
              )
          )
        )
    )
  );

DROP POLICY IF EXISTS brokerage_offers_assigned_staff_read ON public.brokerage_offers;
CREATE POLICY brokerage_offers_assigned_staff_read
  ON public.brokerage_offers
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.brokerage_cases c
      WHERE c.id = brokerage_offers.case_id
        AND (
          c.assigned_to = (SELECT auth.uid())
          OR EXISTS (
            SELECT 1
            FROM public.brokerage_case_assignment_events e
            WHERE e.case_id = c.id
              AND e.supervisor_user_id = (SELECT auth.uid())
              AND NOT EXISTS (
                SELECT 1 FROM public.brokerage_case_assignment_events newer
                WHERE newer.case_id = e.case_id
                  AND (newer.created_at, newer.id) > (e.created_at, e.id)
              )
          )
        )
    )
  );

DROP POLICY IF EXISTS brokerage_deals_assigned_staff_read ON public.brokerage_deals;
CREATE POLICY brokerage_deals_assigned_staff_read
  ON public.brokerage_deals
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.brokerage_cases c
      WHERE c.id = brokerage_deals.case_id
        AND (
          c.assigned_to = (SELECT auth.uid())
          OR EXISTS (
            SELECT 1
            FROM public.brokerage_case_assignment_events e
            WHERE e.case_id = c.id
              AND e.supervisor_user_id = (SELECT auth.uid())
              AND NOT EXISTS (
                SELECT 1 FROM public.brokerage_case_assignment_events newer
                WHERE newer.case_id = e.case_id
                  AND (newer.created_at, newer.id) > (e.created_at, e.id)
              )
          )
        )
    )
  );

-- Finance may inspect commission records, but cannot alter them through this policy.
DROP POLICY IF EXISTS brokerage_commissions_finance_read ON public.brokerage_commissions;
CREATE POLICY brokerage_commissions_finance_read
  ON public.brokerage_commissions
  FOR SELECT TO authenticated
  USING (private.has_current_egid_role('finance'));

COMMENT ON TABLE public.brokerage_case_assignment_events IS
  'Append-only human assignment history. Current broker is brokerage_cases.assigned_to; current direct supervisor is the latest event.';
COMMENT ON FUNCTION public.assign_brokerage_case(uuid, uuid, uuid, text, uuid) IS
  'Human-authorized case assignment. Broker/supervisor access is read-only until dedicated workflow actions are approved.';
