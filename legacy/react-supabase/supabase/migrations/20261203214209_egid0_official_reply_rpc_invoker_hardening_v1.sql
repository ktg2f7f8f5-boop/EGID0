-- Remove SECURITY DEFINER elevation from public official-reply RPCs.
-- The authenticated caller is constrained by table grants and admin-only RLS policies.

revoke all on public.official_replies from public, anon;
revoke all on public.official_reply_events from public, anon;
grant insert, update on public.official_replies to authenticated;
grant insert on public.official_reply_events to authenticated;

drop policy if exists official_replies_admin_insert on public.official_replies;
create policy official_replies_admin_insert on public.official_replies
for insert to authenticated
with check (
  private.is_platform_admin()
  and author_user_id = (select auth.uid())
);

drop policy if exists official_replies_admin_update on public.official_replies;
create policy official_replies_admin_update on public.official_replies
for update to authenticated
using (private.is_platform_admin())
with check (private.is_platform_admin());

drop policy if exists official_reply_events_admin_insert on public.official_reply_events;
create policy official_reply_events_admin_insert on public.official_reply_events
for insert to authenticated
with check (
  private.is_platform_admin()
  and actor_user_id = (select auth.uid())
);

alter function public.create_official_reply(uuid,text,text) security invoker;
alter function public.create_official_reply(uuid,text,text) set search_path = pg_catalog;
alter function public.update_official_reply(uuid,text) security invoker;
alter function public.update_official_reply(uuid,text) set search_path = pg_catalog;
alter function public.submit_official_reply(uuid) security invoker;
alter function public.submit_official_reply(uuid) set search_path = pg_catalog;
alter function public.review_official_reply(uuid,text) security invoker;
alter function public.review_official_reply(uuid,text) set search_path = pg_catalog;
alter function public.approve_official_reply(uuid) security invoker;
alter function public.approve_official_reply(uuid) set search_path = pg_catalog;
alter function public.send_official_reply(uuid) security invoker;
alter function public.send_official_reply(uuid) set search_path = pg_catalog;
alter function public.reject_official_reply(uuid,text) security invoker;
alter function public.reject_official_reply(uuid,text) set search_path = pg_catalog;
alter function public.withdraw_official_reply(uuid,text) security invoker;
alter function public.withdraw_official_reply(uuid,text) set search_path = pg_catalog;
