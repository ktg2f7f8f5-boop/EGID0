import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('canonical applied message migrations preserve payment guard and client-only inserts', async () => {
  const initial = await read('../supabase/migrations/20261203203610_egid0_official_replies_and_active_payment_guard_v1.sql');
  const consolidate = await read('../supabase/migrations/20261203204114_egid0_consolidate_message_insert_policy_v1.sql');
  assert.match(initial, /CREATE UNIQUE INDEX IF NOT EXISTS payments_one_active_booking_transfer/i);
  assert.match(initial, /status IN \('submitted', 'under_review'\)/i);
  assert.match(initial, /CREATE POLICY messages_admin_reply_create/i);
  assert.match(consolidate, /DROP POLICY IF EXISTS messages_admin_reply_create/i);
  assert.match(consolidate, /CREATE POLICY messages_client_create/i);
  assert.match(consolidate, /sr.requester_user_id = \(SELECT auth.uid\(\)\)/i);
  assert.doesNotMatch(consolidate, /private\.is_platform_admin\(\)/i);
});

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
  assert.ok(component.includes("setDraft('')"));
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


test('unapplied migration drift is preserved outside the active Supabase migration directory', async () => {
  const active = await readdir(new URL('../supabase/migrations/', import.meta.url));
  assert.equal(active.some(name => /^202612032(20000|25000)_/.test(name)), false);
  const legacyAdmin = await read('../docs/archive/unapplied-migration-drift/20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql');
  const combinedPolicy = await read('../docs/archive/unapplied-migration-drift/20261203225000_egid0_consolidate_message_insert_policy_v1.sql');
  assert.match(legacyAdmin, /CREATE POLICY messages_admin_reply_create/i);
  assert.match(combinedPolicy, /CREATE POLICY messages_scoped_create/i);
  assert.ok(combinedPolicy.includes('private.is_platform_admin()'));
});

test('brokerage qualification uses a compare-and-set update to prevent stale concurrent actions', async () => {
  const app = await read('../App.tsx');
  const start = app.indexOf('async function adminQualifyBrokerageCase');
  const end = app.indexOf('\n  async function submitRequest', start);
  assert.ok(start >= 0 && end > start, 'brokerage qualification handler exists');
  const handler = app.slice(start, end);
  assert.match(handler, /\.eq\('id',item\.id\)/);
  assert.match(handler, /\.eq\('status','new'\)/);
  assert.match(handler, /\.select\('id,status'\)/);
  assert.match(handler, /\.maybeSingle\(\)/);
  assert.match(handler, /if\(!data\)/);
  assert.match(handler, /already changed|تغيرت حالة ملف الوساطة/);
});

test('standalone unified UI preview is demo-only and cannot grant local admin or call AI providers directly', async () => {
  const preview = await read('../public/preview/egid-unified-ui-v4-phase-2.html');
  const app = await read('../App.tsx');
  assert.ok(preview.includes('egid-preview-safety-banner'));
  assert.ok(preview.includes('لوحة الإدارة غير متاحة في المعاينة المحلية'));
  for (const blocked of ['OWNER_EMAIL_HASH', 'OWNER_PASS_HASH', 'generativelanguage.googleapis.com', 'api.openai.com']) {
    assert.equal(preview.includes(blocked), false, blocked + ' must not be embedded in the preview');
  }
  assert.ok(preview.includes('function syncToCloudApi()'));
  assert.ok(preview.includes('return Promise.resolve(null);'));
  assert.ok(preview.includes("chosenRole = 'investor'"));
  assert.ok(preview.includes("rRole = 'investor'"));
  assert.ok(app.includes('preview/egid-unified-ui-v4-phase-2.html'));
});


