-- Keep inbound client messages strictly client-owned.
-- Official EGID replies must use the separately approved official_replies workflow.
DROP POLICY IF EXISTS messages_admin_reply_create ON public.messages;
DROP POLICY IF EXISTS messages_client_create ON public.messages;
DROP POLICY IF EXISTS messages_scoped_create ON public.messages;

CREATE POLICY messages_scoped_create
ON public.messages
FOR INSERT
TO authenticated
WITH CHECK (
  sender_user_id = (SELECT auth.uid())
  AND service_request_id IS NOT NULL
  AND EXISTS (
    SELECT 1
    FROM public.service_requests AS sr
    WHERE sr.id = messages.service_request_id
      AND sr.requester_user_id = (SELECT auth.uid())
  )
);
