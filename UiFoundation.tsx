import { useEffect, useMemo, useState } from 'react'

type Lang = 'ar' | 'en'
type Props = { lang: Lang; onLanguageChange: (lang: Lang) => void }
type Panel = 'dictionary' | 'contact' | 'navigation' | null
type NavigationPrefs = { compact: boolean; rememberLastPage: boolean; reduceMotion: boolean; showLabels: boolean }
const DEFAULT_PREFS: NavigationPrefs = { compact: false, rememberLastPage: true, reduceMotion: false, showLabels: true }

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
function readPrefs(): NavigationPrefs {
  try {
    const raw = JSON.parse(window.localStorage.getItem('egid0-navigation-prefs') || 'null')
    return { ...DEFAULT_PREFS, ...(raw && typeof raw === 'object' ? raw : {}) }
  } catch { return DEFAULT_PREFS }
}

export default function UiFoundation({lang,onLanguageChange}:Props) {
  const ar = lang === 'ar'
  const [theme,setTheme] = useState<'light'|'dark'>(() => {
    try { return window.localStorage.getItem('egid0-theme') === 'dark' ? 'dark' : 'light' } catch { return 'light' }
  })
  const [panel,setPanel] = useState<Panel>(null)
  const [term,setTerm] = useState('')
  const [prefs,setPrefs] = useState<NavigationPrefs>(readPrefs)
  const filtered = useMemo(() => glossary.filter(([en,arTerm]) => (en+' '+arTerm).toLowerCase().includes(term.toLowerCase())),[term])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.style.colorScheme = theme
    try { window.localStorage.setItem('egid0-theme',theme) } catch { /* storage unavailable */ }
  },[theme])
  useEffect(() => {
    document.documentElement.dataset.navCompact = String(prefs.compact)
    document.documentElement.dataset.navLabels = String(prefs.showLabels)
    document.documentElement.dataset.reduceMotion = String(prefs.reduceMotion)
    try { window.localStorage.setItem('egid0-navigation-prefs',JSON.stringify(prefs)) } catch { /* storage unavailable */ }
  },[prefs])
  useEffect(() => {
    const onKey = (event:KeyboardEvent) => { if(event.key === 'Escape') setPanel(null) }
    window.addEventListener('keydown',onKey)
    return () => window.removeEventListener('keydown',onKey)
  },[])
  const activeContacts = contacts.filter(item => Boolean(item.href))
  const togglePref = (key:keyof NavigationPrefs) => setPrefs(current => ({...current,[key]:!current[key]}))
  const panelTitle = panel==='dictionary' ? (ar?'قاموس EGID الصناعي':'EGID industrial glossary') : panel==='contact' ? (ar?'قنوات التواصل الرسمية':'Official contact channels') : (ar?'إعدادات التنقل':'Navigation settings')
  return <div className="egid-ui-foundation" dir={ar?'rtl':'ltr'}>
    {panel && <div className="egid-ui-panel" role="dialog" aria-modal="false" aria-label={panelTitle}>
      <div className="egid-ui-panel-head"><strong>{panelTitle}</strong><button type="button" onClick={()=>setPanel(null)} aria-label={ar?'إغلاق':'Close'}>×</button></div>
      {panel==='dictionary' ? <>
        <input className="egid-ui-search" value={term} onChange={e=>setTerm(e.target.value)} placeholder={ar?'ابحث بالعربية أو الإنجليزية…':'Search Arabic or English…'} />
        <div className="egid-ui-glossary">{filtered.map(([en,arTerm])=><div className="egid-ui-term" key={en}><b>{ar?arTerm:en}</b><span>{ar?en:arTerm}</span></div>)}{!filtered.length&&<p>{ar?'لا توجد نتائج':'No matching terms'}</p>}</div>
      </> : panel==='contact' ? <>
        {activeContacts.length ? <div className="egid-ui-contacts">{activeContacts.map(item=><a key={item.key} href={item.href} target={item.key==='email'?undefined:'_blank'} rel={item.key==='email'?undefined:'noopener noreferrer'}><span>{item.icon}</span>{ar?item.labelAr:item.labelEn} ↗</a>)}</div> : <div className="egid-ui-unconfigured">{ar?'لم تُعتمد حسابات التواصل أو بيانات الاتصال العامة بعد. ستظهر هنا تلقائيًا بعد إضافتها إلى إعدادات النشر.':'Public contact channels have not been approved or configured yet. They will appear here once added to the deployment settings.'}</div>}
        <small className="egid-ui-note">{ar?'لا تعرض الواجهة أرقامًا أو حسابات افتراضية.':'No placeholder phone numbers or unverified social accounts are shown.'}</small>
      </> : <div className="egid-ui-preferences">
        <p>{ar?'خصص طريقة عرض القوائم والتنقل. تُحفظ التفضيلات على هذا الجهاز فقط.':'Adjust navigation presentation. Preferences are saved on this device only.'}</p>
        <label><span><b>{ar?'قوائم مختصرة':'Compact navigation'}</b><small>{ar?'تقليل المسافات وحجم عناصر القائمة':'Reduce menu spacing and item height'}</small></span><input type="checkbox" checked={prefs.compact} onChange={()=>togglePref('compact')} /></label>
        <label><span><b>{ar?'إظهار أسماء الأقسام':'Show section labels'}</b><small>{ar?'إبقاء أسماء الأقسام بجانب الرموز':'Keep text labels beside navigation icons'}</small></span><input type="checkbox" checked={prefs.showLabels} onChange={()=>togglePref('showLabels')} /></label>
        <label><span><b>{ar?'تذكر آخر صفحة':'Remember last page'}</b><small>{ar?'العودة لآخر قسم عند فتح البوابة':'Restore the last visited section'}</small></span><input type="checkbox" checked={prefs.rememberLastPage} onChange={()=>togglePref('rememberLastPage')} /></label>
        <label><span><b>{ar?'تقليل الحركة':'Reduce motion'}</b><small>{ar?'إيقاف الانتقالات غير الضرورية':'Limit non-essential transitions'}</small></span><input type="checkbox" checked={prefs.reduceMotion} onChange={()=>togglePref('reduceMotion')} /></label>
        <button className="egid-ui-reset" type="button" onClick={()=>setPrefs(DEFAULT_PREFS)}>{ar?'استعادة الإعدادات الافتراضية':'Restore defaults'}</button>
      </div>}
    </div>}
    <nav className="egid-ui-dock" aria-label={ar?'أدوات الواجهة':'Interface tools'}>
      <button type="button" className="egid-ui-action" onClick={()=>setTheme(theme==='dark'?'light':'dark')} aria-label={ar?(theme==='dark'?'تفعيل الوضع الفاتح':'تفعيل الوضع الداكن'):(theme==='dark'?'Switch to light mode':'Switch to dark mode')} title={ar?(theme==='dark'?'الوضع الفاتح':'الوضع الداكن'):(theme==='dark'?'Light mode':'Dark mode')}>{theme==='dark'?'☀':'◐'}<span>{ar?(theme==='dark'?'فاتح':'داكن'):(theme==='dark'?'Light':'Dark')}</span></button>
      <button type="button" className="egid-ui-action" onClick={()=>onLanguageChange(ar?'en':'ar')} aria-label={ar?'التبديل إلى الإنجليزية':'Switch to Arabic'} title={ar?'English':'العربية'}>文<span>{ar?'EN':'عربي'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='dictionary'?'is-active':'')} onClick={()=>setPanel(panel==='dictionary'?null:'dictionary')} aria-expanded={panel==='dictionary'}>⌕<span>{ar?'القاموس':'Glossary'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='navigation'?'is-active':'')} onClick={()=>setPanel(panel==='navigation'?null:'navigation')} aria-expanded={panel==='navigation'}>☷<span>{ar?'التنقل':'Navigation'}</span></button>
      <button type="button" className={'egid-ui-action '+(panel==='contact'?'is-active':'')} onClick={()=>setPanel(panel==='contact'?null:'contact')} aria-expanded={panel==='contact'}>✉<span>{ar?'تواصل':'Contact'}</span></button>
    </nav>
  </div>
}
