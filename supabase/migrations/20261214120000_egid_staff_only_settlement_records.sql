-- EGID0: settlement recording is an owner/finance workflow, never a customer payment submission.
-- Preserve all historical payment rows; only remove the legacy client INSERT path.
BEGIN;

DROP POLICY IF EXISTS payments_client_submit ON public.payments;
REVOKE INSERT ON TABLE public.payments FROM anon, authenticated;

COMMENT ON TABLE public.payments IS
  'Legacy external settlement history. New settlement records are entered by authorized EGID owner/finance staff through the governed Frappe workflow; customers cannot submit payment references or proof.';

COMMIT;
