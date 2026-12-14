-- EGID0: auditable brokerage commission collection ledger.
-- Development-branch artifact only. Do not apply to the live project until staging approval.
CREATE TABLE IF NOT EXISTS public.brokerage_commission_payment_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 commission_id uuid NOT NULL REFERENCES public.brokerage_commissions(id) ON DELETE RESTRICT,
 amount numeric(18,2) NOT NULL CHECK (amount > 0),
 currency char(3) NOT NULL,
 payment_reference text NOT NULL CHECK (length(btrim(payment_reference)) BETWEEN 4 AND 160),
 evidence_reference text NOT NULL CHECK (length(btrim(evidence_reference)) BETWEEN 4 AND 500),
 received_at timestamptz NOT NULL DEFAULT now(),
 recorded_by uuid NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS brokerage_commission_payment_events_commission_idx
 ON public.brokerage_commission_payment_events (commission_id, received_at, id);
ALTER TABLE public.brokerage_commission_payment_events ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS brokerage_commission_payment_events_finance_read ON public.brokerage_commission_payment_events;
CREATE POLICY brokerage_commission_payment_events_finance_read
 ON public.brokerage_commission_payment_events FOR SELECT TO authenticated
 USING (private.is_platform_admin() OR private.has_current_egid_role('finance'));
REVOKE ALL ON TABLE public.brokerage_commission_payment_events FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.brokerage_commission_payment_events TO authenticated;
CREATE OR REPLACE FUNCTION private.prevent_commission_payment_event_mutation()
RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public, pg_temp AS $function$
BEGIN
 RAISE EXCEPTION 'Commission payment evidence is append-only; % is not permitted', TG_OP USING ERRCODE = 'insufficient_privilege';
END;
$function$;
REVOKE ALL ON FUNCTION private.prevent_commission_payment_event_mutation() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS brokerage_commission_payment_events_no_mutation ON public.brokerage_commission_payment_events;
CREATE TRIGGER brokerage_commission_payment_events_no_mutation
 BEFORE UPDATE OR DELETE ON public.brokerage_commission_payment_events
 FOR EACH ROW EXECUTE FUNCTION private.prevent_commission_payment_event_mutation();
CREATE OR REPLACE FUNCTION public.record_brokerage_commission_payment(
 p_commission_id uuid, p_amount numeric, p_currency text,
 p_payment_reference text, p_evidence_reference text, p_received_at timestamptz DEFAULT now()
)
RETURNS public.brokerage_commission_payment_events
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, private, auth, pg_temp AS $function$
DECLARE
 v_actor uuid := auth.uid();
 v_commission public.brokerage_commissions%ROWTYPE;
 v_event public.brokerage_commission_payment_events%ROWTYPE;
 v_total numeric(18,2);
BEGIN
 IF v_actor IS NULL THEN RAISE EXCEPTION 'Authenticated human actor required' USING ERRCODE = 'insufficient_privilege'; END IF;
 IF NOT private.is_platform_admin() AND NOT private.has_current_egid_role('finance') THEN
  RAISE EXCEPTION 'Finance role or platform administrator required' USING ERRCODE = 'insufficient_privilege';
 END IF;
 IF p_commission_id IS NULL OR p_amount IS NULL OR p_amount <= 0
  OR p_currency IS NULL OR p_currency !~ '^[A-Z]{3}$'
  OR p_payment_reference IS NULL OR length(btrim(p_payment_reference)) NOT BETWEEN 4 AND 160
  OR p_evidence_reference IS NULL OR length(btrim(p_evidence_reference)) NOT BETWEEN 4 AND 500
  OR p_received_at IS NULL THEN
  RAISE EXCEPTION 'Valid commission, positive amount, currency, payment reference, evidence reference and receipt time are required'
   USING ERRCODE = 'invalid_parameter_value';
 END IF;
 SELECT * INTO v_commission FROM public.brokerage_commissions WHERE id = p_commission_id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Brokerage commission not found' USING ERRCODE = 'no_data_found'; END IF;
 IF v_commission.status NOT IN ('pending', 'invoiced', 'disputed') THEN
  RAISE EXCEPTION 'Commission is not open for payment recording' USING ERRCODE = 'check_violation';
 END IF;
 IF v_commission.currency <> p_currency THEN RAISE EXCEPTION 'Payment currency must match the commission currency' USING ERRCODE = 'check_violation'; END IF;
 SELECT COALESCE(sum(amount), 0) INTO v_total FROM public.brokerage_commission_payment_events WHERE commission_id = p_commission_id;
 IF v_total + p_amount > v_commission.commission_amount THEN
  RAISE EXCEPTION 'Payment exceeds the outstanding commission balance' USING ERRCODE = 'check_violation';
 END IF;
 INSERT INTO public.brokerage_commission_payment_events (
  commission_id, amount, currency, payment_reference, evidence_reference, received_at, recorded_by
 ) VALUES (
  p_commission_id, round(p_amount, 2), p_currency, btrim(p_payment_reference),
  btrim(p_evidence_reference), p_received_at, v_actor
 ) RETURNING * INTO v_event;
 v_total := v_total + round(p_amount, 2);
 IF v_total = v_commission.commission_amount THEN
  UPDATE public.brokerage_commissions SET status = 'paid' WHERE id = p_commission_id;
 ELSIF v_commission.status = 'pending' THEN
  UPDATE public.brokerage_commissions SET status = 'invoiced' WHERE id = p_commission_id;
 END IF;
 RETURN v_event;
END;
$function$;
REVOKE ALL ON FUNCTION public.record_brokerage_commission_payment(uuid,numeric,text,text,text,timestamptz) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.record_brokerage_commission_payment(uuid,numeric,text,text,text,timestamptz) TO authenticated;
COMMENT ON TABLE public.brokerage_commission_payment_events IS
 'Append-only payment evidence ledger; partial receipts accumulate and a commission is marked paid only when evidenced receipts equal the full commission amount.';


CREATE OR REPLACE FUNCTION private.guard_brokerage_commission_paid_transition()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, private, pg_temp
AS $function$
DECLARE
  v_evidenced_total numeric(18,2);
BEGIN
  IF NEW.status = 'paid' AND OLD.status IS DISTINCT FROM NEW.status THEN
    SELECT COALESCE(sum(amount), 0) INTO v_evidenced_total
    FROM public.brokerage_commission_payment_events
    WHERE commission_id = NEW.id;

    IF v_evidenced_total <> NEW.commission_amount THEN
      RAISE EXCEPTION 'Commission cannot be marked paid without exact matching receipt evidence'
        USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.guard_brokerage_commission_paid_transition() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS brokerage_commission_paid_requires_receipts ON public.brokerage_commissions;
CREATE TRIGGER brokerage_commission_paid_requires_receipts
  BEFORE UPDATE OF status ON public.brokerage_commissions
  FOR EACH ROW EXECUTE FUNCTION private.guard_brokerage_commission_paid_transition();
