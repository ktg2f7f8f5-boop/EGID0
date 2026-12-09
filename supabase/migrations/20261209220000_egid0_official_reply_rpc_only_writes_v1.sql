-- Restore the official-reply workflow as the only authenticated write path.
-- SECURITY DEFINER is narrowly scoped: each RPC checks auth.uid() and the
-- platform-admin capability, validates its state transition, and runs with a
-- fixed pg_catalog search_path. All relation/function references in the RPC
-- bodies are schema-qualified.
--
-- Do not apply this migration to the live project during the read-only audit.
-- It is staged for isolated review and owner-approved deployment only.

revoke all on table public.official_replies from public, anon, authenticated;
revoke all on table public.official_reply_events from public, anon, authenticated;
grant select on table public.official_replies to authenticated;
grant select on table public.official_reply_events to authenticated;

drop policy if exists official_replies_admin_insert on public.official_replies;
drop policy if exists official_replies_admin_update on public.official_replies;
drop policy if exists official_reply_events_admin_insert on public.official_reply_events;

alter function public.create_official_reply(uuid, text, text) security definer;
alter function public.create_official_reply(uuid, text, text) set search_path = pg_catalog;
alter function public.update_official_reply(uuid, text) security definer;
alter function public.update_official_reply(uuid, text) set search_path = pg_catalog;
alter function public.submit_official_reply(uuid) security definer;
alter function public.submit_official_reply(uuid) set search_path = pg_catalog;
alter function public.review_official_reply(uuid, text) security definer;
alter function public.review_official_reply(uuid, text) set search_path = pg_catalog;
alter function public.approve_official_reply(uuid) security definer;
alter function public.approve_official_reply(uuid) set search_path = pg_catalog;
alter function public.send_official_reply(uuid) security definer;
alter function public.send_official_reply(uuid) set search_path = pg_catalog;
alter function public.reject_official_reply(uuid, text) security definer;
alter function public.reject_official_reply(uuid, text) set search_path = pg_catalog;
alter function public.withdraw_official_reply(uuid, text) security definer;
alter function public.withdraw_official_reply(uuid, text) set search_path = pg_catalog;

revoke all on function public.create_official_reply(uuid, text, text) from public, anon;
revoke all on function public.update_official_reply(uuid, text) from public, anon;
revoke all on function public.submit_official_reply(uuid) from public, anon;
revoke all on function public.review_official_reply(uuid, text) from public, anon;
revoke all on function public.approve_official_reply(uuid) from public, anon;
revoke all on function public.send_official_reply(uuid) from public, anon;
revoke all on function public.reject_official_reply(uuid, text) from public, anon;
revoke all on function public.withdraw_official_reply(uuid, text) from public, anon;

grant execute on function public.create_official_reply(uuid, text, text) to authenticated;
grant execute on function public.update_official_reply(uuid, text) to authenticated;
grant execute on function public.submit_official_reply(uuid) to authenticated;
grant execute on function public.review_official_reply(uuid, text) to authenticated;
grant execute on function public.approve_official_reply(uuid) to authenticated;
grant execute on function public.send_official_reply(uuid) to authenticated;
grant execute on function public.reject_official_reply(uuid, text) to authenticated;
grant execute on function public.withdraw_official_reply(uuid, text) to authenticated;
