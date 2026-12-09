import { useEffect, useMemo, useState } from 'react'

type Lang = 'ar' | 'en'
type DictionaryRow = {
  term_ar?: string; term_en?: string; definition_ar?: string; definition_en?: string; domain?: string
}
type Props = { lang: Lang; onLanguageChange: (lang: Lang) => void; dictionaryRows?: DictionaryRow[] }

const glossary = [
  ['Industrial brokerage','الوساطة الصناعية'],['Industrial asset','أصل صناعي'],['Due diligence','الفحص النافي للجهالة'],
  ['Letter of intent','خطاب النوايا'],['Mandate','تفويض الوساطة'],['Site inspection','معاينة الموقع'],
  ['Licensing & approvals','التراخيص والموافقات'],['Feasibility study','دراسة الجدوى'],['Project lifecycle','دورة حياة المشروع'],
  ['Third-party manufacturing','التصنيع لدى الغير'],['Commission','العمولة'],['Unified project file','ملف المشروع الموحد'],
  ['Civil defense','الحماية المدنية'],['Industrial utilities','المرافق الصناعية'],['Verification status','حالة التحقق'],
  ['Built-up area','المساحة المبنية'],['Land area','مساحة الأرض'],['Power capacity','القدرة الكهربائية'],
  ['Industrial zone','المنطقة الصناعية'],['Factory license','رخصة التشغيل'],['Environmental approval','الموافقة البيئية'],
  ['Supply chain','سلسلة الإمداد'],['Procurement','المشتريات والتوريد'],['Production line','خط الإنتاج'],
  ['Quality assurance','ضمان الجودة'],['Occupancy permit','تصريح الإشغال'],['Non-exclusive mandate','تفويض غير حصري'],
  ['Service-level agreement','اتفاقية مستوى الخدمة'],['Working capital','رأس المال العامل'],['Return on investment','العائد على الاستثمار'],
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
const THEME_KEY = 'egid0-theme'
function initialTheme(): 'light'|'dark' {
  try {
    const saved = window.localStorage.getItem(THEME_KEY)
    if (saved === 'light' || saved === 'dark') return saved
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  } catch { return 'light' }
}

export default function UiFoundation({lang,onLanguageChange,dictionaryRows=[]}:Props) {
  const ar = lang === 'ar'
  const [theme,setTheme] = useState<'light'|'dark'>(initialTheme)
  const [panel,setPanel] = useState<'dictionary'|'contact'|null>(null)
  const [term,setTerm] = useState('')
  const localTerms = useMemo(() => glossary.map(([en,arTerm])=>({en,ar:arTerm,definitionEn:'',definitionAr:'',domain:''})),[])
  const terms = useMemo(() => dictionaryRows.length
    ? dictionaryRows.map(row=>({en:row.term_en||'',ar:row.term_ar||'',definitionEn:row.definition_en||'',definitionAr:row.definition_ar||'',domain:row.domain||''}))
    : localTerms,[dictionaryRows,localTerms])
  const filtered = useMemo(() => terms.filter(row => (row.en+' '+row.ar+' '+row.definitionEn+' '+row.definitionAr+' '+row.domain).toLowerCase().includes(term.trim().toLowerCase())),[terms,term])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.style.colorScheme = theme
    try { window.localStorage.setItem(THEME_KEY,theme) } catch { /* storage unavailable */ }
  },[theme])
  useEffect(() => {
    const onKey = (event:KeyboardEvent) => { if(event.key === 'Escape') setPanel(null) }
    const onStorage = (event:StorageEvent) => {
      if(event.key===THEME_KEY && (event.newValue==='light'||event.newValue==='dark')) setTheme(event.newValue)
    }
    window.addEventListener('keydown',onKey)
    window.addEventListener('storage',onStorage)
    return () => { window.removeEventListener('keydown',onKey); window.removeEventListener('storage',onStorage) }
  },[])
  const activeContacts = contacts.filter(item => Boolean(item.href))
  return <div className="egid-ui-foundation" dir={ar?'rtl':'ltr'}>
    {panel && <div id={panel==='dictionary'?'egid-glossary-panel':undefined} className="egid-ui-panel" role="dialog" aria-modal="false" aria-label={panel==='dictionary'?(ar?'قاموس المصطلحات':'Terminology dictionary'):(ar?'قنوات التواصل':'Contact channels')}>
      <div className="egid-ui-panel-head"><strong>{panel==='dictionary'?(ar?'قاموس EGID الصناعي':'EGID industrial glossary'):(ar?'قنوات التواصل الرسمية':'Official contact channels')}</strong><button type="button" onClick={()=>setPanel(null)} aria-label={ar?'إغلاق':'Close'}>×</button></div>
      {panel==='dictionary' ? <>
        <input className="egid-ui-search" value={term} onChange={e=>setTerm(e.target.value)} placeholder={ar?'ابحث بالعربية أو الإنجليزية…':'Search Arabic or English…'} aria-label={ar?'البحث في القاموس':'Search glossary'} />
        <div className="egid-ui-glossary" aria-live="polite">{filtered.map((row,i)=><div className="egid-ui-term" key={row.en+'-'+i}><div><b>{ar?row.ar:row.en}</b>{(ar?row.definitionAr:row.definitionEn)&&<small>{ar?row.definitionAr:row.definitionEn}</small>}</div><span>{ar?row.en:row.ar}</span></div>)}{!filtered.length&&<p className="egid-ui-empty">{ar?'لا توجد نتائج مطابقة':'No matching terms'}</p>}</div>
        <small className="egid-ui-note">{dictionaryRows.length ? (ar?'مصطلحات القاموس المعتمدة من المنصة.':'Terms loaded from the platform dictionary.') : (ar?'قاموس تأسيسي مبدئي؛ ستظهر المصطلحات المعتمدة عند تحميلها.':'Starter glossary; approved platform terms appear when loaded.')}</small>
      </> : <>
        {activeContacts.length ? <div className="egid-ui-contacts">{activeContacts.map(item=><a key={item.key} href={item.href} target={item.key==='email'?undefined:'_blank'} rel={item.key==='email'?undefined:'noopener noreferrer'}><span>{item.icon}</span>{ar?item.labelAr:item.labelEn} ↗</a>)}</div> : <div className="egid-ui-unconfigured">{ar?'لم تُعتمد حسابات التواصل أو بيانات الاتصال العامة بعد. ستظهر هنا تلقائيًا بعد إضافتها إلى إعدادات النشر.':'Public contact channels have not been approved or configured yet. They will appear here once added to the deployment settings.'}</div>}
        <small className="egid-ui-note">{ar?'لا تعرض الواجهة أرقامًا أو حسابات افتراضية.':'No placeholder phone numbers or unverified social accounts are shown.'}</small>
      </>}
    </div>}
    <nav className="egid-ui-dock" aria-label={ar?'أدوات الواجهة':'Interface tools'}>
      <button type="button" className="egid-ui-action" onClick={()=>setTheme(theme==='dark'?'light':'dark')} aria-label={ar?(theme==='dark'?'تفعيل الوضع الفاتح':'تفعيل الوضع الداكن'):(theme==='dark'?'Switch to light mode':'Switch to dark mode')} title={ar?(theme==='dark'?'الوضع الفاتح':'الوضع الداكن'):(theme==='dark'?'Light mode':'Dark mode')} aria-pressed={theme==='dark'}>{theme==='dark'?'☀':'◐'}<span>{ar?(theme==='dark'?'فاتح':'داكن'):(theme==='dark'?'Light':'Dark')}</span></button>
      <button type="button" className="egid-ui-action" onClick={()=>onLanguageChange(ar?'en':'ar')} aria-label={ar?'التبديل إلى الإنجليزية':'Switch to Arabic'} title={ar?'English':'العربية'}>文<span>{ar?'EN':'عربي'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='dictionary'?'is-active':'')} onClick={()=>setPanel(panel==='dictionary'?null:'dictionary')} aria-expanded={panel==='dictionary'} aria-controls="egid-glossary-panel">⌕<span>{ar?'القاموس':'Glossary'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='contact'?'is-active':'')} onClick={()=>setPanel(panel==='contact'?null:'contact')} aria-expanded={panel==='contact'}>✉<span>{ar?'تواصل':'Contact'}</span></button>
    </nav>
  </div>
}
