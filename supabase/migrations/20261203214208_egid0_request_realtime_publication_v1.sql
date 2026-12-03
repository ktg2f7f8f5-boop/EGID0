-- EGID0: register request-thread tables for Supabase Realtime.
-- Guard every operation so this migration is safe across projects where the
-- standard publication or a table is not present yet.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    if to_regclass('public.messages') is not null
       and not exists (
         select 1 from pg_publication_tables
         where pubname = 'supabase_realtime'
           and schemaname = 'public'
           and tablename = 'messages'
       ) then
      alter publication supabase_realtime add table public.messages;
    end if;

    if to_regclass('public.official_replies') is not null
       and not exists (
         select 1 from pg_publication_tables
         where pubname = 'supabase_realtime'
           and schemaname = 'public'
           and tablename = 'official_replies'
       ) then
      alter publication supabase_realtime add table public.official_replies;
    end if;
  else
    raise notice 'supabase_realtime publication is unavailable; request tables were not registered';
  end if;
end;
$$;
