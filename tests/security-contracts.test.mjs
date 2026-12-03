import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('client messages and official admin replies use one scoped insert policy', async () => {
  const sql = await read('../supabase/migrations/20261203225000_egid0_consolidate_message_insert_policy_v1.sql');
  assert.match(sql, /CREATE POLICY messages_scoped_create[\s\S]*?FOR INSERT[\s\S]*?TO authenticated/i);
  assert.match(sql, /sender_user_id\s*=\s*\(SELECT auth\.uid\(\)\)/i);
  assert.match(sql, /sr\.requester_user_id\s*=\s*\(SELECT auth\.uid\(\)\)/i);
  assert.match(sql, /private\.is_platform_admin\(\)/i);
  assert.match(sql, /service_request_id IS NOT NULL/i);
});

test('request messaging is text-only, request-scoped, and uses authenticated identity', async () => {
  const component = await read('../RequestMessages.tsx');
  assert.match(component, /from\('messages'\)/);
  assert.match(component, /service_request_id: requestId/);
  assert.match(component, /sender_user_id: userId/);
  assert.match(component, /maxLength=\{5000\}/);
  assert.match(component, /Text-only messaging/);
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
