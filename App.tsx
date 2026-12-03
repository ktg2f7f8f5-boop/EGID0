import { useEffect, useMemo, useState, type ReactNode, type FormEvent } from 'react'
import { backendConfigured, supabase } from './supabase'
import { copy, demoProperties, experts, services, type Lang, type Property } from './data'

type Section = 'overview'|'experts'|'properties'|'services'|'requests'|'projects'|'bookings'|'dictionary'|'admin'
const nav: {id:Section; icon:string}[] = [
  {id:'overview',icon:'⌂'},{id:'experts',icon:'✦'},{id:'properties',icon:'▦'},{id:'services',icon:'◈'},
  {id:'requests',icon:'↗'},{id:'projects',icon:'▤'},{id:'bookings',icon:'◷'},{id:'dictionary',icon:'文'},{id:'admin',icon:'⚙'},
]

export default function App() {
  const [lang,setLang] = useState<Lang>('ar')
  const [section,setSection] = useState<Section>('overview')
  const [query,setQuery] = useState('')
  const [properties,setProperties] = useState<Property[]>(demoProperties)
  const [backendState,setBackendState] = useState<'demo'|'connected'|'error'>(backendConfigured?'connected':'demo')
  const [notice,setNotice] = useState('')
  const [session,setSession] = useState<any>(null)
  const [authOpen,setAuthOpen] = useState(false)
  const [authMode,setAuthMode] = useState<'signin'|'signup'>('signin')
  const [authName,setAuthName] = useState('')
  const [authEmail,setAuthEmail] = useState('')
  const [authPassword,setAuthPassword] = useState('')
  const [authMessage,setAuthMessage] = useState('')
  const [authBusy,setAuthBusy] = useState(false)
  const [continueAfterAuth,setContinueAfterAuth] = useState(false)
  const [requestOpen,setRequestOpen] = useState(false)
  const [serviceType,setServiceType] = useState('general')
  const [requestSubject,setRequestSubject] = useState('')
  const [requestDetails,setRequestDetails] = useState('')
  const [requestBusy,setRequestBusy] = useState(false)
  const [myRequests,setMyRequests] = useState<any[]>([])
  const t = copy[lang]
  const isAr = lang === 'ar'

  useEffect(() => {
    if (!supabase) return
    void supabase.auth.getSession().then(({data}) => setSession(data.session))
    const {data:{subscription}} = supabase.auth.onAuthStateChange((_event,nextSession) => setSession(nextSession))
    return () => subscription.unsubscribe()
  },[])

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = isAr ? 'rtl' : 'ltr'
  },[lang,isAr])

  useEffect(() => {
    let live = true
    async function loadPublicData() {
      if (!supabase) return
      const {data,error} = await supabase.from('industrial_properties')
        .select('reference_code,title_ar,title_en,property_type,transaction_type,governorate,city,industrial_zone,land_area_sqm,built_area_sqm,asking_price,currency,verification_status,listing_status')
        .eq('listing_status','active').eq('verification_status','verified').limit(20)
      if (!live) return
      if (error) { setBackendState('error'); return }
      if (data?.length) { setProperties(data as Property[]); setBackendState('connected') }
    }
    void loadPublicData()
    return () => { live = false }
  },[])

  useEffect(() => {
    if (!supabase || !session?.user?.id || section !== 'requests') return
    let live = true
    void supabase.from('service_requests')
      .select('id,service_type,subject,status,created_at')
      .eq('requester_user_id',session.user.id)
      .order('created_at',{ascending:false})
      .limit(50)
      .then(({data,error}) => {
        if (!live) return
        if (!error && data) setMyRequests(data)
      })
    return () => { live = false }
  },[session,section])

  const filteredProperties = useMemo(() => properties.filter(p => {
    const text = `${p.reference_code} ${p.title_ar} ${p.title_en} ${p.city} ${p.governorate}`.toLowerCase()
    return text.includes(query.toLowerCase())
  }),[properties,query])

  function go(id:Section) { setSection(id); setQuery(''); setNotice('') }
  function requestLogin(kind='general') {
    setServiceType(kind)
    if (!session?.user?.id) {
      setContinueAfterAuth(true)
      setAuthMode('signin')
      setAuthMessage(t.loginGate)
      setAuthOpen(true)
      return
    }
    setRequestOpen(true)
  }

  async function submitAuth(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supabase) { setAuthMessage(isAr?'الربط بقاعدة EGID0 غير مهيأ في بيئة التشغيل.':'EGID0 connection is not configured in this runtime.'); return }
    setAuthBusy(true)
    setAuthMessage('')
    try {
      if (authMode==='signup') {
        const {data,error} = await supabase.auth.signUp({
          email:authEmail.trim(),
          password:authPassword,
          options:{data:{full_name:authName.trim(),preferred_language:lang}},
        })
        if (error) throw error
        if (data.session) {
          setSession(data.session)
          setAuthOpen(false)
          if (continueAfterAuth) setRequestOpen(true)
          setContinueAfterAuth(false)
        } else {
          setAuthMessage(isAr?'تم إنشاء طلب التسجيل. تحقق من بريدك الإلكتروني لتأكيد الحساب ثم سجّل الدخول.':'Registration started. Check your email to confirm the account, then sign in.')
        }
      } else {
        const {data,error} = await supabase.auth.signInWithPassword({email:authEmail.trim(),password:authPassword})
        if (error) throw error
        setSession(data.session)
        setAuthOpen(false)
        if (continueAfterAuth) setRequestOpen(true)
        setContinueAfterAuth(false)
      }
    } catch {
      setAuthMessage(isAr?'تعذر إتمام العملية. راجع البريد وكلمة المرور أو إعدادات تأكيد البريد.':'Unable to complete the request. Check your email, password, and email-confirmation settings.')
    } finally { setAuthBusy(false) }
  }

  async function submitRequest(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supabase || !session?.user?.id) return
    setRequestBusy(true)
    try {
      const {data,error} = await supabase.from('service_requests').insert({
        requester_user_id:session.user.id,
        service_type:serviceType,
        subject:requestSubject.trim(),
        details:requestDetails.trim() || null,
        preferred_language:lang,
        status:'submitted',
      }).select('id,service_type,subject,status,created_at').single()
      if (error) throw error
      if (data) setMyRequests(current=>[data,...current])
      setRequestOpen(false)
      setRequestSubject('')
      setRequestDetails('')
      setNotice(isAr?'تم استلام طلبك وإرساله إلى إدارة EGID للمراجعة.':'Your request has been submitted to EGID for review.')
      setSection('requests')
    } catch {
      setNotice(isAr?'تعذر إرسال الطلب. تحقق من الاتصال وصلاحيات الحساب.':'Request failed. Check the connection and account permissions.')
    } finally { setRequestBusy(false) }
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><div className="brand-mark">EG</div><div><strong>EGID</strong><small>{t.subtitle}</small></div></div>
      <div className="nav-caption">{isAr?'مساحة العمل':'WORKSPACE'}</div>
      <nav>{nav.map(item => <button key={item.id} className={`nav-item ${section===item.id?'selected':''}`} onClick={()=>go(item.id)}>
        <span className="nav-icon">{item.icon}</span><span>{t[item.id]}</span>{item.id==='admin'&&<span className="lock">⌑</span>}
      </button>)}</nav>
      <div className="sidebar-foot"><span className="status-dot"/>{backendState==='connected'?t.backendOn:backendState==='error'?'تعذر الاتصال — وضع العرض':t.backendOff}</div>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <div className="crumb">EGID <span>/</span> {t[section]}</div>
        <div className="top-actions"><span className="demo-chip">● {t.demo}</span><button className="lang-button" onClick={()=>setLang(isAr?'en':'ar')}>{isAr?'EN':'عربي'} <span>⇄</span></button><button className="avatar" aria-label={isAr?'الحساب':'Account'} onClick={()=>{if(session) void supabase?.auth.signOut(); else {setAuthMode('signin');setAuthOpen(true)}}}>{session?'✓':'G'}</button></div>
      </header>

      <div className="page-wrap">
        {section==='overview' && <>
          <section className="hero">
            <div className="hero-copy"><span className="eyebrow">EGYPT GATEWAY • INDUSTRY & COMMERCE</span><h1>{t.welcome}</h1><p>{t.welcomeSub}</p><div className="hero-actions"><button className="primary" onClick={()=>go('services')}>{t.services} <span>←</span></button><button className="secondary" onClick={()=>go('properties')}>{t.properties}</button></div></div>
            <div className="hero-emblem"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="emblem-core"><strong>EGID</strong><small>TRUST • EXPERTISE • GROWTH</small></div></div>
          </section>
          <div className="metrics-grid">
            <Metric icon="▦" label={t.activeProperties} value={String(properties.length).padStart(2,'0')} tone="blue"/>
            <Metric icon="◈" label={t.servicesCount} value="06" tone="gold"/>
            <Metric icon="✦" label={t.expertsCount} value="03" tone="green"/>
            <Metric icon="文" label={t.translations} value="42" tone="violet"/>
          </div>
          <div className="section-heading"><div><span className="eyebrow">DISCOVER EGID</span><h2>{t.quickAccess}</h2></div></div>
          <div className="quick-grid">{(['experts','properties','services','projects'] as Section[]).map((id,i)=><button className="quick-card" key={id} onClick={()=>go(id)}><span className="quick-icon">{['✦','▦','◈','▤'][i]}</span><strong>{t[id]}</strong><span className="quick-arrow">↗</span></button>)}</div>
          <div className="section-heading"><div><span className="eyebrow">INDUSTRIAL ASSETS</span><h2>{t.recent}</h2></div><button className="text-button" onClick={()=>go('properties')}>{t.viewAll} ←</button></div>
          <PropertyGrid items={filteredProperties.slice(0,3)} lang={lang} onRequest={requestLogin}/>
        </>}

        {section==='properties' && <PageTitle eyebrow="INDUSTRIAL REAL ESTATE" title={t.properties} subtitle={isAr?'وساطة وإدارة العقارات الصناعية من خلال فريق EGID':'Managed industrial property brokerage operated by EGID.'}><div className="search-wrap"><span>⌕</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder={t.search}/></div><PropertyGrid items={filteredProperties} lang={lang} onRequest={requestLogin}/></PageTitle>}
        {section==='services' && <PageTitle eyebrow="SERVICE CATALOG" title={t.services} subtitle={isAr?'خدمات متكاملة للمصانع والشركات ورواد الأعمال':'Integrated services for factories, companies and entrepreneurs.'}><div className="service-grid">{services.map(s=><article className="service-card" key={s.key}><div className="service-symbol">◈</div><span className="eyebrow">{s.group.toUpperCase()}</span><h3>{isAr?s.ar:s.en}</h3><p>{isAr?'يتم استقبال الطلب ومراجعته وإسناده من خلال إدارة EGID.':'Requests are reviewed and assigned by EGID operations.'}</p><button className="outline-button" onClick={()=>requestLogin(s.key)}>{t.request} <span>←</span></button></article>)}</div></PageTitle>}
        {section==='experts' && <PageTitle eyebrow="EXPERT NETWORK" title={t.experts} subtitle={isAr?'ملفات الخبراء المعتمدة مع مراجعة واعتماد الإدارة':'Expert profiles subject to EGID review and approval.'}><div className="expert-grid">{experts.map(e=><article className="expert-card" key={e.id}><div className="expert-avatar">{e.id.slice(-2)}</div><span className={`state ${e.status==='approved'?'good':'waiting'}`}>{e.status==='approved'?t.verified:t.pending}</span><h3>{isAr?e.ar:e.en}</h3><p>{isAr?e.specialtyAr:e.specialtyEn}</p><small>{e.years} {t.years}</small><button className="outline-button" onClick={()=>requestLogin()}>{t.details} ←</button></article>)}</div></PageTitle>}
        {section==='requests' && <PageTitle eyebrow="SERVICE WORKFLOW" title={t.requests} subtitle={isAr?'طلباتك المسجلة وحالة مراجعتها لدى إدارة EGID.':'Your submitted requests and their review status.'}>
          {!session ? <EmptyPanel title={t.requests} text={isAr?'سجّل الدخول لمتابعة طلباتك أو تقديم طلب جديد.':'Sign in to track your requests or submit a new one.'} onClick={()=>requestLogin()} action={t.signIn}/> : <>
            <div className="request-toolbar"><span>{isAr?'طلباتك الأخيرة':'Your recent requests'}</span><button className="primary" onClick={()=>requestLogin()}>{isAr?'طلب خدمة جديد':'New service request'}</button></div>
            {myRequests.length ? <div className="request-list">{myRequests.map(item=><article className="request-row" key={item.id}><div><strong>{item.subject}</strong><small>{item.service_type} • {new Date(item.created_at).toLocaleDateString(isAr?'ar-EG':'en-US')}</small></div><span className="state waiting">{item.status==='submitted'?(isAr?'تم الاستلام':'Submitted'):item.status==='under_review'?(isAr?'قيد المراجعة':'Under review'):item.status}</span></article>)}</div> : <div className="empty-state">{isAr?'لا توجد طلبات حتى الآن. ابدأ بطلب خدمة جديد.':'No requests yet. Submit your first service request.'}</div>}
          </>}
        </PageTitle>}
        {section==='projects' && <EmptyPanel title={t.projects} text={isAr?'ملف موحد لكل مشروع يربط العميل والشركة والفرصة والخدمات والمراحل والمشاركين.':'A unified project file links clients, companies, opportunities, services, milestones and participants.'} onClick={()=>setNotice(isAr?'وحدة ملفات المشروعات قيد البناء والاختبار.':'Project workspace is under construction and testing.')} action={isAr?'قريبًا':'Coming soon'}/>}
        {section==='bookings' && <EmptyPanel title={t.bookings} text={isAr?'مدة الاستشارة الافتراضية 60 دقيقة، وتأكيد الحجز بعد مراجعة التحويل البنكي من الإدارة.':'Default consultation duration is 60 minutes. Bookings are confirmed after admin review of the bank transfer.'} onClick={()=>setNotice(isAr?'وحدة الحجوزات قيد البناء والاختبار.':'Booking workflow is under construction and testing.')} action={isAr?'قريبًا':'Coming soon'}/>}
        {section==='dictionary' && <PageTitle eyebrow="BILINGUAL KNOWLEDGE" title={t.dictionary} subtitle={isAr?'مصطلحات صناعية وتجارية مترجمة ومراجعة باللغتين.':'Industrial and commercial terminology reviewed in Arabic and English.'}><div className="dictionary-note"><strong>42</strong><span>{isAr?'مدخل ترجمة تجريبي':'Demo translation entries'}</span><p>{isAr?'القاموس والترجمة عنصران مشتركَان في جميع وحدات المنصة.':'Dictionary and translation are shared capabilities across all platform modules.'}</p></div></PageTitle>}
        {section==='admin' && <div className="admin-lock"><div className="lock-large">⌑</div><span className="eyebrow">OWNER CONTROL CENTER</span><h1>{t.admin}</h1><p>{t.adminGate}</p><div className="owner-status"><span className="status-dot warning"/>{t.ownerPending}</div></div>}
        {notice && <div className="notice" role="status"><span>ⓘ</span>{notice}<button onClick={()=>setNotice('')}>×</button></div>}
      </div>
      {authOpen && <div className="modal-backdrop" onClick={()=>setAuthOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setAuthOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID ACCOUNT</span>
          <h2 id="auth-title">{authMode==='signup'?(isAr?'إنشاء حساب جديد':'Create account'):(isAr?'تسجيل الدخول':'Sign in')}</h2>
          <p>{isAr?'التسجيل مطلوب لتقديم الطلبات ومتابعتها.':'Sign in is required to submit and track service requests.'}</p>
          <form onSubmit={submitAuth}>
            {authMode==='signup' && <label>{isAr?'الاسم الكامل':'Full name'}<input required maxLength={120} value={authName} onChange={e=>setAuthName(e.target.value)} /></label>}
            <label>{isAr?'البريد الإلكتروني':'Email'}<input type="email" required autoComplete="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} /></label>
            <label>{isAr?'كلمة المرور':'Password'}<input type="password" required minLength={8} autoComplete={authMode==='signup'?'new-password':'current-password'} value={authPassword} onChange={e=>setAuthPassword(e.target.value)} /></label>
            {authMessage && <div className="form-message" role="status">{authMessage}</div>}
            <button className="primary dialog-submit" type="submit" disabled={authBusy}>{authBusy?(isAr?'جارٍ التنفيذ…':'Working…'):(authMode==='signup'?(isAr?'إنشاء الحساب':'Create account'):(isAr?'دخول':'Sign in'))}</button>
          </form>
          <button className="text-button dialog-switch" onClick={()=>{setAuthMode(authMode==='signup'?'signin':'signup');setAuthMessage('')}}>{authMode==='signup'?(isAr?'لديك حساب؟ تسجيل الدخول':'Already registered? Sign in'):(isAr?'ليس لديك حساب؟ أنشئ حسابًا':'New to EGID? Create an account')}</button>
        </section>
      </div>}
      {requestOpen && <div className="modal-backdrop" onClick={()=>setRequestOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="request-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setRequestOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID SERVICE DESK</span>
          <h2 id="request-title">{isAr?'تقديم طلب خدمة':'Submit a service request'}</h2>
          <p>{isAr?'سيظهر الطلب في حسابك بعد إرساله، وتراجعه إدارة المنصة.':'Your request will be saved to your account for review by EGID operations.'}</p>
          <form onSubmit={submitRequest}>
            <label>{isAr?'نوع الخدمة':'Service type'}<select value={serviceType} onChange={e=>setServiceType(e.target.value)}>{services.map(item=><option key={item.key} value={item.key}>{isAr?item.ar:item.en}</option>)}<option value="general">{isAr?'استفسار عام':'General inquiry'}</option></select></label>
            <label>{isAr?'عنوان الطلب':'Request subject'}<input required maxLength={160} value={requestSubject} onChange={e=>setRequestSubject(e.target.value)} /></label>
            <label>{isAr?'تفاصيل الطلب':'Request details'}<textarea maxLength={5000} rows={4} value={requestDetails} onChange={e=>setRequestDetails(e.target.value)} placeholder={isAr?'اكتب وصفًا مختصرًا لاحتياجك…':'Briefly describe what you need…'} /></label>
            <p className="form-footnote">{isAr?'لا ترفق صورًا أو ملفات. يمكن إضافة الصوت ضمن قناة مخصصة لاحقًا.':'Do not attach images or files. Voice notes will be added through a dedicated channel later.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={requestBusy}>{requestBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال الطلب':'Submit request')}</button>
          </form>
        </section>
      </div>}
      <footer className="footer">{t.footer}<span>AR / EN • RTL / LTR</span></footer>
    </main>
  </div>
}

