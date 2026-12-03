import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('only the request owner may insert inbound messages; official replies use a separate workflow', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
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
  const sql = await read('../supabase/migrations/20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql');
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
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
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

test('each official-reply RPC independently enforces admin authorization and least privilege', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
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
  const blocks = sql.split(/(?=create or replace function public\\.)/i);
  for (const [name, args] of Object.entries(signatures)) {
    const block = blocks.find(part => new RegExp('^create or replace function public\\\\.' + name + '\\\\s*\\\\(', 'i').test(part.trim()));
    assert.ok(block, name + ' definition exists');
    const end = block.indexOf('$$;');
    assert.ok(end >= 0, name + ' body is dollar-quoted and closed');
    const definition = block.slice(0, end + 3);
    const [header, body = ''] = definition.split(/as \\\$\\\$/i);
    assert.match(header, /security definer/i, name + ' is SECURITY DEFINER');
    assert.match(header, /set search_path = pg_catalog, public, private, auth/i, name + ' pins search_path');
    assert.match(body, /auth\\.uid\\(\\)/i, name + ' checks authenticated identity');
    assert.match(body, /private\\.is_platform_admin\\(\\)/i, name + ' checks admin authorization');
    assert.ok(sql.toLowerCase().includes('revoke all on function public.' + name + '(' + args + ') from public, anon;'), name + ' revokes public/anon');
    assert.ok(sql.toLowerCase().includes('grant execute on function public.' + name + '(' + args + ') to authenticated;'), name + ' grants authenticated');
  }
});

test('official reply and inbound message tables have narrowly scoped RLS policies', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
  assert.match(sql, /alter table public\\.official_replies enable row level security/i);
  assert.match(sql, /alter table public\\.official_reply_events enable row level security/i);
  assert.match(sql, /status = 'sent'[\\s\\S]*?sr\\.requester_user_id = \\(select auth\\.uid\\(\\)\\)/i);
  assert.match(sql, /drop policy if exists messages_scoped_create on public\\.messages/i);
  const policy = sql.match(/create policy messages_client_create[\\s\\S]*?;/i)?.[0] || '';
  assert.ok(policy.includes('sr.requester_user_id = (select auth.uid())'));
  assert.equal(policy.includes('private.is_platform_admin()'), false);
});

test('request realtime publication migration is guarded and includes both message streams', async () => {
  const sql = await read('../supabase/migrations/20261203235500_egid0_request_realtime_publication_v1.sql');
  assert.match(sql, /pg_publication/);
  assert.match(sql, /pg_publication_tables/);
  assert.match(sql, /public\\.messages/);
  assert.match(sql, /public\\.official_replies/);
});