test('official replies are writable only through admin-checked workflow RPCs', async () => {
  const sql = await read('../supabase/migrations/20261209220000_egid0_official_reply_rpc_only_writes_v1.sql');
  const component = await read('../RequestMessages.tsx');
  assert.match(sql, /revoke all on table public\.official_replies from public, anon, authenticated/i);
  assert.match(sql, /revoke all on table public\.official_reply_events from public, anon, authenticated/i);
  assert.match(sql, /grant select on table public\.official_replies to authenticated/i);
  assert.match(sql, /grant select on table public\.official_reply_events to authenticated/i);
  assert.match(sql, /drop policy if exists official_replies_admin_insert/i);
  assert.match(sql, /drop policy if exists official_replies_admin_update/i);
  assert.match(sql, /drop policy if exists official_reply_events_admin_insert/i);
  const functions = {
    create_official_reply: 'uuid, text, text',
    update_official_reply: 'uuid, text',
    submit_official_reply: 'uuid',
    review_official_reply: 'uuid, text',
    approve_official_reply: 'uuid',
    send_official_reply: 'uuid',
    reject_official_reply: 'uuid, text',
    withdraw_official_reply: 'uuid, text',
  };
  for (const [name, signature] of Object.entries(functions)) {
    assert.ok(sql.includes(`alter function public.${name}(${signature}) security definer;`), name + ' uses controlled SECURITY DEFINER');
    assert.ok(sql.includes(`alter function public.${name}(${signature}) set search_path = pg_catalog;`), name + ' pins search_path');
    assert.ok(sql.includes(`grant execute on function public.${name}(${signature}) to authenticated;`), name + ' is callable by authenticated users');
    assert.ok(component.includes(name), name + ' is invoked through the UI workflow');
  }
  assert.doesNotMatch(sql, /grant (insert|update|all) on table public\.official_replies to authenticated/i);
  assert.doesNotMatch(sql, /grant (insert|update|all) on table public\.official_reply_events to authenticated/i);
  assert.doesNotMatch(component, /from\('official_replies'\)\.(insert|update|upsert)\(/);
});


test('booking confirmation requires a verified payment at the database boundary', async () => {
  const sql = await read('../supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql');
  const app = await read('../App.tsx');
  assert.match(sql, /create or replace function private\.enforce_booking_confirmation_requires_verified_payment\(\)/i);
  assert.match(sql, /security invoker/i);
  assert.match(sql, /set search_path = pg_catalog/i);
  assert.match(sql, /new\.booking_status = 'confirmed'/i);
  assert.match(sql, /new\.payment_status is distinct from 'verified'/i);
  assert.match(sql, /from public\.payments p[\s\S]*p\.booking_id = new\.id[\s\S]*p\.status = 'verified'[\s\S]*for share/i);
  assert.match(sql, /raise exception 'booking_requires_verified_payment'/i);
  assert.match(sql, /create trigger bookings_require_verified_payment_before_confirmation/i);
  assert.match(app, /hasVerifiedTransfer=adminPayments\.some\(payment=>payment\.booking_id===booking\.id && payment\.status==='verified'\)/);
});


test('confirmed bookings retain their verified payment and payment cannot be detached', async () => {
  const sql = await read('../supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql');
  assert.match(sql, /create or replace function private\.prevent_verified_payment_revocation_for_confirmed_booking\(\)/i);
  assert.match(sql, /from public\.bookings b[\s\S]*b\.id = old\.booking_id[\s\S]*b\.booking_status = 'confirmed'/i);
  assert.match(sql, /new\.status is distinct from 'verified'/i);
  assert.match(sql, /new\.booking_id is distinct from old\.booking_id/i);
  assert.match(sql, /create trigger payments_preserve_confirmed_booking_verification/i);
  assert.match(sql, /before update of status, booking_id[\s\S]*on public\.payments/i);
});

test('verified payment cannot be deleted while its booking remains confirmed', async () => {
  const sql = await read('../supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql');
  assert.match(sql, /create or replace function private\.prevent_verified_payment_deletion_for_confirmed_booking\(\)/i);
  assert.match(sql, /old\.status = 'verified'[\s\S]*b\.booking_status = 'confirmed'/i);
  assert.match(sql, /create trigger payments_preserve_confirmed_booking_verification_on_delete/i);
  assert.match(sql, /before delete[\s\S]*on public\.payments/i);
});
