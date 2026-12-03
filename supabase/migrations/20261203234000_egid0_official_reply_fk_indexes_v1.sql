-- EGID0: add covering indexes for foreign keys reported by Supabase Performance Advisor.
-- Partial indexes are used for nullable reviewer/approver references.
CREATE INDEX IF NOT EXISTS official_replies_author_user_id_idx
  ON public.official_replies (author_user_id);

CREATE INDEX IF NOT EXISTS official_replies_reviewer_user_id_idx
  ON public.official_replies (reviewer_user_id)
  WHERE reviewer_user_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS official_replies_approver_user_id_idx
  ON public.official_replies (approver_user_id)
  WHERE approver_user_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS official_reply_events_actor_user_id_idx
  ON public.official_reply_events (actor_user_id);
