-- EGID0: enforce the official-reply state machine at the database boundary.
-- RLS admin policies alone do not prevent direct API updates to status/approval columns.
-- This trigger keeps the existing SECURITY INVOKER RPCs, while validating every write.

CREATE OR REPLACE FUNCTION public.enforce_official_reply_state_machine()
RETURNS trigger
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog
AS $function$
DECLARE
  v_actor uuid := auth.uid();
BEGIN
  IF v_actor IS NULL OR NOT private.is_platform_admin() THEN
    RAISE EXCEPTION 'not_authorized' USING errcode = '42501';
  END IF;

  IF TG_OP = 'INSERT' THEN
    IF NEW.author_user_id IS DISTINCT FROM v_actor
       OR NEW.status <> 'draft'
       OR NEW.reviewer_user_id IS NOT NULL
       OR NEW.reviewed_at IS NOT NULL
       OR NEW.approver_user_id IS NOT NULL
       OR NEW.approved_at IS NOT NULL
       OR NEW.sent_at IS NOT NULL
       OR NEW.rejection_reason IS NOT NULL THEN
      RAISE EXCEPTION 'official_reply_must_start_as_author_draft' USING errcode = '42501';
    END IF;
    IF NEW.body_text IS NULL OR length(btrim(NEW.body_text)) NOT BETWEEN 1 AND 5000 THEN
      RAISE EXCEPTION 'invalid_reply_body' USING errcode = '22023';
    END IF;
    NEW.body_text := btrim(NEW.body_text);
    NEW.created_at := now();
    NEW.updated_at := now();
    RETURN NEW;
  END IF;

  IF TG_OP <> 'UPDATE' THEN
    RAISE EXCEPTION 'unsupported_official_reply_operation' USING errcode = '42501';
  END IF;

  IF NEW.id IS DISTINCT FROM OLD.id
     OR NEW.service_request_id IS DISTINCT FROM OLD.service_request_id
     OR NEW.author_user_id IS DISTINCT FROM OLD.author_user_id
     OR NEW.source_language IS DISTINCT FROM OLD.source_language
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'official_reply_identity_fields_are_immutable' USING errcode = '42501';
  END IF;

  IF OLD.status = 'draft' AND NEW.status = 'draft' THEN
    IF OLD.author_user_id IS DISTINCT FROM v_actor
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'only_author_may_edit_draft_body' USING errcode = '42501';
    END IF;
    IF NEW.body_text IS NULL OR length(btrim(NEW.body_text)) NOT BETWEEN 1 AND 5000 THEN
      RAISE EXCEPTION 'invalid_reply_body' USING errcode = '22023';
    END IF;
    NEW.body_text := btrim(NEW.body_text);

  ELSIF OLD.status = 'draft' AND NEW.status = 'pending_review' THEN
    IF OLD.author_user_id IS DISTINCT FROM v_actor
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'invalid_submit_transition' USING errcode = '42501';
    END IF;

  ELSIF OLD.status = 'pending_review' AND NEW.status = 'reviewed' THEN
    IF OLD.author_user_id = v_actor
       OR OLD.reviewer_user_id IS NOT NULL
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'invalid_review_transition' USING errcode = '42501';
    END IF;
    NEW.reviewer_user_id := v_actor;
    NEW.reviewed_at := now();

  ELSIF OLD.status = 'reviewed' AND NEW.status = 'approved' THEN
    IF OLD.author_user_id = v_actor
       OR OLD.reviewer_user_id IS NULL
       OR OLD.reviewer_user_id = v_actor
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'invalid_approval_transition' USING errcode = '42501';
    END IF;
    NEW.approver_user_id := v_actor;
    NEW.approved_at := now();

  ELSIF OLD.status = 'approved' AND NEW.status = 'sent' THEN
    IF OLD.approver_user_id IS DISTINCT FROM v_actor
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'invalid_send_transition' USING errcode = '42501';
    END IF;
    NEW.sent_at := now();

  ELSIF OLD.status IN ('pending_review', 'reviewed') AND NEW.status = 'rejected' THEN
    IF OLD.author_user_id = v_actor
       OR (OLD.reviewer_user_id IS NOT NULL AND OLD.reviewer_user_id = v_actor)
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS NULL
       OR length(btrim(NEW.rejection_reason)) < 3 THEN
      RAISE EXCEPTION 'invalid_rejection_transition' USING errcode = '42501';
    END IF;
    NEW.rejection_reason := btrim(NEW.rejection_reason);

  ELSIF OLD.status IN ('draft', 'pending_review') AND NEW.status = 'withdrawn' THEN
    IF OLD.author_user_id IS DISTINCT FROM v_actor
       OR NEW.body_text IS DISTINCT FROM OLD.body_text
       OR NEW.reviewer_user_id IS DISTINCT FROM OLD.reviewer_user_id
       OR NEW.reviewed_at IS DISTINCT FROM OLD.reviewed_at
       OR NEW.approver_user_id IS DISTINCT FROM OLD.approver_user_id
       OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
       OR NEW.sent_at IS DISTINCT FROM OLD.sent_at
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason THEN
      RAISE EXCEPTION 'invalid_withdraw_transition' USING errcode = '42501';
    END IF;

  ELSE
    RAISE EXCEPTION 'invalid_official_reply_state_transition' USING errcode = '42501';
  END IF;

  NEW.updated_at := now();
  RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS official_replies_state_machine ON public.official_replies;