function Metric({icon,label,value,tone}:{icon:string;label:string;value:string;tone:string}) { return <article className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div></article> }
function PageTitle({eyebrow,title,subtitle,children}:{eyebrow:string;title:string;subtitle:string;children:ReactNode}) { return <><div className="page-title"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div>{children}</> }
function PropertyGrid({items,lang,onRequest}:{items:Property[];lang:Lang;onRequest:()=>void}) {
  const ar=lang==='ar'
  if (!items.length) return <div className="empty-state">{copy[lang].noResults}</div>
  return <div className="property-grid">{items.map(p=><article className="property-card" key={p.reference_code}><div className={`property-visual ${p.property_type}`}><span className="property-type">{p.property_type.replace('_',' ')}</span><div className="building-art"><i/><i/><i/><i/><b/></div><span className="ref-code">{p.reference_code}</span></div><div className="property-content"><div className="property-title-row"><h3>{ar?p.title_ar:p.title_en}</h3><span className={`state ${p.verification_status==='verified'?'good':'waiting'}`}>{p.verification_status==='verified'?copy[lang].verified:copy[lang].pending}</span></div><p className="property-location">⌖ {p.city} • {p.industrial_zone}</p><div className="property-stats"><span>{copy[lang].area}<b>{Number(p.land_area_sqm).toLocaleString()} m²</b></span><span>{copy[lang].built}<b>{Number(p.built_area_sqm).toLocaleString()} m²</b></span></div><div className="property-bottom"><strong>{Number(p.asking_price).toLocaleString()} {p.currency}</strong><button onClick={onRequest}>{copy[lang].details} ←</button></div></div></article>)}</div>
}
function EmptyPanel({title,text,onClick,action}:{title:string;text:string;onClick:()=>void;action:string}) { return <div className="empty-panel"><div className="empty-symbol">◌</div><span className="eyebrow">EGID WORKFLOW</span><h1>{title}</h1><p>{text}</p><button className="primary" onClick={onClick}>{action} ←</button></div> }
