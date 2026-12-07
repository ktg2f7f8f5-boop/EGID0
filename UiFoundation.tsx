import { useEffect, useMemo, useState } from 'react'

type Lang = 'ar' | 'en'
type Props = { lang: Lang; onLanguageChange: (lang: Lang) => void }

const glossary = [
  ['Industrial brokerage','الوساطة الصناعية'],['Industrial asset','أصل صناعي'],['Due diligence','الفحص النافي للجهالة'],
  ['Letter of intent','خطاب النوايا'],['Mandate','تفويض الوساطة'],['Site inspection','معاينة الموقع'],
  ['Licensing & approvals','التراخيص والموافقات'],['Feasibility study','دراسة الجدوى'],['Project lifecycle','دورة حياة المشروع'],
  ['Third-party manufacturing','التصنيع لدى الغير'],['Commission','العمولة'],['Unified project file','ملف المشروع الموحد'],
  ['Civil defense','الحماية المدنية'],['Industrial utilities','المرافق الصناعية'],['Verification status','حالة التحقق'],
]
const env = import.meta.env as Record<string, string | undefined>
const contacts = [
  { key:'email', labelAr:'البريد الإلكتروني', labelEn:'Email', href:env.VITE_EGID_CONTACT_EMAIL ? 'mailto:'+env.VITE_EGID_CONTACT_EMAIL : '', icon:'✉' },
  { key:'whatsapp', labelAr:'واتساب الأعمال', labelEn:'Business WhatsApp', href:env.VITE_EGID_WHATSAPP_URL || '', icon:'◉' },
  { key:'linkedin', labelAr:'LinkedIn', labelEn:'LinkedIn', href:env.VITE_EGID_LINKEDIN_URL || '', icon:'in' },
  { key:'facebook', labelAr:'Facebook', labelEn:'Facebook', href:env.VITE_EGID_FACEBOOK_URL || '', icon:'f' },
  { key:'instagram', labelAr:'Instagram', labelEn:'Instagram', href:env.VITE_EGID_INSTAGRAM_URL || '', icon:'◎' },
  { key:'youtube', labelAr:'YouTube', labelEn:'YouTube', href:env.VITE_EGID_YOUTUBE_URL || '', icon:'▶' },
]

export default function UiFoundation({lang,onLanguageChange}:Props) {
  const ar = lang === 'ar'
  const [theme,setTheme] = useState<'light'|'dark'>(() => {
    try { return window.localStorage.getItem('egid0-theme') === 'dark' ? 'dark' : 'light' } catch { return 'light' }
  })
  const [panel,setPanel] = useState<'dictionary'|'contact'|null>(null)
  const [term,setTerm] = useState('')
  const filtered = useMemo(() => glossary.filter(([en,arTerm]) => (en+' '+arTerm).toLowerCase().includes(term.toLowerCase())),[term])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.style.colorScheme = theme
    try { window.localStorage.setItem('egid0-theme',theme) } catch { /* storage unavailable */ }
  },[theme])
  useEffect(() => {
    const onKey = (event:KeyboardEvent) => { if(event.key === 'Escape') setPanel(null) }
    window.addEventListener('keydown',onKey)
    return () => window.removeEventListener('keydown',onKey)
  },[])
  const activeContacts = contacts.filter(item => Boolean(item.href))
  return <div className="egid-ui-foundation" dir={ar?'rtl':'ltr'}>
    {panel && <div className="egid-ui-panel" role="dialog" aria-modal="false" aria-label={panel==='dictionary'?(ar?'قاموس المصطلحات':'Terminology dictionary'):(ar?'قنوات التواصل':'Contact channels')}>
      <div className="egid-ui-panel-head"><strong>{panel==='dictionary'?(ar?'قاموس EGID الصناعي':'EGID industrial glossary'):(ar?'قنوات التواصل الرسمية':'Official contact channels')}</strong><button type="button" onClick={()=>setPanel(null)} aria-label={ar?'إغلاق':'Close'}>×</button></div>
      {panel==='dictionary' ? <>
        <input className="egid-ui-search" value={term} onChange={e=>setTerm(e.target.value)} placeholder={ar?'ابحث بالعربية أو الإنجليزية…':'Search Arabic or English…'} />
        <div className="egid-ui-glossary">{filtered.map(([en,arTerm])=><div className="egid-ui-term" key={en}><b>{ar?arTerm:en}</b><span>{ar?en:arTerm}</span></div>)}{!filtered.length&&<p>{ar?'لا توجد نتائج':'No matching terms'}</p>}</div>
      </> : <>
        {activeContacts.length ? <div className="egid-ui-contacts">{activeContacts.map(item=><a key={item.key} href={item.href} target={item.key==='email'?undefined:'_blank'} rel={item.key==='email'?undefined:'noopener noreferrer'}><span>{item.icon}</span>{ar?item.labelAr:item.labelEn} ↗</a>)}</div> : <div className="egid-ui-unconfigured">{ar?'لم تُعتمد حسابات التواصل أو بيانات الاتصال العامة بعد. ستظهر هنا تلقائيًا بعد إضافتها إلى إعدادات النشر.':'Public contact channels have not been approved or configured yet. They will appear here once added to the deployment settings.'}</div>}
        <small className="egid-ui-note">{ar?'لا تعرض الواجهة أرقامًا أو حسابات افتراضية.':'No placeholder phone numbers or unverified social accounts are shown.'}</small>
      </>}
    </div>}
    <nav className="egid-ui-dock" aria-label={ar?'أدوات الواجهة':'Interface tools'}>
      <button type="button" className="egid-ui-action" onClick={()=>setTheme(theme==='dark'?'light':'dark')} aria-label={ar?(theme==='dark'?'تفعيل الوضع الفاتح':'تفعيل الوضع الداكن'):(theme==='dark'?'Switch to light mode':'Switch to dark mode')} title={ar?(theme==='dark'?'الوضع الفاتح':'الوضع الداكن'):(theme==='dark'?'Light mode':'Dark mode')}>{theme==='dark'?'☀':'◐'}<span>{ar?(theme==='dark'?'فاتح':'داكن'):(theme==='dark'?'Light':'Dark')}</span></button>
      <button type="button" className="egid-ui-action" onClick={()=>onLanguageChange(ar?'en':'ar')} aria-label={ar?'التبديل إلى الإنجليزية':'Switch to Arabic'} title={ar?'English':'العربية'}>文<span>{ar?'EN':'عربي'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='dictionary'?'is-active':'')} onClick={()=>setPanel(panel==='dictionary'?null:'dictionary')} aria-expanded={panel==='dictionary'}>⌕<span>{ar?'القاموس':'Glossary'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='contact'?'is-active':'')} onClick={()=>setPanel(panel==='contact'?null:'contact')} aria-expanded={panel==='contact'}>✉<span>{ar?'تواصل':'Contact'}</span></button>
    </nav>
  </div>
}
