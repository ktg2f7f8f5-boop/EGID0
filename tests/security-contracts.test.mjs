import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('only the request owner may insert inbound messages; admin replies use a separate workflow', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
  assert.match(sql, /CREATE POLICY messages_client_create[\\s\\S]*?FOR INSERT[\\s\\S]*?TO authenticated/i);
  assert.match(sql, /sender_user_id\\s*=\\s*\\(select auth\\.uid\\(\\)\\)/i);
  assert.match(sql, /sr\\.requester_user_id\\s*=\\s*\\(select auth\\.uid\\(\\)\\)/i);
  assert.match(sql, /official_replies/);
  assert.doesNotMatch(sql.match(/create policy messages_client_create[\\s\\S]*?\\);/i)?.[0] || '', /private\\.is_platform_admin/);
});

test('request messaging is text-only, request-scoped, and uses authenticated identity', async () => {
  const component = await read('../RequestMessages.tsx');
  assert.match(component, /from\('messages'\)/);
  assert.match(component, /service_request_id: requestId/);
  assert.match(component, /sender_user_id: userId/);
  assert.match(component, /maxLength=\{5000\}/);
  assert.match(component, /Client messages are text-only/);
  assert.match(component, /official_replies/);
  assert.doesNotMatch(component, /adminMode \? \(isAr \? 'إرسال الرد'/);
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

test('official platform replies are approval-gated and never inserted into the inbound messages table', async () => {
  const sql = await read('../supabase/migrations/20261203233000_egid0_official_reply_approval_gate_v2.sql');
  const component = await read('../RequestMessages.tsx');
  for (const rpc of ['create_official_reply','submit_official_reply','review_official_reply','approve_official_reply','send_official_reply','reject_official_reply','withdraw_official_reply']) {
    assert.match(sql, new RegExp('function public\\\\.' + rpc, 'i'));
    assert.match(sql, new RegExp('grant execute on function public\\\\.' + rpc, 'i'));
  }
  assert.match(sql, /reviewer_user_id <> author_user_id/i);
  assert.match(sql, /approver_user_id <> author_user_id/i);
  assert.match(sql, /approver_user_id <> reviewer_user_id/i);
  assert.match(sql, /status = 'sent'[\\s\\S]*?requester_user_id = \\(select auth\\.uid\\(\\)\\)/i);
  assert.match(sql, /messages_client_create[\\s\\S]*?sr\\.requester_user_id = \\(select auth\\.uid\\(\\)\\)/i);
  assert.match(component, /create_official_reply/);
  assert.match(component, /submit_official_reply/);
  assert.match(component, /review_official_reply/);
  assert.match(component, /approve_official_reply/);
  assert.match(component, /send_official_reply/);
  assert.match(component, /reply\\.status === 'sent'/);
});
