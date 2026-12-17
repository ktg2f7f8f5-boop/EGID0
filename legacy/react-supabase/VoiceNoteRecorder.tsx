import { useEffect, useRef, useState } from 'react'
import { supabase } from './supabase'

type VoiceNoteRecorderProps = {
  requestId: string
  userId: string
  lang: 'ar' | 'en'
}

const BUCKET = 'egid-voice-evidence'
const MAX_BYTES = 25 * 1024 * 1024
const MAX_SECONDS = 900
const ALLOWED_TYPES = ['audio/webm', 'audio/ogg', 'audio/mpeg', 'audio/mp4', 'audio/wav', 'audio/aac']

export default function VoiceNoteRecorder({ requestId, userId, lang }: VoiceNoteRecorderProps) {
  const ar = lang === 'ar'
  const recorderRef = useRef<MediaRecorder | null>(null)
  const previewUrlRef = useRef('')
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<BlobPart[]>([])
  const startedAtRef = useRef(0)
  const limitTimerRef = useRef<number | null>(null)
  const [consent, setConsent] = useState(false)
  const [recording, setRecording] = useState(false)
  const [busy, setBusy] = useState(false)
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null)
  const [duration, setDuration] = useState(0)
  const [previewUrl, setPreviewUrl] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => () => {
    if (limitTimerRef.current !== null) window.clearTimeout(limitTimerRef.current)
    const recorder = recorderRef.current
    if (recorder?.state === 'recording') {
      // Prevent the unmount cleanup from firing state updates through onstop.
      recorder.ondataavailable = null
      recorder.onstop = null
      recorder.stop()
    }
    streamRef.current?.getTracks().forEach(track => track.stop())
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current)
  }, [])

  async function startRecording() {
    setMessage('')
    if (!consent) {
      setMessage(ar ? 'يرجى قراءة إشعار الخصوصية والموافقة قبل التسجيل.' : 'Please review and accept the privacy notice before recording.')
      return
    }
    setRecordedBlob(null)
    if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current)
    previewUrlRef.current = ''
    setPreviewUrl('')
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setMessage(ar ? 'هذا المتصفح لا يدعم التسجيل الصوتي هنا.' : 'Audio recording is not supported by this browser.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const candidates = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/webm']
      const preferred = candidates.find(type => MediaRecorder.isTypeSupported(type))
      const recorder = preferred ? new MediaRecorder(stream, { mimeType: preferred }) : new MediaRecorder(stream)
      chunksRef.current = []
      startedAtRef.current = Date.now()
      recorder.ondataavailable = event => {
        if (event.data.size > 0) chunksRef.current.push(event.data)
      }
      recorder.onstop = () => {
        const elapsed = Math.max(1, Math.ceil((Date.now() - startedAtRef.current) / 1000))
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        setDuration(Math.min(elapsed, MAX_SECONDS))
        setRecordedBlob(blob)
        const url = URL.createObjectURL(blob)
        previewUrlRef.current = url
        setPreviewUrl(url)
        setRecording(false)
        stream.getTracks().forEach(track => track.stop())
        streamRef.current = null
        if (limitTimerRef.current !== null) window.clearTimeout(limitTimerRef.current)
        limitTimerRef.current = null
      }
      recorderRef.current = recorder
      recorder.start(1000)
      setRecording(true)
      limitTimerRef.current = window.setTimeout(() => {
        if (recorder.state === 'recording') recorder.stop()
      }, MAX_SECONDS * 1000)
    } catch {
      streamRef.current?.getTracks().forEach(track => track.stop())
      streamRef.current = null
      setMessage(ar ? 'تعذر تشغيل الميكروفون. راجع إذن المتصفح وحاول مجددًا.' : 'Microphone access failed. Check browser permission and try again.')
    }
  }

  function stopRecording() {
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop()
  }

  async function uploadRecording() {
    if (!supabase || !recordedBlob) return
    const mimeType = (recordedBlob.type || 'audio/webm').split(';')[0].toLowerCase()
    if (!ALLOWED_TYPES.includes(mimeType)) {
      setMessage(ar ? 'صيغة التسجيل غير مدعومة. أعد التسجيل بصيغة صوتية متوافقة.' : 'Unsupported audio format. Please record again in a supported format.')
      return
    }
    if (recordedBlob.size < 1 || recordedBlob.size > MAX_BYTES || duration < 1 || duration > MAX_SECONDS) {
      setMessage(ar ? 'حجم التسجيل أو مدته خارج الحدود المسموح بها.' : 'Recording size or duration is outside the allowed limits.')
      return
    }
    setBusy(true)
    setMessage('')
    const extension = mimeType === 'audio/mp4' ? 'm4a' : mimeType === 'audio/mpeg' ? 'mp3' : mimeType === 'audio/ogg' ? 'ogg' : mimeType === 'audio/wav' ? 'wav' : mimeType === 'audio/aac' ? 'aac' : 'webm'
    const objectPath = userId + '/' + crypto.randomUUID() + '.' + extension
    try {
      const { error: uploadError } = await supabase.storage.from(BUCKET).upload(objectPath, recordedBlob, {
        contentType: mimeType,
        cacheControl: '3600',
        upsert: false,
      })
      if (uploadError) throw uploadError
      const { error: rowError } = await supabase.from('voice_records').insert({
        service_request_id: requestId,
        sender_user_id: userId,
        storage_object_path: objectPath,
        mime_type: mimeType,
        duration_seconds: duration,
        file_size_bytes: recordedBlob.size,
      })
      if (rowError) {
        await supabase.storage.from(BUCKET).remove([objectPath])
        throw rowError
      }
      setRecordedBlob(null)
      if (previewUrlRef.current) URL.revokeObjectURL(previewUrlRef.current)
      previewUrlRef.current = ''
      setPreviewUrl('')
      setConsent(false)
      setMessage(ar ? 'تم حفظ التسجيل في القناة الصوتية الخاصة وإرفاقه بطلبك.' : 'Your recording was saved in the private voice channel and linked to this request.')
    } catch {
      setMessage(ar ? 'تعذر حفظ التسجيل. لم يتم إرسال التسجيل إلى خدمة تفريغ خارجية.' : 'Could not save the recording. It was not sent to any external transcription service.')
    } finally {
      setBusy(false)
    }
  }

  return <div className="voice-note">
    <p className="voice-privacy-notice">{ar ? 'إشعار الخصوصية: التسجيل اختياري، وسيُربط بطلبك ويُحفظ في مساحة صوتية خاصة. يمكن للمستخدم صاحب الطلب والإدارة المخولة فقط الوصول إليه. لا نرسل التسجيل إلى مزود تفريغ خارجي في هذه المرحلة. تجنب ذكر كلمات المرور أو البيانات شديدة الحساسية.' : 'Privacy notice: recording is optional, linked to your request, and stored in a private audio area. Access is limited to you and authorized administrators. The recording is not sent to an external transcription provider at this stage. Do not include passwords or highly sensitive information.'}</p>
    <label className="voice-consent"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} disabled={recording || busy} />{ar ? 'أوافق على تسجيل الملاحظة الصوتية وحفظها لمعالجة هذا الطلب.' : 'I consent to recording and storing this voice note to process this request.'}</label>
    <div className="voice-note-actions">
      {!recording
        ? <button type="button" className="outline-button" onClick={startRecording} disabled={busy || !consent}>{ar ? 'إضافة ملاحظة صوتية' : 'Add voice note'}</button>
        : <button type="button" className="outline-button" onClick={stopRecording}>{ar ? 'إيقاف التسجيل' : 'Stop recording'}</button>}
      {recording && <span className="state waiting">{ar ? 'جارٍ التسجيل…' : 'Recording…'}</span>}
      {recordedBlob && !recording && <button type="button" className="primary" onClick={uploadRecording} disabled={busy}>{busy ? (ar ? 'جارٍ الحفظ…' : 'Saving…') : (ar ? 'حفظ وإرسال التسجيل' : 'Save and submit recording')}</button>}
    </div>
    {previewUrl && <audio className="voice-preview" controls src={previewUrl} />}
    <small className="form-footnote">{ar ? 'صوت فقط • حتى 15 دقيقة و25 ميجابايت • التسجيل خاص ولا يظهر للعامة.' : 'Audio only • up to 15 minutes and 25 MB • private recording, never public.'}</small>
    {message && <p className="voice-note-message" role="status">{message}</p>}
  </div>
}
