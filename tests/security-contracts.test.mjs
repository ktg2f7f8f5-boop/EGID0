import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('only the request owner may insert inbound messages; official replies use a separate workflow', async () => {
  const sql = await read('../supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql');
  const policy = sql.split('create policy messages_client_create')[1]?.split(');')[0] || '';
  assert.ok(policy.length > 0, 'client insert policy exists');
  assert.ok(policy.includes('sr.requester_user_id = (select auth.uid())'));
  assert.equal(policy.includes('private.is_platform_admin()'), false);
  assert.ok(sql.includes('create table if not exists public.official_replies'));
});

test('request messaging is text-only, request-scoped, and uses authenticated identity', async () => {
  const component = await read('../RequestMessages.tsx');
  assert.match(component, /from\('messages'\)/);
  assert.match(component, /service_request_id: requestId/);
  assert.match(component, /sender_user_id: userId/);
  assert.match(component, /maxLength=\{5000\}/);
  assert.ok(component.includes('Client messages are text-only'));
  assert.ok(component.includes('official_replies'));
  assert.ok(component.includes('Edit draft'));
  assert.ok(component.includes('update_official_reply'));
  assert.ok(component.includes("reply.status === 'sent'"));
  const app = await read('../App.tsx');
  assert.match(app, /<RequestMessages requestId=\{item\.id\} userId=\{session\.user\.id\} lang=\{lang\}\/>/);
  assert.match(app, /adminMode\/>/);
});

test('booking payment guard allows history but blocks concurrent active transfers', async () => {
  const sql = await read('../supabase/migrations/20261203203610_egid0_official_replies_and_active_payment_guard_v1.sql');
  assert.match(sql, /CREATE UNIQUE INDEX IF NOT EXISTS payments_one_active_booking_transfer/i);
  assert.match(sql, /status IN \('submitted', 'under_review'\)/i);
  assert.match(sql, /WHERE booking_id IS NOT NULL/i);
});

test('admin navigation remains hidden unless authorization has succeeded', async () => {
  const app = await read('../App.tsx');
  assert.match(app, /nav\.filter\(item => item\.id !== 'admin' \|\| adminAccess\)/);
  assert.match(app, /setAdminAccess\(!hasLookupError && Boolean\(ownership\.data \|\| role\.data\)\)/);
});

test('voice transcription is visibly pending until reviewed', async () => {
  const inbox = await read('../AdminVoiceInbox.tsx');
  assert.match(inbox, /Machine transcript — awaiting admin review/);
  assert.match(inbox, /review_status === 'reviewed'/);
});