CREATE TRIGGER official_replies_state_machine
BEFORE INSERT OR UPDATE ON public.official_replies
FOR EACH ROW
EXECUTE FUNCTION public.enforce_official_reply_state_machine();

-- An event must describe the current row state and be attributed to the actor
-- recorded by that transition. Repeated state-transition events are prohibited.
DROP POLICY IF EXISTS official_reply_events_admin_insert ON public.official_reply_events;
CREATE POLICY official_reply_events_admin_insert
ON public.official_reply_events
FOR INSERT
TO authenticated
WITH CHECK (
  private.is_platform_admin()
  AND actor_user_id = (SELECT auth.uid())
  AND EXISTS (
    SELECT 1
    FROM public.official_replies AS r
    WHERE r.id = official_reply_events.official_reply_id
      AND (
        (official_reply_events.action = 'created'
          AND r.status = 'draft'
          AND r.author_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'updated'
          AND r.status = 'draft'
          AND r.author_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'submitted'
          AND r.status = 'pending_review'
          AND r.author_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'reviewed'
          AND r.status = 'reviewed'
          AND r.reviewer_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'approved'
          AND r.status = 'approved'
          AND r.approver_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'sent'
          AND r.status = 'sent'
          AND r.approver_user_id = (SELECT auth.uid()))
        OR (official_reply_events.action = 'rejected'
          AND r.status = 'rejected'
          AND r.author_user_id <> (SELECT auth.uid())
          AND (r.reviewer_user_id IS NULL OR r.reviewer_user_id <> (SELECT auth.uid())))
        OR (official_reply_events.action = 'withdrawn'
          AND r.status = 'withdrawn'
          AND r.author_user_id = (SELECT auth.uid()))
      )
  )
);

CREATE UNIQUE INDEX IF NOT EXISTS official_reply_events_one_per_transition
ON public.official_reply_events (official_reply_id, action)
WHERE action <> 'updated';

-- Every row change gets an event, even if a caller writes directly through the
-- Data API instead of using the RPC. Existing RPC-created events are detected
-- and are not duplicated.
CREATE OR REPLACE FUNCTION public.ensure_official_reply_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog
AS $function$
DECLARE
  v_action text;
  v_actor uuid := auth.uid();
BEGIN
  IF TG_OP = 'INSERT' THEN
    v_action := 'created';
  ELSIF NEW.status IS DISTINCT FROM OLD.status THEN
    v_action := CASE NEW.status
      WHEN 'pending_review' THEN 'submitted'
      WHEN 'reviewed' THEN 'reviewed'
      WHEN 'approved' THEN 'approved'
      WHEN 'sent' THEN 'sent'
      WHEN 'rejected' THEN 'rejected'
      WHEN 'withdrawn' THEN 'withdrawn'
      ELSE NULL
    END;
  ELSE
    v_action := 'updated';
  END IF;

  IF v_action IS NOT NULL AND v_actor IS NOT NULL
     AND NOT EXISTS (
       SELECT 1
       FROM public.official_reply_events AS e
       WHERE e.official_reply_id = NEW.id
         AND e.action = v_action
         AND e.actor_user_id = v_actor
     ) THEN
    INSERT INTO public.official_reply_events (
      official_reply_id, actor_user_id, action
    ) VALUES (
      NEW.id, v_actor, v_action
    );
  END IF;

  RETURN NULL;
END;
$function$;

DROP TRIGGER IF EXISTS official_replies_event_integrity ON public.official_replies;
CREATE CONSTRAINT TRIGGER official_replies_event_integrity
AFTER INSERT OR UPDATE ON public.official_replies
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION public.ensure_official_reply_event();

REVOKE ALL ON FUNCTION public.enforce_official_reply_state_machine() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.enforce_official_reply_state_machine() TO authenticated;
REVOKE ALL ON FUNCTION public.ensure_official_reply_event() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.ensure_official_reply_event() TO authenticated;
