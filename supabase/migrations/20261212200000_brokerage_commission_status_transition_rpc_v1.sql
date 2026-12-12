-- EGID0: server-authoritative commission lifecycle transitions.
-- Only finance and platform administrators may perform approved non-payment
-- transitions. Payment completion remains exclusive to the payment-evidence RPC.

CREATE TABLE IF NOT EXISTS public.brokerage_commission_status_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  commission_id uuid NOT NULL REFERENCES public.brokerage_commissions(id) ON DELETE RESTRICT,
  from_status text NOT NULL,
  to_status text NOT NULL,
  reason text NOT NULL CHECK (length(btrim(reason)) BETWEEN 8 AND 1000),
  recorded_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS brokerage_commission_status_events_history_idx
  ON public.brokerage_commission_status_events (commission_id, created_at DESC, id);

ALTER TABLE public.brokerage_commission_status_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS brokerage_commission_status_events_finance_read
  ON public.brokerage_commission_status_events;
CREATE POLICY brokerage_commission_status_events_finance_read
  ON public.brokerage_commission_status_events
  FOR SELECT TO authenticated
  USING (private.is_platform_admin() OR private.has_current_egid_role('finance'));

REVOKE ALL ON TABLE public.brokerage_commission_status_events FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.brokerage_commission_status_events TO authenticated;

CREATE OR REPLACE FUNCTION private.prevent_commission_status_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp
AS $function$
BEGIN
  RAISE EXCEPTION 'Commission status history is append-only; % is not permitted', TG_OP
    USING ERRCODE = 'insufficient_privilege';
END;
$function$;

REVOKE ALL ON FUNCTION private.prevent_commission_status_event_mutation() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS brokerage_commission_status_events_no_mutation
  ON public.brokerage_commission_status_events;
CREATE TRIGGER brokerage_commission_status_events_no_mutation
  BEFORE UPDATE OR DELETE ON public.brokerage_commission_status_events
  FOR EACH ROW EXECUTE FUNCTION private.prevent_commission_status_event_mutation();

CREATE OR REPLACE FUNCTION public.transition_brokerage_commission_status(
  p_commission_id uuid,
  p_expected_status text,
  p_next_status text,
  p_reason text
)
RETURNS public.brokerage_commission_status_events
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, private, auth, pg_temp
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_commission public.brokerage_commissions%ROWTYPE;
  v_event public.brokerage_commission_status_events%ROWTYPE;
  v_allowed text[] := ARRAY[]::text[];
BEGIN
  IF v_actor IS NULL THEN
    RAISE EXCEPTION 'Authenticated human actor required'
      USING ERRCODE = 'insufficient_privilege';
  END IF;

  IF NOT private.is_platform_admin() AND NOT private.has_current_egid_role('finance') THEN
    RAISE EXCEPTION 'Finance role or platform administrator required'
      USING ERRCODE = 'insufficient_privilege';
  END IF;

  IF p_commission_id IS NULL OR p_expected_status IS NULL OR p_next_status IS NULL
     OR p_reason IS NULL OR length(btrim(p_reason)) NOT BETWEEN 8 AND 1000 THEN
    RAISE EXCEPTION 'Commission, expected status, next status and a reason of 8 to 1000 characters are required'
      USING ERRCODE = 'invalid_parameter_value';
  END IF;

  IF p_next_status = 'paid' THEN
    RAISE EXCEPTION 'Paid status is reserved for record_brokerage_commission_payment'
      USING ERRCODE = 'insufficient_privilege';
  END IF;

  SELECT * INTO v_commission
  FROM public.brokerage_commissions
  WHERE id = p_commission_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Brokerage commission not found'
      USING ERRCODE = 'no_data_found';
  END IF;

  IF v_commission.status IS DISTINCT FROM p_expected_status THEN
    RAISE EXCEPTION 'Commission status changed concurrently; refresh and retry'
      USING ERRCODE = 'serialization_failure';
  END IF;

  CASE v_commission.status
    WHEN 'pending' THEN v_allowed := ARRAY['invoiced', 'waived', 'disputed'];
    WHEN 'invoiced' THEN v_allowed := ARRAY['waived', 'disputed'];
    WHEN 'disputed' THEN v_allowed := ARRAY['waived'];
    ELSE v_allowed := ARRAY[]::text[];
  END CASE;

  IF NOT (p_next_status = ANY(v_allowed)) THEN
    RAISE EXCEPTION 'Invalid commission status transition: % -> %',
      v_commission.status, p_next_status
      USING ERRCODE = 'check_violation';
  END IF;

  UPDATE public.brokerage_commissions
  SET status = p_next_status
  WHERE id = p_commission_id;

  INSERT INTO public.brokerage_commission_status_events (
    commission_id, from_status, to_status, reason, recorded_by
  ) VALUES (
    p_commission_id, v_commission.status, p_next_status, btrim(p_reason), v_actor
  )
  RETURNING * INTO v_event;

  RETURN v_event;
END;
$function$;

REVOKE ALL ON FUNCTION public.transition_brokerage_commission_status(uuid,text,text,text)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.transition_brokerage_commission_status(uuid,text,text,text)
  TO authenticated;

COMMENT ON FUNCTION public.transition_brokerage_commission_status(uuid,text,text,text) IS
  'Finance/admin-only optimistic commission status transition. Paid is exclusively recorded by the payment evidence RPC.';
