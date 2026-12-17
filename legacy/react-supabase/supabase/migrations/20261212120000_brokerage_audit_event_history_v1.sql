-- EGID0: structured, append-only brokerage and industrial-property audit history.
-- This migration is committed to the development branch only. It is not applied
-- to the connected Supabase project by this repository change.

CREATE TABLE IF NOT EXISTS public.brokerage_audit_events (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  entity_table text NOT NULL CHECK (entity_table IN (
    'industrial_properties',
    'property_owners',
    'brokerage_cases',
    'brokerage_mandates',
    'brokerage_viewings',
    'brokerage_offers',
    'brokerage_deals',
    'brokerage_commissions'
  )),
  entity_id text NOT NULL,
  action text NOT NULL CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
  actor_user_id uuid, -- snapshot actor identity; no FK so account deletion cannot mutate audit evidence
  occurred_at timestamptz NOT NULL DEFAULT now(),
  request_id text,
  before_data jsonb,
  after_data jsonb
);

CREATE INDEX IF NOT EXISTS brokerage_audit_events_entity_history_idx
  ON public.brokerage_audit_events (entity_table, entity_id, occurred_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS brokerage_audit_events_actor_history_idx
  ON public.brokerage_audit_events (actor_user_id, occurred_at DESC)
  WHERE actor_user_id IS NOT NULL;

ALTER TABLE public.brokerage_audit_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS brokerage_audit_events_admin_read
  ON public.brokerage_audit_events;

CREATE POLICY brokerage_audit_events_admin_read
  ON public.brokerage_audit_events
  FOR SELECT
  TO authenticated
  USING (private.is_platform_admin());

-- Clients and ordinary authenticated users must not write, mutate or delete
-- audit evidence. Trigger inserts execute through the SECURITY DEFINER function.
REVOKE ALL ON TABLE public.brokerage_audit_events FROM anon, authenticated;
GRANT SELECT ON TABLE public.brokerage_audit_events TO authenticated;
REVOKE ALL ON SEQUENCE public.brokerage_audit_events_id_seq FROM anon, authenticated;

CREATE OR REPLACE FUNCTION private.prevent_brokerage_audit_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp
AS $function$
BEGIN
  RAISE EXCEPTION 'Brokerage audit events are append-only; % is not permitted', TG_OP
    USING ERRCODE = 'insufficient_privilege';
END;
$function$;

REVOKE ALL ON FUNCTION private.prevent_brokerage_audit_mutation() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS brokerage_audit_events_no_mutation
  ON public.brokerage_audit_events;
CREATE TRIGGER brokerage_audit_events_no_mutation
  BEFORE UPDATE OR DELETE ON public.brokerage_audit_events
  FOR EACH ROW EXECUTE FUNCTION private.prevent_brokerage_audit_mutation();

CREATE OR REPLACE FUNCTION private.write_brokerage_audit_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth, pg_temp
AS $function$
DECLARE
  v_before jsonb;
  v_after jsonb;
  v_entity_id text;
  v_request_id text;
  v_headers text;
BEGIN
  IF TG_OP = 'DELETE' THEN
    v_before := to_jsonb(OLD);
    v_after := NULL;
    v_entity_id := v_before->>'id';
  ELSIF TG_OP = 'INSERT' THEN
    v_before := NULL;
    v_after := to_jsonb(NEW);
    v_entity_id := v_after->>'id';
  ELSE
    v_before := to_jsonb(OLD);
    v_after := to_jsonb(NEW);
    v_entity_id := v_after->>'id';
  END IF;

  v_headers := current_setting('request.headers', true);
  IF v_headers IS NOT NULL AND v_headers <> '' THEN
    BEGIN
      v_request_id := (v_headers::jsonb)->>'x-request-id';
    EXCEPTION WHEN OTHERS THEN
      v_request_id := NULL;
    END;
  END IF;

  INSERT INTO public.brokerage_audit_events (
    entity_table, entity_id, action, actor_user_id, request_id,
    before_data, after_data
  ) VALUES (
    TG_TABLE_NAME, COALESCE(v_entity_id, 'unknown'), TG_OP, auth.uid(), v_request_id,
    v_before, v_after
  );

  IF TG_OP = 'DELETE' THEN
    RETURN OLD;
  END IF;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.write_brokerage_audit_event() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS industrial_properties_brokerage_audit_event
  ON public.industrial_properties;
CREATE TRIGGER industrial_properties_brokerage_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.industrial_properties
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS property_owners_brokerage_audit_event
  ON public.property_owners;
CREATE TRIGGER property_owners_brokerage_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.property_owners
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_cases_audit_event
  ON public.brokerage_cases;
CREATE TRIGGER brokerage_cases_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_cases
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_mandates_audit_event
  ON public.brokerage_mandates;
CREATE TRIGGER brokerage_mandates_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_mandates
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_viewings_audit_event
  ON public.brokerage_viewings;
CREATE TRIGGER brokerage_viewings_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_viewings
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_offers_audit_event
  ON public.brokerage_offers;
CREATE TRIGGER brokerage_offers_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_offers
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_deals_audit_event
  ON public.brokerage_deals;
CREATE TRIGGER brokerage_deals_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_deals
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

DROP TRIGGER IF EXISTS brokerage_commissions_audit_event
  ON public.brokerage_commissions;
CREATE TRIGGER brokerage_commissions_audit_event
  AFTER INSERT OR UPDATE OR DELETE ON public.brokerage_commissions
  FOR EACH ROW EXECUTE FUNCTION private.write_brokerage_audit_event();

COMMENT ON TABLE public.brokerage_audit_events IS
  'Restricted append-only before/after snapshots for industrial property and brokerage lifecycle changes.';

COMMENT ON COLUMN public.brokerage_audit_events.before_data IS
  'Prior row snapshot for UPDATE/DELETE. Restricted to platform administrators.';

COMMENT ON COLUMN public.brokerage_audit_events.after_data IS
  'New row snapshot for INSERT/UPDATE. Restricted to platform administrators.';
