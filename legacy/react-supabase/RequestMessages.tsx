import { useEffect, useState, type FormEvent } from 'react'
import { supabase } from './supabase'
import type { Lang } from './data'

type MessageRow = {
  id: string
  service_request_id: string
  sender_user_id: string
  body_text: string
  source_language: string | null
  translated_text: string | null
  translated_language: string | null
  created_at: string
}

type OfficialReplyRow = {
  id: string
  service_request_id: string
  body_text: string
  source_language: 'ar' | 'en'
  status: 'draft' | 'pending_review' | 'reviewed' | 'approved' | 'sent' | 'rejected' | 'withdrawn'
  author_user_id: string
  reviewer_user_id: string | null
  approver_user_id: string | null
  rejection_reason: string | null
  created_at: string
  updated_at: string
}

type ReplyAction = 'submit' | 'review' | 'approve' | 'send' | 'reject' | 'withdraw'

type Props = {
  requestId: string
  userId: string
  lang: Lang
  adminMode?: boolean
}

const statusLabel = (status: OfficialReplyRow['status'], isAr: boolean) => {
  const labels = {
    draft: ['مسودة', 'Draft'],
    pending_review: ['بانتظار المراجعة', 'Pending review'],
    reviewed: ['تمت المراجعة', 'Reviewed'],
    approved: ['معتمد', 'Approved'],
    sent: ['تم الإرسال', 'Sent'],
    rejected: ['مرفوض', 'Rejected'],
    withdrawn: ['مسحوب', 'Withdrawn'],
  } as const
  return labels[status][isAr ? 0 : 1]
}

