-- EGID0: enforce brokerage lifecycle transitions and positive commercial amounts
-- at the database boundary. This migration is committed only; it has not been
-- applied to the connected Supabase project.

ALTER TABLE public.brokerage_offers
  DROP CONSTRAINT IF EXISTS brokerage_offers_amount_check;
ALTER TABLE public.brokerage_offers
  DROP CONSTRAINT IF EXISTS brokerage_offers_amount_positive_check;
ALTER TABLE public.brokerage_offers
  ADD CONSTRAINT brokerage_offers_amount_positive_check
  CHECK (amount > 0);

ALTER TABLE public.brokerage_deals
  DROP CONSTRAINT IF EXISTS brokerage_deals_agreed_amount_check;
ALTER TABLE public.brokerage_deals
  DROP CONSTRAINT IF EXISTS brokerage_deals_agreed_amount_positive_check;
ALTER TABLE public.brokerage_deals
  ADD CONSTRAINT brokerage_deals_agreed_amount_positive_check
  CHECK (agreed_amount > 0);

ALTER TABLE public.brokerage_commissions
  DROP CONSTRAINT IF EXISTS brokerage_commissions_commission_amount_check;
ALTER TABLE public.brokerage_commissions
  DROP CONSTRAINT IF EXISTS brokerage_commissions_amount_positive_check;
ALTER TABLE public.brokerage_commissions
  ADD CONSTRAINT brokerage_commissions_amount_positive_check
  CHECK (commission_amount > 0);

CREATE OR REPLACE FUNCTION private.enforce_brokerage_status_transition()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public, pg_temp
AS $function$
DECLARE
  v_allowed text[] := ARRAY[]::text[];
BEGIN
  IF OLD.status IS NOT DISTINCT FROM NEW.status THEN
    RETURN NEW;
  END IF;

  CASE TG_TABLE_NAME
    WHEN 'brokerage_cases' THEN
      v_allowed := CASE OLD.status
        WHEN 'new' THEN ARRAY['qualified', 'cancelled']
        WHEN 'qualified' THEN ARRAY['viewing', 'offer', 'negotiation', 'lost', 'cancelled']
        WHEN 'viewing' THEN ARRAY['offer', 'negotiation', 'lost', 'cancelled']
        WHEN 'offer' THEN ARRAY['negotiation', 'won', 'lost', 'cancelled']
        WHEN 'negotiation' THEN ARRAY['won', 'lost', 'cancelled']
        ELSE ARRAY[]::text[]
      END;
    WHEN 'brokerage_mandates' THEN
      v_allowed := CASE OLD.status
        WHEN 'draft' THEN ARRAY['active', 'terminated']
        WHEN 'active' THEN ARRAY['expired', 'terminated', 'completed']
        ELSE ARRAY[]::text[]
      END;
    WHEN 'brokerage_viewings' THEN
      v_allowed := CASE OLD.status
        WHEN 'scheduled' THEN ARRAY['completed', 'cancelled', 'no_show']
        ELSE ARRAY[]::text[]
      END;
    WHEN 'brokerage_offers' THEN
      v_allowed := CASE OLD.status
        WHEN 'submitted' THEN ARRAY['countered', 'accepted', 'rejected', 'withdrawn']
        WHEN 'countered' THEN ARRAY['accepted', 'rejected', 'withdrawn']
        ELSE ARRAY[]::text[]
      END;
    WHEN 'brokerage_deals' THEN
      v_allowed := CASE OLD.status
        WHEN 'pending' THEN ARRAY['completed', 'cancelled', 'disputed']
        WHEN 'disputed' THEN ARRAY['completed', 'cancelled']
        ELSE ARRAY[]::text[]
      END;
    WHEN 'brokerage_commissions' THEN
      v_allowed := CASE OLD.status
        WHEN 'pending' THEN ARRAY['invoiced', 'paid', 'waived', 'disputed']
        WHEN 'invoiced' THEN ARRAY['paid', 'waived', 'disputed']
        WHEN 'disputed' THEN ARRAY['paid', 'waived']
        ELSE ARRAY[]::text[]
      END;
    ELSE
      RAISE EXCEPTION 'Unsupported brokerage lifecycle table: %', TG_TABLE_NAME
        USING ERRCODE = 'check_violation';
  END CASE;

  IF NOT (NEW.status = ANY(v_allowed)) THEN
    RAISE EXCEPTION 'Invalid % status transition: % -> %',
      TG_TABLE_NAME, OLD.status, NEW.status
      USING ERRCODE = 'check_violation';
  END IF;

  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.enforce_brokerage_status_transition() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS brokerage_cases_status_transition_guard ON public.brokerage_cases;
CREATE TRIGGER brokerage_cases_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_cases
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

DROP TRIGGER IF EXISTS brokerage_mandates_status_transition_guard ON public.brokerage_mandates;
CREATE TRIGGER brokerage_mandates_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_mandates
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

DROP TRIGGER IF EXISTS brokerage_viewings_status_transition_guard ON public.brokerage_viewings;
CREATE TRIGGER brokerage_viewings_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_viewings
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

DROP TRIGGER IF EXISTS brokerage_offers_status_transition_guard ON public.brokerage_offers;
CREATE TRIGGER brokerage_offers_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_offers
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

DROP TRIGGER IF EXISTS brokerage_deals_status_transition_guard ON public.brokerage_deals;
CREATE TRIGGER brokerage_deals_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_deals
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

DROP TRIGGER IF EXISTS brokerage_commissions_status_transition_guard ON public.brokerage_commissions;
CREATE TRIGGER brokerage_commissions_status_transition_guard
  BEFORE UPDATE OF status ON public.brokerage_commissions
  FOR EACH ROW EXECUTE FUNCTION private.enforce_brokerage_status_transition();

COMMENT ON FUNCTION private.enforce_brokerage_status_transition() IS
  'Enforces allowed brokerage lifecycle transitions server-side; application checks are not the authorization boundary.';
