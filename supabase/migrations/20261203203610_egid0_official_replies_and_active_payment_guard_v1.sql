-- EGID0: add the active booking-transfer uniqueness guard.
-- The admin message INSERT policy created here is superseded by the next
-- applied consolidation migration and the official-reply workflow migration.
DROP POLICY IF EXISTS messages_admin_reply_create ON public.messages;
CREATE POLICY messages_admin_reply_create
ON public.messages
FOR INSERT
TO authenticated
WITH CHECK (
  sender_user_id = (SELECT auth.uid())
  AND private.is_platform_admin()
  AND service_request_id IS NOT NULL
  AND EXISTS (
    SELECT 1
    FROM public.service_requests sr
    WHERE sr.id = messages.service_request_id
  )
);

CREATE UNIQUE INDEX IF NOT EXISTS payments_one_active_booking_transfer
ON public.payments (booking_id)
WHERE booking_id IS NOT NULL
  AND status IN ('submitted', 'under_review');
