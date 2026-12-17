-- EGID0: approval-gated official platform replies.
-- Inbound client messages remain in public.messages. Outbound official replies
-- are stored separately and become client-visible only after status = 'sent'.

create table if not exists public.official_replies (
  id uuid primary key default gen_random_uuid(),
  service_request_id uuid not null references public.service_requests(id) on delete cascade,
  body_text text not null check (length(btrim(body_text)) between 1 and 5000),
  source_language text not null check (source_language in ('ar','en')),
  status text not null default 'draft'
    check (status in ('draft','pending_review','reviewed','approved','sent','rejected','withdrawn')),
  author_user_id uuid not null references auth.users(id),
  reviewer_user_id uuid references auth.users(id),
  reviewed_at timestamptz,
  approver_user_id uuid references auth.users(id),
  approved_at timestamptz,
  sent_at timestamptz,
  rejection_reason text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint official_reply_reviewer_not_author
    check (reviewer_user_id is null or reviewer_user_id <> author_user_id),
  constraint official_reply_approver_not_author
    check (approver_user_id is null or approver_user_id <> author_user_id),
  constraint official_reply_approver_not_reviewer
    check (approver_user_id is null or reviewer_user_id is null or approver_user_id <> reviewer_user_id),
  constraint official_reply_state_timestamps check (
    (status not in ('reviewed','approved','sent') or reviewed_at is not null)
    and (status not in ('approved','sent') or approved_at is not null)
    and (status <> 'sent' or sent_at is not null)
  )
);

create index if not exists official_replies_request_created_idx
  on public.official_replies(service_request_id, created_at desc);
create index if not exists official_replies_status_created_idx
  on public.official_replies(status, created_at desc);

create table if not exists public.official_reply_events (
  id bigint generated always as identity primary key,
  official_reply_id uuid not null references public.official_replies(id) on delete cascade,
  actor_user_id uuid not null references auth.users(id),
  action text not null check (action in ('created','updated','submitted','reviewed','approved','sent','rejected','withdrawn')),
  note text,
  occurred_at timestamptz not null default now()
);
create index if not exists official_reply_events_reply_time_idx
  on public.official_reply_events(official_reply_id, occurred_at);

alter table public.official_replies enable row level security;
alter table public.official_reply_events enable row level security;

drop policy if exists official_replies_read on public.official_replies;
create policy official_replies_read on public.official_replies
for select to authenticated
using (
  private.is_platform_admin()
  or (
    status = 'sent'
    and exists (
      select 1 from public.service_requests sr
      where sr.id = official_replies.service_request_id
        and sr.requester_user_id = (select auth.uid())
    )
  )
);

drop policy if exists official_reply_events_admin_read on public.official_reply_events;
create policy official_reply_events_admin_read on public.official_reply_events
for select to authenticated
using (private.is_platform_admin());

revoke all on public.official_replies from anon, authenticated;
revoke all on public.official_reply_events from anon, authenticated;
grant select on public.official_replies to authenticated;
grant select on public.official_reply_events to authenticated;

-- Only clients may insert inbound messages. Admin replies must use the workflow RPCs.
drop policy if exists messages_scoped_create on public.messages;
create policy messages_client_create on public.messages
for insert to authenticated
with check (
  sender_user_id = (select auth.uid())
  and service_request_id is not null
  and exists (
    select 1 from public.service_requests sr
    where sr.id = messages.service_request_id
      and sr.requester_user_id = (select auth.uid())
  )
);

create or replace function public.create_official_reply(
  p_service_request_id uuid,
  p_body_text text,
  p_source_language text default 'ar'
) returns uuid
language plpgsql
security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_id uuid;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  if p_body_text is null or length(btrim(p_body_text)) not between 1 and 5000 then
    raise exception 'invalid_reply_body' using errcode = '22023';
  end if;
  if p_source_language is null or p_source_language not in ('ar','en') then
    raise exception 'invalid_source_language' using errcode = '22023';
  end if;
  if not exists (select 1 from public.service_requests where id = p_service_request_id) then
    raise exception 'service_request_not_found' using errcode = 'P0002';
  end if;
  insert into public.official_replies(service_request_id, body_text, source_language, author_user_id)
  values (p_service_request_id, btrim(p_body_text), p_source_language, auth.uid())
  returning id into v_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action)
  values (v_id, auth.uid(), 'created');
  return v_id;
end;
$$;

create or replace function public.update_official_reply(
  p_reply_id uuid,
  p_body_text text
) returns void
language plpgsql
security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  if p_body_text is null or length(btrim(p_body_text)) not between 1 and 5000 then
    raise exception 'invalid_reply_body' using errcode = '22023';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.author_user_id <> auth.uid() or v_reply.status <> 'draft' then
    raise exception 'invalid_edit_transition' using errcode = '42501';
  end if;
  update public.official_replies
    set body_text=btrim(p_body_text), updated_at=now()
    where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action)
  values (p_reply_id, auth.uid(), 'updated');