export default function RequestMessages({ requestId, userId, lang, adminMode = false }: Props) {
  const isAr = lang === 'ar'
  const [messages, setMessages] = useState<MessageRow[]>([])
  const [replies, setReplies] = useState<OfficialReplyRow[]>([])
  const [draft, setDraft] = useState('')
  const [editingReplyId, setEditingReplyId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  async function load(isActive: () => boolean = () => true) {
    if (!supabase || !requestId || !userId) {
      if (isActive()) setLoading(false)
      return
    }
    const [messageResult, replyResult] = await Promise.all([
      supabase.from('messages')
        .select('id,service_request_id,sender_user_id,body_text,source_language,translated_text,translated_language,created_at')
        .eq('service_request_id', requestId)
        .order('created_at', { ascending: true })
        .limit(100),
      supabase.from('official_replies')
        .select('id,service_request_id,body_text,source_language,status,author_user_id,reviewer_user_id,approver_user_id,rejection_reason,created_at,updated_at')
        .eq('service_request_id', requestId)
        .order('created_at', { ascending: true })
        .limit(100),
    ])
    if (!isActive()) return
    if (messageResult.error || replyResult.error) {
      setError(isAr ? 'تعذر تحميل المراسلات. تحقق من صلاحيات الطلب.' : 'Messages could not be loaded. Check request access.')
    } else {
      setMessages((messageResult.data || []) as MessageRow[])
      setReplies((replyResult.data || []) as OfficialReplyRow[])
    }
    setLoading(false)
  }

  useEffect(() => {
    let live = true
    setLoading(true)
    setMessages([])
    setReplies([])
    setDraft('')
    setEditingReplyId(null)
    setError('')
    const refresh = async () => { await load(() => live) }
    void refresh()
    if (!supabase) return () => { live = false }
    const channel = supabase.channel(`egid-request-thread-${requestId}`)
      .on('postgres_changes', { event: '*', schema: 'public', table: 'messages', filter: `service_request_id=eq.${requestId}` }, () => { void refresh() })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'official_replies', filter: `service_request_id=eq.${requestId}` }, () => { void refresh() })
      .subscribe()
    return () => {
      live = false
      void supabase?.removeChannel(channel)
    }
  }, [requestId, userId, isAr, adminMode])

  async function sendClientMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = draft.trim()
    if (!supabase || !body || sending || body.length > 5000) return
    setSending(true)
    setError('')
    const { error: insertError } = await supabase.from('messages').insert({
      service_request_id: requestId,
      sender_user_id: userId,
      body_text: body,
      source_language: isAr ? 'ar' : 'en',
    })
    if (insertError) setError(isAr ? 'لم يتم إرسال الرسالة. راجع صلاحيات الطلب وحاول مجدداً.' : 'Message was not sent. Check request access and try again.')
    else { setDraft(''); await load() }
    setSending(false)
  }

  function startEditing(reply: OfficialReplyRow) {
    setEditingReplyId(reply.id)
    setDraft(reply.body_text)
    setError('')
  }

  function cancelEditing() {
    setEditingReplyId(null)
    setDraft('')
  }

  async function createDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = draft.trim()
    if (!supabase || !body || sending || body.length > 5000) return
    setSending(true)
    setError('')
    const { error: rpcError } = editingReplyId
      ? await supabase.rpc('update_official_reply', { p_reply_id: editingReplyId, p_body_text: body })
      : await supabase.rpc('create_official_reply', {
          p_service_request_id: requestId,
          p_body_text: body,
          p_source_language: isAr ? 'ar' : 'en',
        })
    if (rpcError) setError(isAr ? 'تعذر حفظ المسودة. تحقق من صلاحيات الإدارة.' : 'Could not save draft. Check admin permissions.')
    else { setDraft(''); setEditingReplyId(null); await load() }
    setSending(false)
  }

  async function transitionReply(replyId: string, action: ReplyAction, note?: string) {
    if (!supabase || sending) return
    setSending(true)
    setError('')
    const rpcByAction: Record<ReplyAction, { name: string; args: Record<string, string> }> = {
      submit: { name: 'submit_official_reply', args: { p_reply_id: replyId } },
      review: { name: 'review_official_reply', args: { p_reply_id: replyId, p_note: note || '' } },
      approve: { name: 'approve_official_reply', args: { p_reply_id: replyId } },
      send: { name: 'send_official_reply', args: { p_reply_id: replyId } },
      reject: { name: 'reject_official_reply', args: { p_reply_id: replyId, p_reason: note || (isAr ? 'مطلوب تعديل' : 'Revision required') } },
      withdraw: { name: 'withdraw_official_reply', args: { p_reply_id: replyId, p_reason: note || '' } },
    }
    const rpc = rpcByAction[action]
    const { error: rpcError } = await supabase.rpc(rpc.name, rpc.args)
    if (rpcError) setError(isAr ? 'لم تتم العملية؛ قد لا تتوفر لك صلاحية هذه المرحلة أو أن الحالة تغيرت.' : 'Action failed; you may not be authorized for this stage or the state may have changed.')
    else await load()
    setSending(false)
  }

  return <section className="admin-section request-messages" aria-label={isAr ? 'مراسلات الطلب' : 'Request messages'}>
    <div className="request-toolbar">
      <h3>{isAr ? 'المراسلات الرسمية' : 'Official messages'}</h3>
      <span className="state waiting">{adminMode ? (isAr ? 'مسار اعتماد الردود' : 'Reply approval workflow') : (isAr ? 'رسائل الطلب' : 'Request thread')}</span>
    </div>
    {loading ? <p className="form-footnote">{isAr ? 'جارٍ تحميل الرسائل…' : 'Loading messages…'}</p> : <>
      {messages.length ? <div className="request-list">{messages.map(message => {
        const mine = message.sender_user_id === userId
        return <article className="request-item" key={message.id}>
          <div className="request-row">
            <strong>{mine ? (isAr ? 'أنت' : 'You') : (isAr ? 'العميل' : 'Client')}</strong>
            <small>{new Date(message.created_at).toLocaleString(isAr ? 'ar-EG' : 'en-GB')}</small>
          </div>
          <p>{message.body_text}</p>
          {message.translated_text && <p className="form-footnote">{message.translated_text}</p>}
        </article>
      })}</div> : <p className="form-footnote">{isAr ? 'لا توجد رسائل واردة بعد.' : 'No inbound messages yet.'}</p>}
      {replies.length > 0 && <div className="request-list">{replies.filter(reply => adminMode || reply.status === 'sent').map(reply => <article className="request-item" key={reply.id}>
        <div className="request-row">
          <strong>{isAr ? 'رد منصة EGID' : 'EGID official reply'}</strong>
          <span className="state waiting">{statusLabel(reply.status, isAr)}</span>
        </div>
        <p>{reply.body_text}</p>
        {adminMode && reply.rejection_reason && <p className="form-footnote">{isAr ? 'سبب الرفض: ' : 'Rejection reason: '}{reply.rejection_reason}</p>}
        <div className="request-row">
          <small>{new Date(reply.created_at).toLocaleString(isAr ? 'ar-EG' : 'en-GB')}</small>
          {adminMode && <div className="request-toolbar">
            {reply.status === 'draft' && reply.author_user_id === userId && <button type="button" disabled={sending} onClick={() => startEditing(reply)}>{isAr ? 'تعديل المسودة' : 'Edit draft'}</button>}
            {reply.status === 'draft' && reply.author_user_id === userId && <button type="button" className="primary" disabled={sending} onClick={() => void transitionReply(reply.id, 'submit')}>{isAr ? 'إرسال للمراجعة' : 'Submit for review'}</button>}
            {reply.status === 'pending_review' && reply.author_user_id !== userId && <button type="button" className="primary" disabled={sending} onClick={() => void transitionReply(reply.id, 'review')}>{isAr ? 'اعتماد المراجعة' : 'Mark reviewed'}</button>}
            {reply.status === 'reviewed' && reply.author_user_id !== userId && reply.reviewer_user_id !== userId && <button type="button" className="primary" disabled={sending} onClick={() => void transitionReply(reply.id, 'approve')}>{isAr ? 'اعتماد الرد' : 'Approve reply'}</button>}
            {(reply.status === 'pending_review' || reply.status === 'reviewed') && reply.author_user_id !== userId && reply.reviewer_user_id !== userId && <button type="button" disabled={sending} onClick={() => void transitionReply(reply.id, 'reject', isAr ? 'يتطلب الرد تعديلاً قبل الاعتماد.' : 'Revision required before approval.')}>{isAr ? 'رفض مع توضيح' : 'Reject with reason'}</button>}
            {reply.status === 'approved' && reply.approver_user_id === userId && <button type="button" className="primary" disabled={sending} onClick={() => void transitionReply(reply.id, 'send')}>{isAr ? 'إرسال للعميل' : 'Send to client'}</button>}
            {reply.status === 'draft' && reply.author_user_id === userId && <button type="button" disabled={sending} onClick={() => void transitionReply(reply.id, 'withdraw')}>{isAr ? 'سحب المسودة' : 'Withdraw draft'}</button>}
          </div>}
        </div>
      </article>)}</div>}
    </>}
    {error && <p className="form-message" role="alert">{error}</p>}
    <form className="request-toolbar" onSubmit={adminMode ? createDraft : sendClientMessage}>
      <textarea
        value={draft}
        onChange={event => setDraft(event.target.value)}
        maxLength={5000}
        rows={3}
        placeholder={adminMode ? (isAr ? 'اكتب مسودة الرد الرسمي…' : 'Write an official reply draft…') : (isAr ? 'اكتب استفسارك أو ملاحظتك…' : 'Write your question or note…')}
        aria-label={isAr ? 'نص الرسالة' : 'Message text'}
        required
      />
      <button className="primary" type="submit" disabled={sending || !draft.trim()}>
        {sending ? (isAr ? 'جارٍ الحفظ…' : 'Saving…') : (adminMode ? (editingReplyId ? (isAr ? 'تحديث المسودة' : 'Update draft') : (isAr ? 'حفظ مسودة الرد' : 'Save reply draft')) : (isAr ? 'إرسال الرسالة' : 'Send message'))}
      </button>
      {adminMode && editingReplyId && <button type="button" disabled={sending} onClick={cancelEditing}>{isAr ? 'إلغاء التعديل' : 'Cancel edit'}</button>}
    </form>
    <p className="form-footnote">{isAr ? 'رسائل العميل نصية فقط. لا يمكن إرفاق صور أو ملفات. لا يظهر رد المنصة للعميل إلا بعد المراجعة والاعتماد والإرسال.' : 'Client messages are text-only. No images or files can be attached. Official replies appear to clients only after review, approval and sending.'}</p>
  </section>
}
