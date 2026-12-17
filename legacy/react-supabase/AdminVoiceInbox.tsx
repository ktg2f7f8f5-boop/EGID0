import { useEffect, useState } from 'react'
import { supabase } from './supabase'

type VoiceRecord = {
  id: string
  service_request_id: string | null
  sender_user_id: string
  storage_object_path: string
  mime_type: string
  duration_seconds: number | null
  created_at: string
}

type Transcript = {
  voice_record_id: string
  transcript_text: string
  detected_language: 'ar' | 'en' | 'unknown'
  translated_text: string | null
  review_status: string
}

export default function AdminVoiceInbox({ lang }: { lang: 'ar' | 'en' }) {
  const ar = lang === 'ar'
  const [records, setRecords] = useState<VoiceRecord[]>([])
  const [transcripts, setTranscripts] = useState<Transcript[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [audioUrl, setAudioUrl] = useState('')
  const [transcriptText, setTranscriptText] = useState('')
  const [translatedText, setTranslatedText] = useState('')
  const [detectedLanguage, setDetectedLanguage] = useState<'ar' | 'en' | 'unknown'>('unknown')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    let live = true
    async function load() {
      if (!supabase) { setLoading(false); return }
      const { data, error } = await supabase.from('voice_records')
        .select('id,service_request_id,sender_user_id,storage_object_path,mime_type,duration_seconds,created_at')
        .order('created_at', { ascending: false }).limit(100)
      if (!live) return
      if (error) { setMessage(ar ? 'تعذر تحميل سجل التسجيلات الصوتية.' : 'Could not load the voice inbox.'); setLoading(false); return }
      const rows = (data || []) as VoiceRecord[]
      setRecords(rows)
      if (rows.length) {
        const { data: transcriptRows, error: transcriptError } = await supabase.from('transcriptions')
          .select('voice_record_id,transcript_text,detected_language,translated_text,review_status')
          .in('voice_record_id', rows.map(row => row.id))
        if (!live) return
        if (!transcriptError && transcriptRows) setTranscripts(transcriptRows as Transcript[])
      }
      setLoading(false)
    }
    void load()
    return () => { live = false }
  }, [ar])

  async function openRecord(record: VoiceRecord) {
    if (!supabase) return
    setMessage('')
    setSelectedId(record.id)
    const existing = transcripts.find(item => item.voice_record_id === record.id)
    setTranscriptText(existing?.transcript_text || '')
    setTranslatedText(existing?.translated_text || '')
    setDetectedLanguage(existing?.detected_language || 'unknown')
    const { data, error } = await supabase.storage.from('egid-voice-evidence')
      .createSignedUrl(record.storage_object_path, 60)
    if (error || !data?.signedUrl) {
      setAudioUrl('')
      setMessage(ar ? 'تعذر فتح التسجيل الخاص. تحقق من صلاحية الإدارة.' : 'Could not open the private recording. Check admin access.')
      return
    }
    setAudioUrl(data.signedUrl)
  }

  async function saveTranscript() {
    if (!supabase || !selectedId || !transcriptText.trim()) return
    setBusy(true)
    setMessage('')
    const payload = {
      voice_record_id: selectedId,
      transcript_text: transcriptText.trim(),
      detected_language: detectedLanguage,
      translated_text: translatedText.trim() || null,
      review_status: 'reviewed',
    }
    const { data, error } = await supabase.from('transcriptions')
      .upsert(payload, { onConflict: 'voice_record_id' })
      .select('voice_record_id,transcript_text,detected_language,translated_text,review_status')
      .single()
    if (error) {
      setMessage(ar ? 'تعذر حفظ النص. تأكد من صلاحية الإدارة.' : 'Could not save the transcript. Verify admin permission.')
    } else if (data) {
      setTranscripts(current => [...current.filter(item => item.voice_record_id !== selectedId), data as Transcript])
      setMessage(ar ? 'تم حفظ النص بعد المراجعة، مع الاحتفاظ بالتسجيل الأصلي.' : 'Reviewed transcript saved; the original recording remains preserved.')
    }
    setBusy(false)
  }

  return <section className="admin-section voice-inbox">
    <h2>{ar ? 'صندوق التسجيلات الصوتية' : 'Voice recordings inbox'}</h2>
    <p className="form-footnote">{ar ? 'التسجيلات خاصة. يفتح التشغيل برابط مؤقت لمدة دقيقة. التفريغ هنا يدوي ومراجع؛ لم يتم ربط مزود تحويل خارجي بعد.' : 'Recordings are private. Playback uses a one-minute signed URL. Transcription here is manual and reviewed; no external transcription provider is connected yet.'}</p>
    {loading ? <p className="empty-state">{ar ? 'جارٍ تحميل التسجيلات…' : 'Loading recordings…'}</p> : !records.length ? <p className="empty-state">{ar ? 'لا توجد تسجيلات صوتية بعد.' : 'No voice recordings yet.'}</p> : <div className="voice-inbox-list">
      {records.map(record => {
        const transcript = transcripts.find(item => item.voice_record_id === record.id)
        return <article className="voice-inbox-row" key={record.id}>
          <div className="voice-inbox-meta">
            <strong>{ar ? 'طلب خدمة' : 'Service request'} · {record.service_request_id?.slice(0, 8) || '—'}</strong>
            <small>{new Date(record.created_at).toLocaleString(ar ? 'ar-EG' : 'en-US')} · {record.duration_seconds || '—'} {ar ? 'ثانية' : 'sec'} · {record.mime_type}</small>
            <span className={`state ${transcript?.review_status === 'reviewed' ? 'good' : 'waiting'}`}>{transcript?.review_status === 'reviewed' ? (ar ? 'تمت مراجعة النص واعتماده' : 'Transcript reviewed and approved') : transcript ? (ar ? 'تفريغ آلي — بانتظار مراجعة الإدارة' : 'Machine transcript — awaiting admin review') : (ar ? 'بانتظار التفريغ' : 'Awaiting transcription')}</span>
          </div>
          <button type="button" className="outline-button" onClick={() => void openRecord(record)}>{ar ? 'فتح التسجيل والمراجعة' : 'Open and review'}</button>
        </article>
      })}
    </div>}
    {selectedId && <div className="voice-review-panel">
      {audioUrl && <audio className="voice-preview" controls src={audioUrl} />}
      <label>{ar ? 'النص المفرغ — مسودة للمراجعة والاعتماد' : 'Transcript draft — review before approval'}<textarea rows={4} maxLength={12000} value={transcriptText} onChange={event => setTranscriptText(event.target.value)} /></label>
      <label>{ar ? 'الترجمة المعتمدة (اختياري)' : 'Approved translation (optional)'}<textarea rows={3} maxLength={12000} value={translatedText} onChange={event => setTranslatedText(event.target.value)} /></label>
      <label>{ar ? 'لغة التسجيل' : 'Detected language'}<select value={detectedLanguage} onChange={event => setDetectedLanguage(event.target.value as 'ar' | 'en' | 'unknown')}><option value="unknown">{ar ? 'غير محددة' : 'Unknown'}</option><option value="ar">العربية / Arabic</option><option value="en">English</option></select></label>
      <button type="button" className="primary" onClick={() => void saveTranscript()} disabled={busy || !transcriptText.trim()}>{busy ? (ar ? 'جارٍ الحفظ…' : 'Saving…') : (ar ? 'حفظ النص بعد المراجعة' : 'Save reviewed transcript')}</button>
    </div>}
    {message && <p className="voice-note-message" role="status">{message}</p>}
  </section>
}