end;
$$;

create or replace function public.submit_official_reply(p_reply_id uuid)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.author_user_id <> auth.uid() or v_reply.status <> 'draft' then
    raise exception 'invalid_submit_transition' using errcode = '42501';
  end if;
  update public.official_replies set status='pending_review', updated_at=now() where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action)
  values (p_reply_id, auth.uid(), 'submitted');
end;
$$;

create or replace function public.review_official_reply(p_reply_id uuid, p_note text default null)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.status <> 'pending_review' or v_reply.author_user_id = auth.uid() then
    raise exception 'invalid_review_transition' using errcode = '42501';
  end if;
  update public.official_replies
    set status='reviewed', reviewer_user_id=auth.uid(), reviewed_at=now(), updated_at=now()
    where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action, note)
  values (p_reply_id, auth.uid(), 'reviewed', nullif(btrim(p_note),''));
end;
$$;

create or replace function public.approve_official_reply(p_reply_id uuid)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.status <> 'reviewed'
     or v_reply.author_user_id = auth.uid()
     or v_reply.reviewer_user_id is null
     or v_reply.reviewer_user_id = auth.uid() then
    raise exception 'invalid_approval_transition' using errcode = '42501';
  end if;
  update public.official_replies
    set status='approved', approver_user_id=auth.uid(), approved_at=now(), updated_at=now()
    where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action)
  values (p_reply_id, auth.uid(), 'approved');
end;
$$;

create or replace function public.send_official_reply(p_reply_id uuid)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.status <> 'approved' or v_reply.approver_user_id <> auth.uid() then
    raise exception 'invalid_send_transition' using errcode = '42501';
  end if;
  update public.official_replies
    set status='sent', sent_at=now(), updated_at=now()
    where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action)
  values (p_reply_id, auth.uid(), 'sent');
end;
$$;

create or replace function public.reject_official_reply(p_reply_id uuid, p_reason text)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  if p_reason is null or length(btrim(p_reason)) < 3 then
    raise exception 'rejection_reason_required' using errcode = '22023';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.status not in ('pending_review','reviewed')
     or v_reply.author_user_id = auth.uid()
     or (v_reply.reviewer_user_id is not null and v_reply.reviewer_user_id = auth.uid()) then
    raise exception 'invalid_rejection_transition' using errcode = '42501';
  end if;
  update public.official_replies
    set status='rejected', rejection_reason=btrim(p_reason), updated_at=now()
    where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action, note)
  values (p_reply_id, auth.uid(), 'rejected', btrim(p_reason));
end;
$$;

create or replace function public.withdraw_official_reply(p_reply_id uuid, p_reason text default null)
returns void language plpgsql security definer
set search_path = pg_catalog, public, private, auth
as $$
declare v_reply public.official_replies%rowtype;
begin
  if auth.uid() is null or not private.is_platform_admin() then
    raise exception 'not_authorized' using errcode = '42501';
  end if;
  select * into v_reply from public.official_replies where id=p_reply_id for update;
  if not found or v_reply.author_user_id <> auth.uid() or v_reply.status not in ('draft','pending_review') then
    raise exception 'invalid_withdraw_transition' using errcode = '42501';
  end if;
  update public.official_replies set status='withdrawn', updated_at=now() where id=p_reply_id;
  insert into public.official_reply_events(official_reply_id, actor_user_id, action, note)
  values (p_reply_id, auth.uid(), 'withdrawn', nullif(btrim(p_reason),''));
end;
$$;

revoke all on function public.create_official_reply(uuid,text,text) from public, anon;
revoke all on function public.update_official_reply(uuid,text) from public, anon;
revoke all on function public.submit_official_reply(uuid) from public, anon;
revoke all on function public.review_official_reply(uuid,text) from public, anon;
revoke all on function public.approve_official_reply(uuid) from public, anon;
revoke all on function public.send_official_reply(uuid) from public, anon;
revoke all on function public.reject_official_reply(uuid,text) from public, anon;
revoke all on function public.withdraw_official_reply(uuid,text) from public, anon;
grant execute on function public.create_official_reply(uuid,text,text) to authenticated;
grant execute on function public.update_official_reply(uuid,text) to authenticated;
grant execute on function public.submit_official_reply(uuid) to authenticated;
grant execute on function public.review_official_reply(uuid,text) to authenticated;
grant execute on function public.approve_official_reply(uuid) to authenticated;
grant execute on function public.send_official_reply(uuid) to authenticated;
grant execute on function public.reject_official_reply(uuid,text) to authenticated;
grant execute on function public.withdraw_official_reply(uuid,text) to authenticated;

-- Enable row-change notifications when the standard Supabase publication exists.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (
       select 1 from pg_publication_tables
       where pubname = 'supabase_realtime'
         and schemaname = 'public'
         and tablename = 'official_replies'
     ) then
    alter publication supabase_realtime add table public.official_replies;
  end if;
end;
$$;
