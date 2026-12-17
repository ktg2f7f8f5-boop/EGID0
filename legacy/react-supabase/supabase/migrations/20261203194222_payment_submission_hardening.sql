-- Restrict client-submitted payments to exact, management-set amounts.
-- Clients may submit bank-transfer references only; verification metadata remains admin-controlled.
DROP POLICY IF EXISTS payments_client_submit ON public.payments;

CREATE POLICY payments_client_submit
ON public.payments
FOR INSERT
TO authenticated
WITH CHECK (
  payer_user_id = (SELECT auth.uid())
  AND status = 'submitted'
  AND payment_method = 'bank_transfer'
  AND verified_by IS NULL
  AND verified_at IS NULL
  AND reference_text IS NOT NULL
  AND length(btrim(reference_text)) BETWEEN 1 AND 160
  AND (
    (invoice_id IS NOT NULL AND booking_id IS NULL
      AND EXISTS (
        SELECT 1
        FROM public.invoices AS i
        WHERE i.id = payments.invoice_id
          AND i.customer_user_id = (SELECT auth.uid())
          AND i.amount = payments.amount
          AND i.currency = payments.currency
          AND i.status IN ('issued', 'partially_paid')
      ))
    OR
    (booking_id IS NOT NULL AND invoice_id IS NULL
      AND EXISTS (
        SELECT 1
        FROM public.bookings AS b
        WHERE b.id = payments.booking_id
          AND b.client_user_id = (SELECT auth.uid())
          AND b.session_amount IS NOT NULL
          AND b.session_amount > 0
          AND b.session_amount = payments.amount
          AND b.currency = payments.currency
      ))
  )
);