test('voice recording remains private and uses authenticated user folder paths', async () => {
  const recorder = await read('../VoiceNoteRecorder.tsx');
  assert.match(recorder, /egid-voice-evidence/);
  assert.match(recorder, /userId \+ '\//);
  assert.match(recorder, /audio\//);
});

test('official platform replies require author, reviewer, approver and send transitions', async () => {
  const sql = await read('../supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql');
  const component = await read('../RequestMessages.tsx');
  for (const rpc of ['create_official_reply','update_official_reply','submit_official_reply','review_official_reply','approve_official_reply','send_official_reply','reject_official_reply','withdraw_official_reply']) {
    assert.ok(sql.includes('create or replace function public.' + rpc), rpc + ' function exists');
    assert.ok(sql.includes('grant execute on function public.' + rpc), rpc + ' is granted to authenticated');
  }
  assert.ok(sql.includes('reviewer_user_id <> author_user_id'));
  assert.ok(sql.includes('approver_user_id <> author_user_id'));
  assert.ok(sql.includes('approver_user_id <> reviewer_user_id'));
  assert.ok(sql.includes("status = 'sent'"));
  assert.ok(sql.includes('sr.requester_user_id = (select auth.uid())'));
  for (const rpc of ['create_official_reply','update_official_reply','submit_official_reply','review_official_reply','approve_official_reply','send_official_reply']) {
    assert.ok(component.includes(rpc), rpc + ' is called by UI');
  }
});

test('each official-reply RPC is admin-gated and hardened to invoker security', async () => {
  const sql = await read('../supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql');
  const hardening = await read('../supabase/migrations/20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql');
  const signatures = {
    create_official_reply: 'uuid,text,text',
    update_official_reply: 'uuid,text',
    submit_official_reply: 'uuid',
    review_official_reply: 'uuid,text',
    approve_official_reply: 'uuid',
    send_official_reply: 'uuid',
    reject_official_reply: 'uuid,text',
    withdraw_official_reply: 'uuid,text',
  };
  const blocks = sql.split('create or replace function public.').slice(1);
  for (const [name, args] of Object.entries(signatures)) {
    const block = blocks.find(part => part.trimStart().startsWith(name + '('));
    assert.ok(block, name + ' definition exists');
    const delimiter = block.indexOf('as $$');
    const endBody = block.indexOf('$$;', delimiter + 5);
    assert.ok(delimiter >= 0 && endBody >= 0, name + ' body is dollar-quoted and closed');
    const header = block.slice(0, delimiter).toLowerCase();
    const body = block.slice(delimiter + 5, endBody).toLowerCase();
    assert.ok(header.includes('security definer'), name + ' is initially defined for controlled hardening');
    assert.ok(hardening.toLowerCase().includes('alter function public.' + name + '(' + args + ') security invoker;'), name + ' is converted to SECURITY INVOKER');
    assert.ok(hardening.toLowerCase().includes('alter function public.' + name + '(' + args + ') set search_path = pg_catalog;'), name + ' pins search_path to pg_catalog');
    assert.ok(body.includes('auth.uid()'), name + ' checks authenticated identity');
    assert.ok(body.includes('private.is_platform_admin()'), name + ' checks admin authorization');
    assert.ok(sql.toLowerCase().includes('revoke all on function public.' + name + '(' + args + ') from public, anon;'), name + ' revokes public/anon');
    assert.ok(sql.toLowerCase().includes('grant execute on function public.' + name + '(' + args + ') to authenticated;'), name + ' grants authenticated');
  }
});

test('official reply and inbound message tables have narrowly scoped RLS policies', async () => {
  const sql = await read('../supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql');
  assert.ok(sql.includes('alter table public.official_replies enable row level security'));
  assert.ok(sql.includes('alter table public.official_reply_events enable row level security'));
  assert.ok(sql.includes("status = 'sent'"));
  assert.ok(sql.includes('sr.requester_user_id = (select auth.uid())'));
  assert.ok(sql.includes('drop policy if exists messages_scoped_create on public.messages'));
  const policyStart = sql.indexOf('create policy messages_client_create');
  const policyEnd = sql.indexOf(';', policyStart);
  const policy = policyStart >= 0 && policyEnd >= 0 ? sql.slice(policyStart, policyEnd) : '';
  assert.ok(policy.includes('sr.requester_user_id = (select auth.uid())'));
  assert.equal(policy.includes('private.is_platform_admin()'), false);
});

test('request realtime publication migration is guarded and includes both message streams', async () => {
  const sql = await read('../supabase/migrations/20261203214208_egid0_request_realtime_publication_v1.sql');
  assert.ok(sql.includes("pubname = 'supabase_realtime'"));
  assert.ok(sql.includes('pg_publication_tables'));
  assert.ok(sql.includes('alter publication supabase_realtime add table public.messages'));
  assert.ok(sql.includes('alter publication supabase_realtime add table public.official_replies'));
});

test('browser configuration exposes only the Supabase publishable key', async () => {
  const client = await read('../supabase.ts');
  const env = await read('../.env.example');
  const ignore = await read('../.gitignore');
  assert.ok(client.includes('VITE_SUPABASE_PUBLISHABLE_KEY'));
  assert.equal(/service[_-]?role|service_role|secret[_-]?key/i.test(client + env), false);
  assert.ok(env.includes('VITE_SUPABASE_URL='));
  assert.ok(env.includes('VITE_SUPABASE_PUBLISHABLE_KEY='));
  for (const rule of ['.env', '.env.*', '!.env.example', 'node_modules/', 'dist/']) {
    assert.ok(ignore.includes(rule), '.gitignore contains ' + rule);
  }
});

test('connected backend never falls back to demo experts, services or properties', async () => {
  const app = await read('../App.tsx');
  assert.ok(app.includes('useState<Property[]>(backendConfigured ? [] : demoProperties)'));
  assert.ok(app.includes('useState<any[]>(backendConfigured ? [] : experts)'));
  assert.ok(app.includes('useState<any[]>(backendConfigured ? [] : services)'));
  assert.ok(app.includes('setProperties((data||[]) as Property[])'));
  assert.ok(app.includes('setPublicExperts((data||[])'));
  assert.ok(app.includes('setCatalogServices((data||[])'));
});

test('switching request threads clears the previous request content and draft', async () => {
  const component = await read('../RequestMessages.tsx');
  assert.ok(component.includes('setMessages([])'));
  assert.ok(component.includes('setReplies([])'));
  assert.ok(component.includes('setDraft(\'\')'));
  assert.ok(component.includes('setEditingReplyId(null)'));
});


test('official reply writes are constrained by admin-only RLS and table grants', async () => {
  const sql = await read('../supabase/migrations/20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql');
  const insertPolicy = sql.split('create policy official_replies_admin_insert')[1]?.split(');')[0] || '';
  const updatePolicy = sql.split('create policy official_replies_admin_update')[1]?.split(';')[0] || '';
  const eventPolicy = sql.split('create policy official_reply_events_admin_insert')[1]?.split(');')[0] || '';
  assert.ok(insertPolicy.includes('private.is_platform_admin()'));
  assert.ok(updatePolicy.includes('private.is_platform_admin()'));
  assert.ok(eventPolicy.includes('private.is_platform_admin()'));
  assert.ok(sql.includes('alter function public.create_official_reply(uuid,text,text) security invoker'));
  assert.ok(sql.includes('alter function public.withdraw_official_reply(uuid,text) security invoker'));
  assert.ok(sql.includes('set search_path = pg_catalog'));
  assert.ok(sql.includes('grant insert, update on public.official_replies to authenticated'));
  assert.ok(sql.includes('grant insert on public.official_reply_events to authenticated'));
});

test('applied message consolidation migration is client-owner-only', async () => {
  const sql = await read('../supabase/migrations/20261203204114_egid0_consolidate_message_insert_policy_v1.sql');
  const policy = sql.split('CREATE POLICY messages_client_create')[1]?.split(';')[0] || '';
  assert.ok(policy.includes('sr.requester_user_id = (SELECT auth.uid())'));
  assert.equal(policy.includes('private.is_platform_admin()'), false);
  assert.match(sql, /DROP POLICY IF EXISTS messages_admin_reply_create/i);
});

test('recent migration filenames match the live EGID0 migration versions', async () => {
  const files = await readdir(new URL('../supabase/migrations/', import.meta.url));
  for (const name of [
    '20261203202008_industrial_property_license_tracking.sql',
    '20261203203610_egid0_official_replies_and_active_payment_guard_v1.sql',
    '20261203204114_egid0_consolidate_message_insert_policy_v1.sql',
    '20261203214102_egid0_official_reply_approval_gate_v2.sql',
    '20261203214208_egid0_request_realtime_publication_v1.sql',
    '20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql',
    '20261203233000_egid0_official_reply_transition_guard_v1.sql',
    '20261203234000_egid0_official_reply_fk_indexes_v1.sql',
  ]) assert.ok(files.includes(name), name + ' exists');
  assert.equal(files.some(name => name.startsWith('20261203220000_')), false);
  assert.equal(files.some(name => name.startsWith('20261203225000_')), false);
});


test('official reply database writes enforce the state machine and actor separation', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_transition_guard_v1.sql');
  assert.match(sql, /CREATE TRIGGER official_replies_state_machine/i);
  assert.match(sql, /BEFORE INSERT OR UPDATE ON public\.official_replies/i);
  assert.match(sql, /SECURITY INVOKER/i);
  assert.match(sql, /SET search_path = pg_catalog/i);
  assert.match(sql, /official_reply_must_start_as_author_draft/i);
  assert.match(sql, /official_reply_identity_fields_are_immutable/i);
  assert.match(sql, /OLD\.author_user_id = v_actor/i);
  assert.match(sql, /OLD\.reviewer_user_id = v_actor/i);
  assert.match(sql, /OLD\.approver_user_id IS DISTINCT FROM v_actor/i);
  assert.match(sql, /CREATE CONSTRAINT TRIGGER official_replies_event_integrity/i);
  assert.match(sql, /DEFERRABLE INITIALLY DEFERRED/i);
  assert.match(sql, /official_reply_events_one_per_transition/i);
  assert.match(sql, /DROP POLICY IF EXISTS official_reply_events_admin_insert/i);
  assert.match(sql, /official_reply_events\.action = 'reviewed'/i);
  assert.match(sql, /official_reply_events\.action = 'approved'/i);
  assert.match(sql, /official_reply_events\.action = 'sent'/i);
  assert.match(sql, /official_reply_events\.action = 'rejected'/i);
  assert.match(sql, /official_reply_events\.action = 'withdrawn'/i);
  assert.match(sql, /OLD\.status = 'draft' AND NEW\.status = 'pending_review'/i);
  assert.match(sql, /OLD\.status = 'pending_review' AND NEW\.status = 'reviewed'/i);
  assert.match(sql, /OLD\.status = 'reviewed' AND NEW\.status = 'approved'/i);
  assert.match(sql, /OLD\.status = 'approved' AND NEW\.status = 'sent'/i);
  assert.match(sql, /NEW\.status = 'rejected'/i);
  assert.match(sql, /NEW\.status = 'withdrawn'/i);
  assert.match(sql, /NEW\.author_user_id IS DISTINCT FROM v_actor/i);
  assert.equal(/SECURITY DEFINER/i.test(sql), false);
});


test('official reply foreign-key performance indexes cover advisor findings', async () => {
  const sql = await read('../supabase/migrations/20261203234000_egid0_official_reply_fk_indexes_v1.sql');
  assert.match(sql, /official_replies_author_user_id_idx/i);
  assert.match(sql, /official_replies_reviewer_user_id_idx/i);
  assert.match(sql, /official_replies_approver_user_id_idx/i);
  assert.match(sql, /official_reply_events_actor_user_id_idx/i);
  assert.match(sql, /WHERE reviewer_user_id IS NOT NULL/i);
  assert.match(sql, /WHERE approver_user_id IS NOT NULL/i);
});
