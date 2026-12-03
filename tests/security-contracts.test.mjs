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

test('every official-reply RPC is restricted to authenticated callers and checks admin authorization', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
  const rpcs = [
    'create_official_reply(uuid,text,text)',
    'update_official_reply(uuid,text)',
    'submit_official_reply(uuid)',
    'review_official_reply(uuid,text)',
    'approve_official_reply(uuid)',
    'send_official_reply(uuid)',
    'reject_official_reply(uuid,text)',
    'withdraw_official_reply(uuid,text)',
  ];
  for (const signature of rpcs) {
    assert.ok(sql.includes('revoke all on function public.' + signature + ' from public, anon;'), signature + ' is not public');
    assert.ok(sql.includes('grant execute on function public.' + signature + ' to authenticated;'), signature + ' is granted to signed-in users');
  }
  const functionBodies = sql.split('create or replace function public.').slice(1);
  for (const body of functionBodies) {
    if (!body.includes('official_reply')) continue;
    assert.match(body, /security definer/i);
    assert.match(body, /set search_path = pg_catalog, public, private, auth/i);
    assert.match(body, /private\.is_platform_admin\(\)/i);
  }
});
