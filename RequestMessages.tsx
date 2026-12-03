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

type Props = {
  requestId: string
  userId: string
  lang: Lang
  adminMode?: boolean
}

export default function RequestMessages({ requestId, userId, lang, adminMode = false }: Props) {
  const isAr = lang === 'ar'
  const [messages, setMessages] = useState<MessageRow[]>([])
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!supabase || !requestId || !userId) {
      setLoading(false)
      return
    }
    let live = true
    const load = async () => {
      const { data, error: queryError } = await supabase!
        .from('messages')
        .select('id,service_request_id,sender_user_id,body_text,source_language,translated_text,translated_language,created_at')
        .eq('service_request_id', requestId)
        .order('created_at', { ascending: true })
        .limit(100)
      if (!live) return
      if (queryError) setError(isAr ? 'تعذر تحميل المراسلات. تحقق من صلاحيات الطلب.' : 'Messages could not be loaded. Check request access.')
      else setMessages((data || []) as MessageRow[])
      setLoading(false)
    }
    void load()
    const channel = supabase.channel(`egid-messages-${requestId}`)
      .on('postgres_changes', {
        event: '*',
        schema: 'public',
        table: 'messages',
        filter: `service_request_id=eq.${requestId}`,
      }, () => { void load() })
      .subscribe()
    return () => {
      live = false
      void supabase?.removeChannel(channel)
    }
  }, [requestId, userId, isAr])

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = draft.trim()
    if (!supabase || !body || sending || body.length > 5000) return
    setSending(true)
    setError('')
    const { data, error: insertError } = await supabase
      .from('messages')
      .insert({
        service_request_id: requestId,
        sender_user_id: userId,
        body_text: body,
        source_language: isAr ? 'ar' : 'en',
      })
      .select('id,service_request_id,sender_user_id,body_text,source_language,translated_text,translated_language,created_at')
      .single()
    if (insertError) {
      setError(isAr ? 'لم يتم إرسال الرسالة. راجع صلاحيات المراسلة وحاول مجدداً.' : 'Message was not sent. Check messaging permissions and try again.')
    } else {
      setMessages(current => [...current, data as MessageRow])
      setDraft('')
    }
    setSending(false)
  }

  return <section className="admin-section request-messages" aria-label={isAr ? 'مراسلات الطلب' : 'Request messages'}>
    <div className="request-toolbar">
      <h3>{isAr ? 'المراسلات الرسمية' : 'Official messages'}</h3>
      <span className="state waiting">{adminMode ? (isAr ? 'رد الإدارة' : 'Management reply') : (isAr ? 'رسائل الطلب' : 'Request thread')}</span>
    </div>
    {loading ? <p className="form-footnote">{isAr ? 'جارٍ تحميل الرسائل…' : 'Loading messages…'}</p> :
      messages.length ? <div className="request-list">{messages.map(message => {
        const mine = message.sender_user_id === userId
        return <article className="request-item" key={message.id}>
          <div className="request-row">
            <strong>{adminMode ? (mine ? (isAr ? 'إدارة EGID' : 'EGID Management') : (isAr ? 'العميل' : 'Client')) : (mine ? (isAr ? 'أنت' : 'You') : (isAr ? 'إدارة EGID' : 'EGID Management'))}</strong>
            <small>{new Date(message.created_at).toLocaleString(isAr ? 'ar-EG' : 'en-GB')}</small>
          </div>
          <p>{message.body_text}</p>
          {message.translated_text && <p className="form-footnote">{message.translated_text}</p>}
        </article>
      })}</div> : <p className="form-footnote">{isAr ? 'لا توجد رسائل بعد.' : 'No messages yet.'}</p>}
    {error && <p className="form-message" role="alert">{error}</p>}
    <form className="request-toolbar" onSubmit={send}>
      <textarea
        value={draft}
        onChange={event => setDraft(event.target.value)}
        maxLength={5000}
        rows={3}
        placeholder={adminMode ? (isAr ? 'اكتب الرد الرسمي…' : 'Write an official reply…') : (isAr ? 'اكتب استفسارك أو ملاحظتك…' : 'Write your question or note…')}
        aria-label={isAr ? 'نص الرسالة' : 'Message text'}
        required
      />
      <button className="primary" type="submit" disabled={sending || !draft.trim()}>
        {sending ? (isAr ? 'جارٍ الإرسال…' : 'Sending…') : (adminMode ? (isAr ? 'إرسال الرد' : 'Send reply') : (isAr ? 'إرسال الرسالة' : 'Send message'))}
      </button>
    </form>
    <p className="form-footnote">{isAr ? 'مراسلات نصية فقط. لا يمكن إرفاق صور أو ملفات من هذه الواجهة.' : 'Text-only messaging. Images and files cannot be attached here.'}</p>
  </section>
}
