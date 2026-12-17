import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const read = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('only the request owner may insert inbound messages; official replies use a separate workflow', async () => {
  const sql = await read('../supabase/migrations/20261212170000_restore_client_only_message_insert.sql');
  const policy = sql.split('CREATE POLICY messages_scoped_create')[1]?.split(';')[0] || '';
  assert.ok(policy.length > 0, 'final client-only insert policy exists');
  assert.ok(policy.includes('sender_user_id = (SELECT auth.uid())'));
  assert.ok(policy.includes('sr.requester_user_id = (SELECT auth.uid())'));
  assert.equal(policy.includes('private.is_platform_admin()'), false);
  assert.equal(/OR\s+private\.is_platform_admin\s*\(/i.test(policy), false);
  const ui = await read('../RequestMessages.tsx');
  assert.match(ui, /create_official_reply/);
  assert.match(ui, /update_official_reply/);
  assert.match(ui, /send_official_reply/);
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

test('connected backend keeps live expert/service data isolated while guest property preview has a labelled fallback', async () => {
  const app = await read('../App.tsx');
  assert.ok(app.includes('useState<Property[]>(demoProperties)'));
  assert.ok(app.includes('setProperties(guestPreview ? demoProperties : [])'));
  assert.ok(app.includes('data?.length ? data : guestPreview ? demoProperties : []'));
  assert.ok(app.includes('useState<any[]>(backendConfigured ? [] : experts)'));
  assert.ok(app.includes('useState<any[]>(backendConfigured ? [] : services)'));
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

test('admin brokerage workspace reads all existing lifecycle records and audit history', async () => {
  const app = await read('../App.tsx');
  for (const table of ['brokerage_mandates','brokerage_viewings','brokerage_offers','brokerage_deals','brokerage_commissions','audit_logs']) {
    assert.ok(app.includes("from('" + table + "')"), table + ' is loaded for the admin workspace');
  }
  for (const state of ['adminBrokerageMandates','adminBrokerageViewings','adminBrokerageOffers','adminBrokerageDeals','adminBrokerageCommissions','adminAuditLogs']) {
    assert.ok(app.includes('set' + state[0].toUpperCase() + state.slice(1)), state + ' state is populated');
  }
  assert.ok(app.includes('Platform audit log'));
  assert.ok(app.includes('سجل تدقيق الوساطة والمنصة'));
});


test('admin can schedule a viewing with server-side admin identity and validated future time', async () => {
  const app = await read('../App.tsx');
  const start = app.indexOf('async function adminScheduleBrokerageViewing');
  const end = app.indexOf('async function adminUpdateBrokerageViewing', start);
  assert.ok(start >= 0 && end > start, 'viewing scheduler exists');
  const handler = app.slice(start, end);
  assert.match(handler, /adminAccess/);
  assert.match(handler, /session\.user\.id/);
  assert.match(handler, /parsedDate\.getTime\(\)<=Date\.now\(\)/);
  assert.match(handler, /from\('brokerage_viewings'\)\.insert/);
  assert.match(handler, /created_by:session\.user\.id/);
});
test('admin viewing and offer decisions use status compare-and-set guards', async () => {
  const app = await read('../App.tsx');
  for (const fn of ['adminUpdateBrokerageViewing','adminReviewBrokerageOffer']) {
    const start = app.indexOf('async function ' + fn);
    assert.ok(start >= 0, fn + ' exists');
    const next = app.indexOf('\n  async function ', start + 10);
    const handler = app.slice(start, next > start ? next : app.length);
    assert.match(handler, /\.eq\('status',item\.status\)/);
    assert.match(handler, /\.maybeSingle\(\)/);
    assert.match(handler, /if\(!data\)/);
  }
  assert.match(app, /adminReviewBrokerageOffer\(item,'accepted'\)/);
  assert.match(app, /adminUpdateBrokerageViewing\(item,'completed'\)/);
});


test('admin deal creation is tied to an accepted offer and validates the unique case deal', async () => {
  const app = await read('../App.tsx');
  const start = app.indexOf('async function adminCreateBrokerageDeal');
  const end = app.indexOf('async function adminUpdateBrokerageDeal',start);
  assert.ok(start >= 0 && end > start);
  const handler = app.slice(start,end);
  assert.match(handler,/offer\.status!=='accepted'/);
  assert.match(handler,/adminBrokerageDeals\.some\(row=>row\.case_id===offer\.case_id\)/);
  assert.match(handler,/from\('brokerage_deals'\)\.insert/);
  assert.match(handler,/agreed_amount:agreedAmount/);
});
test('deal completion uses compare-and-set while commission transitions use server-authoritative RPCs', async () => {
  const app = await read('../App.tsx');

  const dealStart = app.indexOf('async function adminUpdateBrokerageDeal');
  const dealEnd = app.indexOf('\n  async function ', dealStart + 10);
  assert.ok(dealStart >= 0 && dealEnd > dealStart, 'deal status handler exists');
  const dealHandler = app.slice(dealStart, dealEnd);
  assert.match(dealHandler,/\.eq\('status',item\.status\)/);
  assert.match(dealHandler,/\.maybeSingle\(\)/);
  assert.match(dealHandler,/if\(!data\)/);

  const commissionStart = app.indexOf('async function adminUpdateBrokerageCommission');
  const commissionEnd = app.indexOf('\n  async function ', commissionStart + 10);
  assert.ok(commissionStart >= 0 && commissionEnd > commissionStart, 'commission status handler exists');
  const commissionHandler = app.slice(commissionStart, commissionEnd);
  assert.match(commissionHandler,/\.rpc\('record_brokerage_commission_payment'/);
  assert.match(commissionHandler,/\.rpc\('transition_brokerage_commission_status'/);
  assert.match(commissionHandler,/p_expected_status:item\.status/);
  assert.match(commissionHandler,/p_reason:transitionReason/);
  assert.match(commissionHandler,/if\(error\)/);
  assert.doesNotMatch(commissionHandler,/from\('brokerage_commissions'\)\.update\(/);

  assert.match(app,/adminCreateBrokerageCommission\(event,item\)/);
  assert.match(app,/adminUpdateBrokerageDeal\(item,'completed'\)/);
});


test('brokerage case assignment requires an approved agent, direct supervisor and server-side compare-and-set', async () => {
  const app = await read('../App.tsx');
  const start = app.indexOf('async function adminAssignBrokerageCase');
  const end = app.indexOf('async function adminScheduleBrokerageViewing', start);
  assert.ok(start >= 0 && end > start, 'brokerage assignment handler exists');
  const handler = app.slice(start, end);
  assert.match(handler, /uuidPattern\.test\(brokerUserId\)/);
  assert.match(handler, /uuidPattern\.test\(supervisorUserId\)/);
  assert.match(handler, /brokerUserId===supervisorUserId/);
  assert.match(handler, /reason\.length<8/);
  assert.match(handler, /supabase\.rpc\('assign_brokerage_case'/);
  assert.match(handler, /p_broker_user_id:brokerUserId/);
  assert.match(handler, /p_supervisor_user_id:supervisorUserId/);
  assert.match(handler, /p_expected_broker_user_id:item\.assigned_to\?\?null/);
  assert.match(handler, /if\(error\)/);
  assert.match(app, /adminSupervisorDrafts\[item\.id\]/);
  assert.match(app, /adminAssignmentReasonDrafts\[item\.id\]/);
  assert.match(app, /Direct human supervisor ID/);
});



test('brokerage mandate creation is draft-only and verifies active client and property', async () => {
  const app = await read('../App.tsx');
  const start = app.indexOf('async function adminCreateBrokerageMandate');
  const end = app.indexOf('async function adminAssignBrokerageCase', start);
  assert.ok(start >= 0 && end > start, 'mandate creation handler exists');
  const handler = app.slice(start, end);
  assert.match(handler, /adminAccess/);
  assert.match(handler, /uuidPattern\.test\(clientUserId\)/);
  assert.match(handler, /verification_status!=='verified'/);
  assert.match(handler, /from\('profiles'\)/);
  assert.match(handler, /account_status','active'/);
  assert.match(handler, /from\('user_roles'\)/);
  assert.match(handler, /eq\('role','client'\)/);
  assert.match(handler, /commissionValue>100/);
  assert.match(handler, /end_date<mandateDraft\.start_date/);
  assert.match(handler, /status:'draft'/);
  assert.doesNotMatch(handler, /status:'active'/);
  assert.match(app, /adminCreateBrokerageMandate\}/);
  assert.match(app, /mandateDraft\.property_id/);
  assert.match(app, /Creating draft/);
});


test('full platform demo sandbox uses synthetic local-only fixtures and has valid script syntax', async () => {
  const html = await read('../public/preview/full-platform-demo.html');
  const script = html.split('<script>')[1]?.split('</script>')[0];
  assert.ok(script, 'demo sandbox script exists');
  assert.doesNotThrow(() => new vm.Script(script), 'demo sandbox JavaScript parses');
  for (const collection of ['properties','cases','mandates','viewings','offers','deals','projects','services','requests','experts','bookings','finance','dictionary','audit']) {
    assert.match(script, new RegExp('\\b'+collection+':\\s*\\['), collection+' fixture collection exists');
  }
  for (const portal of ['admin','client','expert','provider']) {
    assert.match(script, new RegExp(portal+':\\['), portal+' portal exists');
  }
  assert.match(script, /localStorage\.setItem\(KEY/);
  assert.match(html, /DEMO SANDBOX — LOCAL ONLY/);
  assert.doesNotMatch(script, /createClient\s*\(|\.from\(['"][a-z_]+['"]\)|fetch\s*\(/, 'sandbox must not call backend APIs');
  assert.match(html, /لا تُرسل إلى Supabase/);
});

test('new workflow UI uses server-authoritative booking and commission RPCs', async () => {
  const app = await read('../App.tsx');
  const commission = app.slice(app.indexOf('async function adminUpdateBrokerageCommission'), app.indexOf('async function submitRequest'));
  assert.match(commission, /if\s*\(nextStatus\s*===\s*'paid'\)/);
  assert.match(commission, /\.rpc\('record_brokerage_commission_payment'/);
  assert.match(commission, /p_payment_reference/);
  assert.match(commission, /p_evidence_reference/);
  assert.doesNotMatch(commission, /from\('brokerage_commissions'\)\.update\(\{status:nextStatus\}\)/);
  assert.match(commission, /\.rpc\('transition_brokerage_commission_status'/);
  assert.match(commission, /p_expected_status/);
  assert.match(commission, /p_reason/);
  const booking = app.slice(app.indexOf('async function submitBooking'), app.indexOf('function openPropertyCase'));
  assert.match(booking, /\.rpc\('create_booking_atomic'/);
  assert.doesNotMatch(booking, /from\('bookings'\)\.insert/);
  assert.match(booking, /Booking Concurrency/);
  assert.match(app, /responsibility_owner:requestResponsibility/);
  assert.match(app, /project_id:requestProjectId\|\|null/);
  assert.match(app, /estimated_cost:requestEstimatedCost/);
  assert.match(app, /target_date:requestTargetDate\|\|null/);
});
