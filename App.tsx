import { useEffect, useMemo, useState, type ReactNode, type FormEvent } from 'react'
import { backendConfigured, supabase } from './supabase'
import { frappeCatalogueEnabled, frappePortal } from './frappe-client'
import { evaluatePasswordPolicy } from './password-policy.mjs'
import { copy, demoProperties, experts, services, sectorIntelligence, type Lang, type Property } from './data'
import VoiceNoteRecorder from './VoiceNoteRecorder'
import AdminVoiceInbox from './AdminVoiceInbox'
import UiFoundation from './UiFoundation'
import './ui-foundation.css'
import RequestMessages from './RequestMessages'

type Section = 'overview'|'sectors'|'experts'|'properties'|'services'|'requests'|'projects'|'bookings'|'dictionary'|'admin'
const brandLogo = `${import.meta.env.BASE_URL}egid-primary-emblem.jpg`
const GUEST_PREVIEW_STORAGE_KEY = 'egid0-guest-preview-v1'
const guestPreviewSections: Section[] = ['overview','sectors','experts','properties','services','requests','projects','bookings','dictionary']
const nav: {id:Section; icon:string}[] = [
  {id:'overview',icon:'⌂'},{id:'sectors',icon:'▥'},{id:'experts',icon:'✦'},{id:'properties',icon:'▦'},{id:'services',icon:'◈'},
  {id:'requests',icon:'↗'},{id:'projects',icon:'▤'},{id:'bookings',icon:'◷'},{id:'dictionary',icon:'文'},{id:'admin',icon:'⚙'},
]

export default function App() {
  const [lang,setLang] = useState<Lang>(() => {
    try {
      return window.localStorage.getItem('egid0-language') === 'en' ? 'en' : 'ar'
    } catch {
      return 'ar'
    }
  })
  const [section,setSection] = useState<Section>(() => {
    try {
      const prefs = JSON.parse(window.localStorage.getItem('egid0-navigation-prefs') || 'null')
      const last = window.localStorage.getItem('egid0-last-section') as Section | null
      return prefs?.rememberLastPage && last && guestPreviewSections.includes(last) ? last : 'overview'
    } catch { return 'overview' }
  })
  const [sectionHistory,setSectionHistory] = useState<Section[]>([])
  useEffect(() => {
    try {
      const prefs = JSON.parse(window.localStorage.getItem('egid0-navigation-prefs') || 'null')
      if (prefs?.rememberLastPage && guestPreviewSections.includes(section)) window.localStorage.setItem('egid0-last-section',section)
    } catch { /* local navigation preference is optional */ }
  },[section])

  const [mobileMoreOpen,setMobileMoreOpen] = useState(false)
  const mobilePrimaryIds: Section[] = ['overview','properties','projects','services','requests']
  const [query,setQuery] = useState('')
  const [properties,setProperties] = useState<Property[]>(demoProperties)
  const [myBrokerageCases,setMyBrokerageCases] = useState<any[]>([])
  const [adminBrokerageCases,setAdminBrokerageCases] = useState<any[]>([])
  const [adminBrokerageMandates,setAdminBrokerageMandates] = useState<any[]>([])
  const [adminBrokerageViewings,setAdminBrokerageViewings] = useState<any[]>([])
  const [adminBrokerageOffers,setAdminBrokerageOffers] = useState<any[]>([])
  const [adminBrokerageDeals,setAdminBrokerageDeals] = useState<any[]>([])
  const [adminBrokerageCommissions,setAdminBrokerageCommissions] = useState<any[]>([])
  const [adminAuditLogs,setAdminAuditLogs] = useState<any[]>([])
  const [adminProperties,setAdminProperties] = useState<any[]>([])
  const [propertyEditorOpen,setPropertyEditorOpen] = useState(false)
  const [propertySaving,setPropertySaving] = useState(false)
  const [editingPropertyId,setEditingPropertyId] = useState<string|null>(null)
  const [propertyDraft,setPropertyDraft] = useState({reference_code:'',title_ar:'',title_en:'',property_type:'factory',transaction_type:'sale',governorate:'',city:'',industrial_zone:'',address_text:'',google_maps_url:'',plot_number:'',block_number:'',plot_length_m:'',plot_width_m:'',building_height_m:'',clear_height_m:'',building_structure_type:'unknown',electrical_capacity_kva:'',electrical_connection_status:'unknown',water_status:'unknown',drainage_status:'unknown',natural_gas_status:'unknown',telecom_status:'unknown',fire_safety_status:'unknown',fire_safety_notes:'',ownership_status:'unknown',ownership_reference:'',building_permit_status:'unknown',building_permit_reference:'',land_area_sqm:'',built_area_sqm:'',asking_price:'',currency:'EGP',description_ar:'',description_en:'',verification_status:'pending',listing_status:'draft',license_status:'under_review',license_expiry_date:''})
  const [propertyCaseOpen,setPropertyCaseOpen] = useState(false)
  const [selectedProperty,setSelectedProperty] = useState<Property|null>(null)
  const [propertyCaseType,setPropertyCaseType] = useState('buy')
  const [propertyBudgetMin,setPropertyBudgetMin] = useState('')
  const [propertyBudgetMax,setPropertyBudgetMax] = useState('')
  const [propertyCaseNotes,setPropertyCaseNotes] = useState('')
  const [propertyActivity,setPropertyActivity] = useState('')
  const [propertyPreferredCity,setPropertyPreferredCity] = useState('')
  const [propertyAreaMin,setPropertyAreaMin] = useState('')
  const [propertyAreaMax,setPropertyAreaMax] = useState('')
  const [propertyPowerNeed,setPropertyPowerNeed] = useState('')
  const [propertyLicenseNeed,setPropertyLicenseNeed] = useState('any')
  const [propertyTargetTimeline,setPropertyTargetTimeline] = useState('flexible')
  const [propertyCaseBusy,setPropertyCaseBusy] = useState(false)
  const [publicExperts,setPublicExperts] = useState<any[]>([])
  const [catalogServices,setCatalogServices] = useState<any[]>(services)
  const [dictionaryRows,setDictionaryRows] = useState<any[]>([])
  const [translationCount,setTranslationCount] = useState(backendConfigured ? 0 : 42)
  const [dictionaryQuery,setDictionaryQuery] = useState('')
  const [backendState,setBackendState] = useState<'demo'|'connected'|'error'>(backendConfigured?'connected':'demo')
  const [notice,setNotice] = useState('')
  const [session,setSession] = useState<any>(null)
  const [sessionChecked,setSessionChecked] = useState(!supabase)
  const [guestPreview,setGuestPreview] = useState(() => {
    // Open the independent preview in its read-only guest workspace by default.
    // Users can still sign in from the account control.
    try { return JSON.parse(window.localStorage.getItem(GUEST_PREVIEW_STORAGE_KEY) || 'null')?.active !== false } catch { return true }
  })
  const [guestDraftRestored,setGuestDraftRestored] = useState(false)
  const [showPassword,setShowPassword] = useState(false)
  const [authOpen,setAuthOpen] = useState(false)
  const [authMode,setAuthMode] = useState<'signin'|'signup'>('signin')
  const [authName,setAuthName] = useState('')
  const [authEmail,setAuthEmail] = useState('')
  const [authPassword,setAuthPassword] = useState('')
  const [authMessage,setAuthMessage] = useState('')
  const [authBusy,setAuthBusy] = useState(false)
  const [continueAfterAuth,setContinueAfterAuth] = useState(false)
  const [continueToPropertyCase,setContinueToPropertyCase] = useState(false)
  const [requestOpen,setRequestOpen] = useState(false)
  const [serviceType,setServiceType] = useState('general')
  const [requestSubject,setRequestSubject] = useState('')
  const [requestDetails,setRequestDetails] = useState('')
  const [requestProjectId,setRequestProjectId] = useState('')
  const [requestResponsibility,setRequestResponsibility] = useState('deferred')
  const [requestEstimatedCost,setRequestEstimatedCost] = useState('')
  const [requestCurrency,setRequestCurrency] = useState('EGP')
  const [requestTargetDate,setRequestTargetDate] = useState('')
  const [adminRequestAssignees,setAdminRequestAssignees] = useState<Record<string,string>>({})
  const [requestBusy,setRequestBusy] = useState(false)
  const [myRequests,setMyRequests] = useState<any[]>([])
  const [myProjects,setMyProjects] = useState<any[]>([])
  const [myBookings,setMyBookings] = useState<any[]>([])
  const [myPayments,setMyPayments] = useState<any[]>([])
  const [paymentOpen,setPaymentOpen] = useState(false)
  const [paymentBooking,setPaymentBooking] = useState<any>(null)
  const [paymentReference,setPaymentReference] = useState('')
  const [paymentBusy,setPaymentBusy] = useState(false)
  const [projectOpen,setProjectOpen] = useState(false)
  const [projectTitleAr,setProjectTitleAr] = useState('')
  const [projectTitleEn,setProjectTitleEn] = useState('')
  const [projectType,setProjectType] = useState('general')
  const [projectDescription,setProjectDescription] = useState('')
  const [projectGoogleMapsUrl,setProjectGoogleMapsUrl] = useState('')
  const [projectBusy,setProjectBusy] = useState(false)
  const [bookingOpen,setBookingOpen] = useState(false)
  const [bookingStartsAt,setBookingStartsAt] = useState('')
  const [bookingBusy,setBookingBusy] = useState(false)
  const [expertOpen,setExpertOpen] = useState(false)
  const [expertHeadlineAr,setExpertHeadlineAr] = useState('')
  const [expertHeadlineEn,setExpertHeadlineEn] = useState('')
  const [expertBioAr,setExpertBioAr] = useState('')
  const [expertBioEn,setExpertBioEn] = useState('')
  const [expertSpecialties,setExpertSpecialties] = useState('')
  const [expertYears,setExpertYears] = useState('')
  const [expertBusy,setExpertBusy] = useState(false)
  const [myExpertProfile,setMyExpertProfile] = useState<any>(null)
  const [adminAccess,setAdminAccess] = useState(false)
  const [adminLoading,setAdminLoading] = useState(false)
  const [adminRequests,setAdminRequests] = useState<any[]>([])
  const [adminProjects,setAdminProjects] = useState<any[]>([])
  const [adminBookings,setAdminBookings] = useState<any[]>([])
  const [adminPayments,setAdminPayments] = useState<any[]>([])
  const [bookingAmountDrafts,setBookingAmountDrafts] = useState<Record<string,string>>({})
  const [adminAssigneeDrafts,setAdminAssigneeDrafts] = useState<Record<string,string>>({})
  const [adminSupervisorDrafts,setAdminSupervisorDrafts] = useState<Record<string,string>>({})
  const [adminAssignmentReasonDrafts,setAdminAssignmentReasonDrafts] = useState<Record<string,string>>({})
  const [adminQueueQuery,setAdminQueueQuery] = useState('')
  const [adminQueueStatus,setAdminQueueStatus] = useState('all')
  const [mandateSaving,setMandateSaving] = useState(false)
  const [mandateDraft,setMandateDraft] = useState({property_id:'',client_user_id:'',mandate_type:'sale',exclusivity:'non_exclusive',commission_basis:'separate_agreement',commission_value:'',start_date:'',end_date:''})
  const [adminExperts,setAdminExperts] = useState<any[]>([])
  const t = copy[lang]
  const isAr = lang === 'ar'

  useEffect(() => {
    if (!supabase) { setSessionChecked(true); return }
    let active = true
    // Never leave the preview trapped behind an unresolved auth/network request.
    const authFallback = window.setTimeout(() => {
      if (active) setSessionChecked(true)
    }, 8000)
    void supabase.auth.getSession().then(({data}) => {
      if (active) {
        window.clearTimeout(authFallback)
        setSession(data.session)
        setSessionChecked(true)
      }
    }).catch(() => {
      if (active) {
        window.clearTimeout(authFallback)
        setSessionChecked(true)
      }
    })
    const {data:{subscription}} = supabase.auth.onAuthStateChange((_event,nextSession) => {
      window.clearTimeout(authFallback)
      setSession(nextSession)
      setSessionChecked(true)
    })
    return () => {
      active = false
      window.clearTimeout(authFallback)
      subscription.unsubscribe()
    }
  },[])

  useEffect(() => {
    let live = true
    if (!supabase || !session?.user?.id) {
      setAdminAccess(false)
      setAdminLoading(false)
      return () => { live = false }
    }
    setAdminAccess(false)
    setAdminLoading(true)
    void Promise.all([
      supabase.from('platform_ownership').select('user_id').eq('user_id',session.user.id).maybeSingle(),
      supabase.from('user_roles').select('role').eq('user_id',session.user.id).in('role',['platform_owner','platform_admin']).limit(1).maybeSingle(),
    ]).then(([ownership,role]) => {
      if (!live) return
      const hasLookupError = Boolean(ownership.error || role.error)
      setAdminAccess(!hasLookupError && Boolean(ownership.data || role.data))
      setAdminLoading(false)
    }).catch(() => {
      if (live) {
        setAdminAccess(false)
        setAdminLoading(false)
      }
    })
    return () => { live = false }
  },[session])

  useEffect(() => {
    try {
      const saved = JSON.parse(window.localStorage.getItem(GUEST_PREVIEW_STORAGE_KEY) || 'null')
      if (saved?.version === 1 && saved.draft && typeof saved.draft === 'object') {
        const draft = saved.draft
        if (guestPreviewSections.includes(draft.section)) setSection(draft.section)
        if (typeof draft.query === 'string') setQuery(draft.query.slice(0, 300))
        if (typeof draft.serviceType === 'string') setServiceType(draft.serviceType.slice(0, 120))
        if (typeof draft.requestSubject === 'string') setRequestSubject(draft.requestSubject.slice(0, 160))
        if (typeof draft.requestDetails === 'string') setRequestDetails(draft.requestDetails.slice(0, 5000))
        if (typeof draft.projectTitleAr === 'string') setProjectTitleAr(draft.projectTitleAr.slice(0, 180))
        if (typeof draft.projectTitleEn === 'string') setProjectTitleEn(draft.projectTitleEn.slice(0, 180))
        if (typeof draft.projectType === 'string') setProjectType(draft.projectType.slice(0, 80))
        if (typeof draft.projectDescription === 'string') setProjectDescription(draft.projectDescription.slice(0, 5000))
        if (typeof draft.projectGoogleMapsUrl === 'string') setProjectGoogleMapsUrl(draft.projectGoogleMapsUrl.slice(0, 2048))
        if (typeof draft.expertHeadlineAr === 'string') setExpertHeadlineAr(draft.expertHeadlineAr.slice(0, 180))
        if (typeof draft.expertHeadlineEn === 'string') setExpertHeadlineEn(draft.expertHeadlineEn.slice(0, 180))
        if (typeof draft.expertBioAr === 'string') setExpertBioAr(draft.expertBioAr.slice(0, 4000))
        if (typeof draft.expertBioEn === 'string') setExpertBioEn(draft.expertBioEn.slice(0, 4000))
        if (typeof draft.expertSpecialties === 'string') setExpertSpecialties(draft.expertSpecialties.slice(0, 500))
        if (typeof draft.expertYears === 'string') setExpertYears(draft.expertYears.slice(0, 3))
        if (typeof draft.bookingStartsAt === 'string') setBookingStartsAt(draft.bookingStartsAt.slice(0, 40))
        if (typeof draft.propertyCaseType === 'string') setPropertyCaseType(draft.propertyCaseType.slice(0, 80))
        if (typeof draft.propertyBudgetMin === 'string') setPropertyBudgetMin(draft.propertyBudgetMin.slice(0, 40))
        if (typeof draft.propertyBudgetMax === 'string') setPropertyBudgetMax(draft.propertyBudgetMax.slice(0, 40))
        if (typeof draft.propertyCaseNotes === 'string') setPropertyCaseNotes(draft.propertyCaseNotes.slice(0, 3000))
      }
    } catch {
      try { window.localStorage.removeItem(GUEST_PREVIEW_STORAGE_KEY) } catch { /* storage unavailable */ }
    } finally {
      setGuestDraftRestored(true)
    }
  }, [])

  useEffect(() => {
    if (session?.user?.id) {
      setGuestPreview(false)
      try { window.localStorage.removeItem(GUEST_PREVIEW_STORAGE_KEY) } catch { /* storage unavailable */ }
    }
  }, [session])

  useEffect(() => {
    if (!guestPreview || !guestDraftRestored || session?.user?.id) return
    const snapshot = {
      version: 1,
      active: true,
      savedAt: new Date().toISOString(),
      draft: {
        section, query, serviceType, requestSubject, requestDetails,
        projectTitleAr, projectTitleEn, projectType, projectDescription, projectGoogleMapsUrl,
        expertHeadlineAr, expertHeadlineEn, expertBioAr, expertBioEn,
        expertSpecialties, expertYears, bookingStartsAt,
        propertyCaseType, propertyBudgetMin, propertyBudgetMax, propertyCaseNotes,
      },
    }
    try {
      window.localStorage.setItem(GUEST_PREVIEW_STORAGE_KEY, JSON.stringify(snapshot))
    } catch {
      setNotice(isAr ? 'تعذر حفظ المعاينة محلياً؛ قد تكون مساحة تخزين المتصفح ممتلئة أو غير متاحة.' : 'Could not save this preview locally. Browser storage may be full or unavailable.')
    }
  }, [
    guestPreview, guestDraftRestored, session, section, query, serviceType,
    requestSubject, requestDetails, projectTitleAr, projectTitleEn, projectType,
    projectDescription, projectGoogleMapsUrl, expertHeadlineAr, expertHeadlineEn, expertBioAr,
    expertBioEn, expertSpecialties, expertYears, bookingStartsAt,
    propertyCaseType, propertyBudgetMin, propertyBudgetMax, propertyCaseNotes, isAr,
  ])

  function clearGuestPreviewData() {
    try { window.localStorage.removeItem(GUEST_PREVIEW_STORAGE_KEY) } catch { /* storage unavailable */ }
    setSection('overview'); setSectionHistory([]); setQuery('')
    setServiceType('general'); setRequestSubject(''); setRequestDetails('')
    setProjectTitleAr(''); setProjectTitleEn(''); setProjectType('general'); setProjectDescription('')
    setExpertHeadlineAr(''); setExpertHeadlineEn(''); setExpertBioAr(''); setExpertBioEn('')
    setExpertSpecialties(''); setExpertYears(''); setBookingStartsAt('')
    setPropertyCaseType('buy'); setPropertyBudgetMin(''); setPropertyBudgetMax(''); setPropertyCaseNotes('')
    setNotice(isAr ? 'تم مسح بيانات المعاينة المحلية.' : 'Local preview data has been cleared.')
  }

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = isAr ? 'rtl' : 'ltr'
    try {
      window.localStorage.setItem('egid0-language', lang)
    } catch {
      // Keep language switching functional when browser storage is unavailable.
    }
  },[lang,isAr])

  useEffect(() => {
    let live=true
    void supabase?.from('service_catalog').select('service_key,title_ar,title_en,service_group,description_ar,description_en').eq('active',true).order('service_group').limit(100)
      .then(({data,error})=>{
        if(!live)return
        if(error){setCatalogServices(services);setBackendState('error');return}
        setCatalogServices(data?.length ? data.map(item=>({key:item.service_key,ar:item.title_ar,en:item.title_en,group:item.service_group,descriptionAr:item.description_ar,descriptionEn:item.description_en})) : services)
      })
    return ()=>{live=false}
  },[])

  useEffect(() => {
    let live = true
    // Synthetic experts are allowed only in a true local preview with no
    // configured backend. Never mix fixtures into a live backend catalogue.
    const allowDemoExperts = guestPreview && !backendConfigured && !frappeCatalogueEnabled
    async function loadPublicExperts() {
      if (frappeCatalogueEnabled) {
        try {
          const catalogue = await frappePortal.getPublicCatalogue()
          if (!live) return
          setPublicExperts(catalogue.experts.map(item => ({
            id: item.name,
            ar: item.provider_name,
            en: item.provider_name,
            specialtyAr: item.specialties || item.service_category || '',
            specialtyEn: item.specialties || item.service_category || '',
            years: 0,
            status: 'approved',
          })))
          setBackendState('connected')
        } catch {
          if (live) {
            setPublicExperts(allowDemoExperts ? experts : [])
            setBackendState('error')
          }
        }
        return
      }
      if (!supabase) {
        if (live) setPublicExperts(guestPreview ? experts : [])
        return
      }
      const {data,error}=await supabase.from('expert_profiles')
        .select('id,headline_ar,headline_en,biography_ar,biography_en,specialties,experience_years,approval_status,public_visible')
        .eq('approval_status','approved').eq('public_visible',true).limit(50)
      if (!live) return
      if (error) { setPublicExperts(guestPreview ? experts : []); setBackendState('error'); return }
      setPublicExperts(data?.length ? data.map(item=>({
        id:item.id,
        ar:item.headline_ar||item.biography_ar||'خبير معتمد',
        en:item.headline_en||item.headline_ar||'Approved expert',
        specialtyAr:Array.isArray(item.specialties)?item.specialties.join('، '):'',
        specialtyEn:Array.isArray(item.specialties)?item.specialties.join(', '):'',
        years:item.experience_years||0,
        status:'approved',
      })) : guestPreview ? experts : [])
    }
    void loadPublicExperts()
    return ()=>{live=false}
  },[guestPreview])

  useEffect(() => {
    let live = true
    async function loadPublicData() {
      if (frappeCatalogueEnabled) {
        try {
          const catalogue = await frappePortal.getPublicCatalogue()
          if (!live) return
          setProperties(catalogue.properties.map(item => ({
            id: item.name,
            reference_code: item.name,
            title_ar: item.property_title,
            title_en: item.property_title,
            property_type: item.property_type.trim().toLowerCase().replace(/\s+/g, '_'),
            transaction_type: 'both',
            governorate: '',
            city: item.city,
            industrial_zone: item.industrial_zone || '',
            land_area_sqm: Number(item.area_sqm) || 0,
            built_area_sqm: Number(item.built_up_area_sqm) || 0,
            asking_price: null,
            currency: 'EGP',
            verification_status: 'verified',
            listing_status: 'active',
          })))
          setBackendState('connected')
        } catch {
          if (!live) return
          setProperties(guestPreview ? demoProperties : [])
          setBackendState('error')
        }
        return
      }
      if (!supabase) return
      const {data,error} = await supabase.from('industrial_properties')
        .select('id,reference_code,title_ar,title_en,property_type,transaction_type,governorate,city,industrial_zone,google_maps_url,land_area_sqm,built_area_sqm,asking_price,currency,verification_status,listing_status,license_status,license_expiry_date')
        .eq('listing_status','active').eq('verification_status','verified').limit(20)
      if (!live) return
      if (error) { setProperties(guestPreview ? demoProperties : []); setBackendState('error'); return }
      setProperties((data?.length ? data : guestPreview ? demoProperties : []) as Property[])
      setBackendState('connected')
    }
    void loadPublicData()
    return () => { live = false }
  },[guestPreview])

  useEffect(() => {
    if (!supabase || section !== 'dictionary') return
    let live=true
    void supabase.from('dictionary_terms').select('id,term_key,term_ar,term_en,definition_ar,definition_en,domain').order('term_ar').limit(250)
      .then(({data,error})=>{if(live && !error && data)setDictionaryRows(data)})
    void supabase.from('translation_entries').select('id',{count:'exact',head:true}).eq('approved',true)
      .then(({count,error})=>{if(live && !error && count!==null)setTranslationCount(count)})
    return ()=>{live=false}
  },[section])

  useEffect(() => {
    if (!supabase || !session?.user?.id || section !== 'requests') return
    let live = true
    setMyRequests([])
    void (async()=>{
      const linked=await supabase.from('service_requests')
        .select('id,project_id,service_type,subject,status,responsibility_owner,assigned_user_id,estimated_cost,currency,target_date,created_at')
        .eq('requester_user_id',session.user.id).order('created_at',{ascending:false}).limit(50)
      if(!live)return
      if(!linked.error && linked.data){setMyRequests(linked.data);return}
      if(linked.error?.code==='42703'||linked.error?.code==='PGRST204') {
        const legacy=await supabase.from('service_requests').select('id,service_type,subject,status,created_at')
          .eq('requester_user_id',session.user.id).order('created_at',{ascending:false}).limit(50)
        if(live && !legacy.error && legacy.data)setMyRequests(legacy.data)
      }
    })()
    return () => { live = false }
  },[session,section])

  useEffect(() => {
    if (!supabase || !session?.user?.id || section !== 'properties') return
    let live=true
    setMyBrokerageCases([])
    void supabase.from('brokerage_cases').select('id,property_id,request_type,requirements,status,created_at')
      .eq('client_user_id',session.user.id).order('created_at',{ascending:false}).limit(50)
      .then(({data,error})=>{if(live && !error && data)setMyBrokerageCases(data)})
    return ()=>{live=false}
  },[session,section])

  useEffect(() => {
    if (!supabase) return
    if (!session?.user?.id) {
      setAdminAccess(false);setAdminLoading(false)
      setAdminRequests([]);setAdminProjects([]);setAdminBookings([]);setAdminPayments([]);setAdminExperts([]);setAdminBrokerageCases([]);setAdminProperties([]);setAdminBrokerageMandates([]);setAdminBrokerageViewings([]);setAdminBrokerageOffers([]);setAdminBrokerageDeals([]);setAdminBrokerageCommissions([]);setAdminAuditLogs([])
      setMyRequests([]);setMyProjects([]);setMyBookings([]);setMyPayments([]);setMyExpertProfile(null)
      return
    }
    let live = true
    if (section === 'experts') {
      setMyExpertProfile(null)
      void supabase.from('expert_profiles').select('id,headline_ar,headline_en,approval_status,public_visible')
        .eq('user_id',session.user.id).maybeSingle()
        .then(({data,error})=>{if(live && !error)setMyExpertProfile(data)})
    }
    if (section === 'projects') {
      setMyProjects([])
      void supabase.from('projects').select('id,project_code,title_ar,title_en,project_type,status,google_maps_url,created_at')
        .eq('client_user_id',session.user.id).order('created_at',{ascending:false}).limit(50)
        .then(({data,error})=>{if(live && !error && data)setMyProjects(data)})
    }
    if (section === 'bookings') {
      setMyBookings([])
      setMyPayments([])
      void supabase.from('bookings').select('id,starts_at,duration_minutes,session_amount,currency,booking_status,payment_status,created_at')
        .eq('client_user_id',session.user.id).order('created_at',{ascending:false}).limit(50)
        .then(async ({data,error})=>{
          if(!live || error || !data)return
          setMyBookings(data)
          const {data:payments}=await supabase!.from('payments').select('id,booking_id,amount,currency,reference_text,status,created_at')
            .eq('payer_user_id',session.user.id).order('created_at',{ascending:false}).limit(100)
          if(live && payments)setMyPayments(payments)
        })
    }
    return ()=>{live=false}
  },[session,section])

  useEffect(() => {
    if (!supabase || !session?.user?.id || section !== 'admin' || !adminAccess) return
    let live = true
    setAdminLoading(true)
    setAdminRequests([]);setAdminProjects([]);setAdminBookings([]);setAdminPayments([]);setAdminExperts([]);setAdminBrokerageCases([]);setAdminProperties([]);setAdminBrokerageMandates([]);setAdminBrokerageViewings([]);setAdminBrokerageOffers([]);setAdminBrokerageDeals([]);setAdminBrokerageCommissions([]);setAdminAuditLogs([])
    void Promise.all([
      supabase.from('service_requests').select('id,project_id,subject,service_type,status,responsibility_owner,assigned_user_id,estimated_cost,currency,target_date,created_at').order('created_at',{ascending:false}).limit(30),
      supabase.from('projects').select('id,project_code,title_ar,title_en,status,google_maps_url,created_at').order('created_at',{ascending:false}).limit(30),
      supabase.from('bookings').select('id,client_user_id,starts_at,duration_minutes,session_amount,currency,booking_status,payment_status,created_at').order('created_at',{ascending:false}).limit(30),
      supabase.from('payments').select('id,booking_id,payer_user_id,amount,currency,reference_text,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('expert_profiles').select('id,headline_ar,headline_en,approval_status,public_visible,experience_years').order('created_at',{ascending:false}).limit(30),
      supabase.from('brokerage_cases').select('id,property_id,client_user_id,assigned_to,request_type,requirements,status,created_at,updated_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('brokerage_mandates').select('id,property_id,client_user_id,mandate_type,exclusivity,commission_basis,commission_value,start_date,end_date,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('brokerage_viewings').select('id,case_id,scheduled_at,location_notes,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('brokerage_offers').select('id,case_id,amount,currency,terms_ar,terms_en,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('brokerage_deals').select('id,case_id,agreed_amount,currency,closed_at,agreement_reference,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('brokerage_commissions').select('id,deal_id,commission_amount,currency,due_date,status,created_at').order('created_at',{ascending:false}).limit(50),
      supabase.from('audit_logs').select('id,actor_user_id,action,table_name,record_id,occurred_at').order('occurred_at',{ascending:false}).limit(50),
      supabase.from('industrial_properties').select('id,reference_code,title_ar,title_en,property_type,transaction_type,governorate,city,industrial_zone,address_text,google_maps_url,plot_number,block_number,plot_length_m,plot_width_m,building_height_m,clear_height_m,building_structure_type,electrical_capacity_kva,electrical_connection_status,water_status,drainage_status,natural_gas_status,telecom_status,fire_safety_status,fire_safety_notes,ownership_status,ownership_reference,building_permit_status,building_permit_reference,land_area_sqm,built_area_sqm,asking_price,currency,description_ar,description_en,verification_status,listing_status,license_status,license_expiry_date,created_at').order('created_at',{ascending:false}).limit(100),
    ]).then(async ([requests,projects,bookings,payments,expertRows,brokerageCases,mandates,viewings,offers,deals,commissions,auditLogs,propertyRows]) => {
      if (!live) return
      let requestRows=requests.data
      let requestError=requests.error
      if(requestError && (requestError.code==='42703'||requestError.code==='PGRST204')) {
        const legacyRequests=await supabase!.from('service_requests')
          .select('id,subject,service_type,status,created_at')
          .order('created_at',{ascending:false}).limit(30)
        if(!legacyRequests.error) {
          requestRows=legacyRequests.data?.map(item=>({
            ...item,
            project_id:null,
            responsibility_owner:'deferred',
            assigned_user_id:null,
            estimated_cost:null,
            currency:'EGP',
            target_date:null,
          }))??null
          requestError=null
        }
      }
      if (!live) return
      const failed = [requestError,projects.error,bookings.error,payments.error,expertRows.error,brokerageCases.error,mandates.error,viewings.error,offers.error,deals.error,commissions.error,auditLogs.error,propertyRows.error].some(Boolean)
      if (failed) {
        setNotice(isAr ? 'تعذر تحميل بعض بيانات لوحة الإدارة. راجع صلاحيات الجداول وسجل الأخطاء.' : 'Some admin data could not be loaded. Review table permissions and error logs.')
      }
      setAdminRequests(requestRows||[]);setAdminProjects(projects.data||[])
      setAdminBookings(bookings.data||[]);setAdminPayments(payments.data||[]);setAdminExperts(expertRows.data||[])
      setAdminBrokerageCases(brokerageCases.data||[]);setAdminBrokerageMandates(mandates.data||[])
      setAdminBrokerageViewings(viewings.data||[]);setAdminBrokerageOffers(offers.data||[])
      setAdminBrokerageDeals(deals.data||[]);setAdminBrokerageCommissions(commissions.data||[])
      setAdminAuditLogs(auditLogs.data||[]);setAdminProperties(propertyRows.data||[])
      setAdminLoading(false)
    }).catch(() => {
      if (live) {
        setAdminLoading(false)
        setNotice(isAr ? 'تعذر تحميل لوحة الإدارة.' : 'Could not load the admin dashboard.')
      }
    })
    return () => { live = false }
  },[session,section,adminAccess,isAr])

  const filteredDictionary = useMemo(() => dictionaryRows.filter(item => (item.term_ar+' '+item.term_en+' '+(item.definition_ar||'')+' '+(item.definition_en||'')+' '+item.domain).toLowerCase().includes(dictionaryQuery.toLowerCase())),[dictionaryRows,dictionaryQuery])

  const filteredProperties = useMemo(() => properties.filter(p => {
    const text = `${p.reference_code} ${p.title_ar} ${p.title_en} ${p.city} ${p.governorate}`.toLowerCase()
    return text.includes(query.toLowerCase())
  }),[properties,query])

  const adminQueueStatuses = useMemo(() => Array.from(new Set([...adminRequests,...adminProjects].map(item=>item.status).filter(Boolean))).sort(),[adminRequests,adminProjects])

  const filteredAdminRequests = useMemo(() => adminRequests.filter(item => {
    const haystack = `${item.subject||''} ${item.service_type||''} ${item.status||''}`.toLowerCase()
    return (adminQueueStatus==='all'||item.status===adminQueueStatus) && haystack.includes(adminQueueQuery.trim().toLowerCase())
  }),[adminRequests,adminQueueQuery,adminQueueStatus])
  const filteredAdminProjects = useMemo(() => adminProjects.filter(item => {
    const haystack = `${item.project_code||''} ${item.title_ar||''} ${item.title_en||''} ${item.status||''}`.toLowerCase()
    return (adminQueueStatus==='all'||item.status===adminQueueStatus) && haystack.includes(adminQueueQuery.trim().toLowerCase())
  }),[adminProjects,adminQueueQuery,adminQueueStatus])

  function go(id:Section) { if(id!==section)setSectionHistory(history=>[...history,section]); setSection(id); setQuery(''); setNotice(''); setMobileMoreOpen(false) }
  function goBack() { const previous=sectionHistory[sectionHistory.length-1]||'overview'; setSectionHistory(history=>history.slice(0,-1)); setSection(previous); setQuery(''); setNotice('') }
  function closeAuth() {
    setAuthOpen(false);setContinueAfterAuth(false);setContinueToPropertyCase(false)
  }

  function requestLogin(kind='general') {
    setServiceType(kind)
    if (!session?.user?.id && guestPreview) { setRequestOpen(true); return }
    if (!session?.user?.id) {
      setContinueAfterAuth(true)
      setAuthMode('signin')
      setAuthMessage(t.loginGate)
      setAuthOpen(true)
      return
    }
    setRequestOpen(true)
  }

  async function requestPasswordReset() {
    if (!supabase) { setAuthMessage(isAr?'استعادة كلمة المرور غير متاحة قبل إعداد الاتصال الآمن.':'Password recovery is unavailable until secure authentication is configured.'); return }
    if (!authEmail.trim()) { setAuthMessage(isAr?'أدخل بريدك الإلكتروني أولاً لإرسال رابط الاستعادة.':'Enter your email first so we can send a recovery link.'); return }
    setAuthBusy(true); setAuthMessage('')
    try {
      const {error} = await supabase.auth.resetPasswordForEmail(authEmail.trim(), {redirectTo:window.location.origin})
      if (error) throw error
      setAuthMessage(isAr?'إذا كان البريد مسجلاً، فستصلك رسالة تتضمن رابط استعادة كلمة المرور.':'If the email is registered, a password recovery link will be sent.')
    } catch {
      setAuthMessage(isAr?'تعذر إرسال رابط الاستعادة. تحقق من إعدادات البريد وحاول لاحقاً.':'Could not send the recovery link. Check email configuration and try again.')
    } finally { setAuthBusy(false) }
  }

  async function submitAuth(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supabase) { setAuthMessage(isAr?'الربط بقاعدة EGID0 غير مهيأ في بيئة التشغيل.':'EGID0 connection is not configured in this runtime.'); return }
    if (authMode==='signup') {
      const passwordPolicy = evaluatePasswordPolicy(authPassword)
      if (!passwordPolicy.valid) {
        setAuthMessage(isAr
          ? 'كلمة المرور يجب أن تكون 12 حرفًا على الأقل، وتحتوي على حرف إنجليزي كبير وصغير ورقم ورمز خاص.'
          : 'Password must be at least 12 characters and include an uppercase letter, a lowercase letter, a number, and a symbol.')
        return
      }
    }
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
          if (continueToPropertyCase) setPropertyCaseOpen(true)
          setContinueAfterAuth(false);setContinueToPropertyCase(false)
        } else {
          setAuthMessage(isAr?'تم إنشاء طلب التسجيل. تحقق من بريدك الإلكتروني لتأكيد الحساب ثم سجّل الدخول.':'Registration started. Check your email to confirm the account, then sign in.')
        }
      } else {
        const {data,error} = await supabase.auth.signInWithPassword({email:authEmail.trim(),password:authPassword})
        if (error) throw error
        setSession(data.session)
        setAuthOpen(false)
        if (continueAfterAuth) setRequestOpen(true)
        if (continueToPropertyCase) setPropertyCaseOpen(true)
        setContinueAfterAuth(false);setContinueToPropertyCase(false)
      }
    } catch {
      setAuthMessage(isAr?'تعذر إتمام العملية. راجع البريد وكلمة المرور أو إعدادات تأكيد البريد.':'Unable to complete the request. Check your email, password, and email-confirmation settings.')
    } finally { setAuthBusy(false) }
  }

  async function adminUpdate(table:'service_requests'|'projects'|'expert_profiles',id:string,expectedStatus:string,patch:Record<string,unknown>) {
    if(!supabase || !adminAccess || !id || !expectedStatus)return
    const statusColumn=table==='expert_profiles'?'approval_status':'status'
    const {data,error}=await supabase.from(table).update(patch).eq('id',id).eq(statusColumn,expectedStatus).select('id').maybeSingle()
    if(error){setNotice(isAr?'تعذر حفظ التحديث الإداري.':'Admin update failed.');return}
    if(!data){setNotice(isAr?'تغيرت الحالة بالفعل؛ حدّث لوحة الإدارة قبل اتخاذ إجراء جديد.':'The record changed elsewhere. Refresh the admin dashboard before taking another action.');return}
    if(table==='service_requests')setAdminRequests(items=>items.map(x=>x.id===id?{...x,...patch}:x))
    if(table==='projects')setAdminProjects(items=>items.map(x=>x.id===id?{...x,...patch}:x))
    if(table==='expert_profiles')setAdminExperts(items=>items.map(x=>x.id===id?{...x,...patch}:x))
    setNotice(isAr?'تم حفظ التحديث.':'Update saved.')
  }

  async function submitExpertProfile(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إرسال طلب خبير من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if (!supabase || !session?.user?.id) return
    const years=expertYears.trim()===''?null:Number(expertYears)
    if (years!==null && (!Number.isInteger(years)||years<0||years>70)) {
      setNotice(isAr?'أدخل عدد سنوات خبرة صحيحًا.':'Enter a valid number of experience years.')
      return
    }
    setExpertBusy(true)
    try {
      const {data,error}=await supabase.from('expert_profiles').insert({
        user_id:session.user.id,
        headline_ar:expertHeadlineAr.trim(),
        headline_en:expertHeadlineEn.trim()||null,
        biography_ar:expertBioAr.trim(),
        biography_en:expertBioEn.trim()||null,
        specialties:expertSpecialties.split(/[،,]/).map(x=>x.trim()).filter(Boolean).slice(0,12),
        experience_years:years,
        approval_status:'pending',
        public_visible:false,
      }).select('id,headline_ar,headline_en,approval_status,public_visible').single()
      if(error) throw error
      setMyExpertProfile(data);setExpertOpen(false)
      setNotice(isAr?'تم استلام طلب الانضمام كخبير. لن يظهر الملف للعامة قبل اعتماد الإدارة.':'Expert application received. Your profile remains private until approved by management.')
    } catch {
      setNotice(isAr?'تعذر إرسال الطلب. قد يكون لديك طلب انضمام سابق قيد المراجعة.':'Could not submit the application. You may already have a pending expert profile.')
    } finally {setExpertBusy(false)}
  }

  async function submitProject(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إرسال مشروع من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if (!supabase || !session?.user?.id) return
    if(projectGoogleMapsUrl.trim() && !isGoogleMapsUrl(projectGoogleMapsUrl)){setNotice(isAr?'رابط خرائط Google غير صالح. استخدم رابط HTTPS مباشرًا من Google Maps.':'Invalid Google Maps link. Use a direct HTTPS link from Google Maps.');return}
    setProjectBusy(true)
    try {
      const {data,error}=await supabase.from('projects').insert({
        client_user_id:session.user.id,
        title_ar:projectTitleAr.trim(),
        title_en:projectTitleEn.trim() || null,
        project_type:projectType,
        google_maps_url:projectGoogleMapsUrl.trim() || null,
        status:'submitted',
        metadata:{description:projectDescription.trim(),submitted_language:lang},
      }).select('id,project_code,title_ar,title_en,project_type,status,google_maps_url,created_at').single()
      if(error) throw error
      if(data)setMyProjects(current=>[data,...current])
      setProjectOpen(false);setProjectTitleAr('');setProjectTitleEn('');setProjectDescription('');setProjectGoogleMapsUrl('')
      setNotice(isAr?'تم تسجيل ملف المشروع وإرساله للمراجعة.':'Project file submitted for review.')
    } catch {
      setNotice(isAr?'تعذر إنشاء ملف المشروع. تحقق من الاتصال وصلاحيات الحساب.':'Could not create the project file. Check connection and permissions.')
    } finally {setProjectBusy(false)}
  }

  async function submitPayment(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إرسال بيانات تحويل من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if (!supabase || !session?.user?.id || !paymentBooking) return
    const amount=Number(paymentBooking.session_amount)
    if (!Number.isFinite(amount) || amount<=0 || !paymentReference.trim()) {
      setNotice(isAr?'لا يمكن إرسال التحويل قبل تحديد قيمة الجلسة وإدخال مرجع التحويل.':'A session amount and transfer reference are required.')
      return
    }
    setPaymentBusy(true)
    try {
      const {data,error}=await supabase.from('payments').insert({
        booking_id:paymentBooking.id,
        payer_user_id:session.user.id,
        amount,
        currency:paymentBooking.currency||'EGP',
        payment_method:'bank_transfer',
        reference_text:paymentReference.trim(),
        status:'submitted',
      }).select('id,booking_id,amount,currency,reference_text,status,created_at').single()
      if(error) throw error
      setMyPayments(current=>[data,...current])
      setPaymentOpen(false);setPaymentBooking(null);setPaymentReference('')
      setNotice(isAr?'تم استلام بيانات التحويل. الحجز غير مؤكد حتى مراجعة الإدارة.':'Transfer details received. The booking remains unconfirmed pending management review.')
    } catch {
      setNotice(isAr?'تعذر إرسال بيانات التحويل. تحقق من الاتصال أو وجود طلب تحويل سابق.':'Could not submit transfer details. Check the connection or whether a transfer was already submitted.')
    } finally {setPaymentBusy(false)}
  }

  async function adminSetBookingAmount(id:string) {
    if(!supabase || !adminAccess)return
    const raw=bookingAmountDrafts[id]||''
    const amount=Number(raw)
    if(!Number.isFinite(amount)||amount<=0){setNotice(isAr?'أدخل قيمة جلسة صحيحة أكبر من صفر.':'Enter a valid session amount greater than zero.');return}
    const {error}=await supabase.from('bookings').update({session_amount:amount,currency:'EGP'}).eq('id',id)
    if(error){setNotice(isAr?'تعذر حفظ قيمة الجلسة.':'Could not save the session amount.');return}
    setAdminBookings(rows=>rows.map(row=>row.id===id?{...row,session_amount:amount,currency:'EGP'}:row))
    setNotice(isAr?'تم تحديد قيمة الجلسة. يمكن للعميل الآن إرسال مرجع التحويل.':'Session amount saved. The client can now submit the transfer reference.')
  }

  async function adminReviewPayment(payment:any,status:'verified'|'rejected') {
    if(!supabase || !adminAccess || !session?.user?.id)return
    const {error}=await supabase.from('payments').update({status,verified_by:status==='verified'?session.user.id:null,verified_at:status==='verified'?new Date().toISOString():null}).eq('id',payment.id)
    if(error){setNotice(isAr?'تعذر تحديث حالة التحويل.':'Could not update transfer status.');return}
    setAdminPayments(rows=>rows.map(row=>row.id===payment.id?{...row,status}:row))
    setNotice(isAr?(status==='verified'?'تم اعتماد سجل التحويل. يلزم تنفيذ إجراء تأكيد الحجز بشكل منفصل.':'تم رفض بيانات التحويل.'):(status==='verified'?'Transfer record verified. Booking confirmation remains a separate action.':'Transfer details rejected.'))
  }

  async function adminConfirmBooking(booking:any) {
    const hasVerifiedTransfer=adminPayments.some(payment=>payment.booking_id===booking.id && payment.status==='verified')
    if(!supabase || !adminAccess || !hasVerifiedTransfer || booking.booking_status==='confirmed')return
    const {error}=await supabase.from('bookings').update({payment_status:'verified',booking_status:'confirmed'}).eq('id',booking.id)
    if(error){setNotice(isAr?'تعذر تأكيد الحجز.':'Could not confirm booking.');return}
    setAdminBookings(rows=>rows.map(row=>row.id===booking.id?{...row,payment_status:'verified',booking_status:'confirmed'}:row))
    setNotice(isAr?'تم تأكيد الحجز بعد التحقق من سجل التحويل.':'Booking confirmed after the transfer record was verified.')
  }

  async function submitBooking(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إنشاء حجز من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if (!supabase || !session?.user?.id) return
    const selectedDate=new Date(bookingStartsAt)
    if (!bookingStartsAt || Number.isNaN(selectedDate.getTime()) || selectedDate.getTime()<=Date.now()) {
      setNotice(isAr?'اختر موعدًا مستقبليًا صالحًا.':'Choose a valid future date and time.')
      return
    }
    setBookingBusy(true)
    try {
      const {data,error}=await supabase.rpc('create_booking_atomic',{
        p_starts_at:selectedDate.toISOString(),
        p_duration_minutes:60,
        p_expert_user_id:null,
        p_service_type:'consultation',
        p_resource_key:'egid_consultation',
        p_commission_rate:15,
      })
      if(error) throw error
      const booking=Array.isArray(data)?data[0]:data
      if(booking)setMyBookings(current=>[{...booking,created_at:booking.created_at||new Date().toISOString()},...current])
      setBookingOpen(false);setBookingStartsAt('')
      setNotice(isAr?'تم إرسال طلب الحجز. يظل غير مؤكد حتى مراجعة الإدارة للتحويل البنكي.':'Booking request submitted. It remains unconfirmed until management verifies the bank transfer.')
    } catch (error:any) {
      const missingAtomicRpc=error?.code==='PGRST202'||error?.code==='42883'||/create_booking_atomic.*(not found|schema cache)/i.test(error?.message||'')
      setNotice(missingAtomicRpc?(isAr?'إنشاء الحجز الآمن غير مفعّل على قاعدة البيانات بعد. يلزم تطبيق ترحيل Booking Concurrency على Staging أولاً؛ لم نستخدم إدراجًا مباشرًا قد يسمح بتضارب المواعيد.':'Atomic booking is not enabled in the database yet. Apply the Booking Concurrency migration to Staging first; no direct insert fallback was used.'):(isAr?'تعذر إرسال طلب الحجز. تحقق من الاتصال وصلاحيات الحساب.':'Could not submit booking. Check connection and permissions.'))
    } finally {setBookingBusy(false)}
  }

  function openPropertyCase(property:Property|null=null) {
    setSelectedProperty(property)
    setPropertyCaseType(property?.transaction_type==='lease'?'lease':'buy')
    setPropertyBudgetMin('');setPropertyBudgetMax('');setPropertyCaseNotes('')
    setPropertyActivity('');setPropertyPreferredCity('');setPropertyAreaMin('');setPropertyAreaMax('');setPropertyPowerNeed('');setPropertyLicenseNeed('any');setPropertyTargetTimeline('flexible')
    if(!session?.user?.id && !guestPreview){setContinueAfterAuth(false);setContinueToPropertyCase(true);setAuthMode('signin');setAuthMessage(t.loginGate);setAuthOpen(true);return}
    setContinueToPropertyCase(false);setPropertyCaseOpen(true)
  }

  async function submitBrokerageCase(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إرسال طلب وساطة من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if(!supabase || !session?.user?.id)return
    const min=propertyBudgetMin.trim()===''?null:Number(propertyBudgetMin)
    const max=propertyBudgetMax.trim()===''?null:Number(propertyBudgetMax)
    if((min!==null && (!Number.isFinite(min)||min<0)) || (max!==null && (!Number.isFinite(max)||max<0)) || (min!==null && max!==null && min>max)){
      setNotice(isAr?'راجع حدود الميزانية؛ الحد الأدنى لا يجوز أن يتجاوز الحد الأقصى.':'Check the budget range; minimum cannot exceed maximum.');return
    }
    const areaMin=propertyAreaMin.trim()===''?null:Number(propertyAreaMin)
    const areaMax=propertyAreaMax.trim()===''?null:Number(propertyAreaMax)
    if((areaMin!==null&&(!Number.isFinite(areaMin)||areaMin<=0))||(areaMax!==null&&(!Number.isFinite(areaMax)||areaMax<=0))||(areaMin!==null&&areaMax!==null&&areaMin>areaMax)){
      setNotice(isAr?'راجع نطاق المساحة؛ يجب أن تكون القيم موجبة والحد الأدنى لا يتجاوز الحد الأقصى.':'Check the area range; values must be positive and minimum cannot exceed maximum.');return
    }
    const powerNeed=propertyPowerNeed.trim()===''?null:Number(propertyPowerNeed)
    if(powerNeed!==null&&(!Number.isFinite(powerNeed)||powerNeed<=0)){
      setNotice(isAr?'القدرة الكهربائية المطلوبة يجب أن تكون رقمًا موجبًا.':'Required electrical capacity must be a positive number.');return
    }
    setPropertyCaseBusy(true)
    try{
      const {data,error}=await supabase.from('brokerage_cases').insert({
        property_id:selectedProperty?.id||null,
        client_user_id:session.user.id,
        request_type:propertyCaseType,
        status:'new',
        requirements:{property_reference:selectedProperty?.reference_code||null,property_title_ar:selectedProperty?.title_ar||null,property_title_en:selectedProperty?.title_en||null,budget_min:min,budget_max:max,currency:'EGP',industrial_activity:propertyActivity.trim()||null,preferred_city:propertyPreferredCity.trim()||null,area_min_sqm:areaMin,area_max_sqm:areaMax,electrical_capacity_need_kva:powerNeed,license_requirement:propertyLicenseNeed,target_timeline:propertyTargetTimeline,notes:propertyCaseNotes.trim()||null,submitted_language:lang}
      }).select('id,property_id,request_type,requirements,status,created_at').single()
      if(error)throw error
      if(data)setMyBrokerageCases(rows=>[data,...rows])
      setPropertyCaseOpen(false);setSelectedProperty(null)
      setNotice(isAr?'تم استلام طلب الوساطة العقارية. ستتواصل إدارة EGID بعد المراجعة الأولية.':'Your brokerage request has been received. EGID will follow up after initial review.')
    }catch{
      setNotice(isAr?'تعذر تسجيل طلب الوساطة. تحقق من الاتصال وصلاحيات الحساب.':'Could not submit the brokerage request. Check the connection and account permissions.')
    }finally{setPropertyCaseBusy(false)}
  }

  function openPropertyEditor(item:any=null) {
    setEditingPropertyId(item?.id||null)
    setPropertyDraft({reference_code:item?.reference_code||'',title_ar:item?.title_ar||'',title_en:item?.title_en||'',property_type:item?.property_type||'factory',transaction_type:item?.transaction_type||'sale',governorate:item?.governorate||'',city:item?.city||'',industrial_zone:item?.industrial_zone||'',address_text:item?.address_text||'',google_maps_url:item?.google_maps_url||'',plot_number:item?.plot_number||'',block_number:item?.block_number||'',plot_length_m:item?.plot_length_m==null?'':String(item.plot_length_m),plot_width_m:item?.plot_width_m==null?'':String(item.plot_width_m),building_height_m:item?.building_height_m==null?'':String(item.building_height_m),clear_height_m:item?.clear_height_m==null?'':String(item.clear_height_m),building_structure_type:item?.building_structure_type||'unknown',electrical_capacity_kva:item?.electrical_capacity_kva==null?'':String(item.electrical_capacity_kva),electrical_connection_status:item?.electrical_connection_status||'unknown',water_status:item?.water_status||'unknown',drainage_status:item?.drainage_status||'unknown',natural_gas_status:item?.natural_gas_status||'unknown',telecom_status:item?.telecom_status||'unknown',fire_safety_status:item?.fire_safety_status||'unknown',fire_safety_notes:item?.fire_safety_notes||'',ownership_status:item?.ownership_status||'unknown',ownership_reference:item?.ownership_reference||'',building_permit_status:item?.building_permit_status||'unknown',building_permit_reference:item?.building_permit_reference||'',land_area_sqm:item?.land_area_sqm==null?'':String(item.land_area_sqm),built_area_sqm:item?.built_area_sqm==null?'':String(item.built_area_sqm),asking_price:item?.asking_price==null?'':String(item.asking_price),currency:item?.currency||'EGP',description_ar:item?.description_ar||'',description_en:item?.description_en||'',verification_status:item?.verification_status||'pending',listing_status:item?.listing_status||'draft',license_status:item?.license_status||'under_review',license_expiry_date:item?.license_expiry_date||''})
    setPropertyEditorOpen(true)
  }

  async function adminSaveProperty(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(!supabase || !adminAccess || !session?.user?.id)return
    const land=propertyDraft.land_area_sqm.trim()===''?null:Number(propertyDraft.land_area_sqm)
    const built=propertyDraft.built_area_sqm.trim()===''?null:Number(propertyDraft.built_area_sqm)
    const price=propertyDraft.asking_price.trim()===''?null:Number(propertyDraft.asking_price)
    const dimensions=['plot_length_m','plot_width_m','building_height_m','clear_height_m','electrical_capacity_kva'] as const
    const dimensionValues=Object.fromEntries(dimensions.map(key=>[key,propertyDraft[key].trim()===''?null:Number(propertyDraft[key])])) as Record<typeof dimensions[number],number|null>
    if(Object.values(dimensionValues).some(value=>value!==null&&(!Number.isFinite(value)||value<=0))){setNotice(isAr?'راجع الأبعاد والقدرة الكهربائية؛ يجب أن تكون القيم أرقامًا موجبة.':'Dimensions and electrical capacity must be positive numbers.');return}
    if((land!==null&&(!Number.isFinite(land)||land<=0))||(built!==null&&(!Number.isFinite(built)||built<0))||(price!==null&&(!Number.isFinite(price)||price<0))){setNotice(isAr?'راجع المساحات والقيمة؛ يجب أن تكون أرقامًا صحيحة غير سالبة.':'Check areas and price; values must be valid non-negative numbers.');return}
    if(propertyDraft.google_maps_url.trim() && !isGoogleMapsUrl(propertyDraft.google_maps_url)){setNotice(isAr?'رابط خرائط Google غير صالح. استخدم رابط HTTPS مباشرًا من Google Maps.':'Invalid Google Maps link. Use a direct HTTPS link from Google Maps.');return}
    if(propertyDraft.listing_status==='active' && propertyDraft.verification_status!=='verified'){setNotice(isAr?'لا يمكن نشر العقار قبل اعتماد التحقق.':'A listing cannot be published before verification is approved.');return}
    setPropertySaving(true)
    const payload={reference_code:propertyDraft.reference_code.trim()||null,title_ar:propertyDraft.title_ar.trim(),title_en:propertyDraft.title_en.trim()||null,property_type:propertyDraft.property_type,transaction_type:propertyDraft.transaction_type,governorate:propertyDraft.governorate.trim()||null,city:propertyDraft.city.trim()||null,industrial_zone:propertyDraft.industrial_zone.trim()||null,address_text:propertyDraft.address_text.trim()||null,google_maps_url:propertyDraft.google_maps_url.trim()||null,plot_number:propertyDraft.plot_number.trim()||null,block_number:propertyDraft.block_number.trim()||null,...dimensionValues,building_structure_type:propertyDraft.building_structure_type,electrical_connection_status:propertyDraft.electrical_connection_status,water_status:propertyDraft.water_status,drainage_status:propertyDraft.drainage_status,natural_gas_status:propertyDraft.natural_gas_status,telecom_status:propertyDraft.telecom_status,fire_safety_status:propertyDraft.fire_safety_status,fire_safety_notes:propertyDraft.fire_safety_notes.trim()||null,ownership_status:propertyDraft.ownership_status,ownership_reference:propertyDraft.ownership_reference.trim()||null,building_permit_status:propertyDraft.building_permit_status,building_permit_reference:propertyDraft.building_permit_reference.trim()||null,land_area_sqm:land,built_area_sqm:built,asking_price:price,currency:propertyDraft.currency,description_ar:propertyDraft.description_ar.trim()||null,description_en:propertyDraft.description_en.trim()||null,verification_status:propertyDraft.verification_status,listing_status:propertyDraft.listing_status,license_status:propertyDraft.license_status,license_expiry_date:propertyDraft.license_expiry_date||null,updated_at:new Date().toISOString()}
    try{
      const query=editingPropertyId?supabase.from('industrial_properties').update(payload).eq('id',editingPropertyId):supabase.from('industrial_properties').insert({...payload,created_by:session.user.id})
      const {data,error}=await query.select('id,reference_code,title_ar,title_en,property_type,transaction_type,governorate,city,industrial_zone,address_text,google_maps_url,plot_number,block_number,plot_length_m,plot_width_m,building_height_m,clear_height_m,building_structure_type,electrical_capacity_kva,electrical_connection_status,water_status,drainage_status,natural_gas_status,telecom_status,fire_safety_status,fire_safety_notes,ownership_status,ownership_reference,building_permit_status,building_permit_reference,land_area_sqm,built_area_sqm,asking_price,currency,description_ar,description_en,verification_status,listing_status,license_status,license_expiry_date,created_at').single()
      if(error)throw error
      setAdminProperties(rows=>editingPropertyId?rows.map(row=>row.id===editingPropertyId?data:row):[data,...rows])
      setProperties(rows=>{const next=rows.filter(row=>row.id!==data.id && row.reference_code!==data.reference_code);return data.listing_status==='active'&&data.verification_status==='verified'?[data,...next]:next})
      setPropertyEditorOpen(false);setNotice(isAr?'تم حفظ سجل العقار. حالة النشر تخضع لاعتماد التحقق.':'Property record saved. Publication remains gated by verification.')
    }catch{setNotice(isAr?'تعذر حفظ العقار. تحقق من البيانات والصلاحيات أو من تكرار كود المرجع.':'Could not save the property. Check fields, permissions, or duplicate reference code.')}
    finally{setPropertySaving(false)}
  }

  async function adminQualifyBrokerageCase(item:any) {
    if(!supabase || !adminAccess || item.status!=='new')return
    // Compare-and-set: only the first administrator may qualify a still-new case.
    const {data,error}=await supabase.from('brokerage_cases')
      .update({status:'qualified'})
      .eq('id',item.id)
      .eq('status','new')
      .select('id,status')
      .maybeSingle()
    if(error){setNotice(isAr?'تعذر تحديث ملف الوساطة.':'Could not update the brokerage case.');return}
    if(!data){
      setNotice(isAr?'تغيرت حالة ملف الوساطة بالفعل أو لم يعد متاحًا. حدّث لوحة الإدارة.':'This case has already changed or is no longer available. Refresh the admin dashboard.')
      return
    }
    setAdminBrokerageCases(rows=>rows.map(row=>row.id===data.id?{...row,status:data.status}:row))
    setNotice(isAr?'تم تأهيل طلب الوساطة للمتابعة.':'Brokerage case qualified for follow-up.')
  }

  async function adminCreateBrokerageMandate(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if(!supabase || !adminAccess || !session?.user?.id || mandateSaving)return
    const clientUserId=mandateDraft.client_user_id.trim()
    const uuidPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
    if(!uuidPattern.test(clientUserId)){
      setNotice(isAr?'أدخل معرّف عميل صحيحًا بصيغة UUID.':'Enter a valid client UUID.')
      return
    }
    const property=adminProperties.find(row=>row.id===mandateDraft.property_id)
    if(!property || property.verification_status!=='verified'){
      setNotice(isAr?'لا يمكن إعداد تكليف إلا لعقار تم اعتماد التحقق منه.':'A draft mandate requires a property with verified status.')
      return
    }
    if(mandateDraft.start_date && mandateDraft.end_date && mandateDraft.end_date<mandateDraft.start_date){
      setNotice(isAr?'تاريخ الانتهاء لا يجوز أن يسبق تاريخ البداية.':'The end date cannot precede the start date.')
      return
    }
    let commissionValue:number|null=null
    if(mandateDraft.commission_basis==='percentage'){
      commissionValue=Number(mandateDraft.commission_value)
      if(!Number.isFinite(commissionValue)||commissionValue<=0||commissionValue>100){
        setNotice(isAr?'أدخل نسبة عمولة أكبر من صفر ولا تتجاوز 100%.':'Enter a commission percentage greater than 0 and no more than 100%.')
        return
      }
    }
    setMandateSaving(true)
    try{
      const [profile,clientRole]=await Promise.all([
        supabase.from('profiles').select('id').eq('id',clientUserId).eq('account_status','active').maybeSingle(),
        supabase.from('user_roles').select('user_id').eq('user_id',clientUserId).eq('role','client').limit(1).maybeSingle(),
      ])
      if(profile.error || clientRole.error)throw new Error('client_lookup_failed')
      if(!profile.data || !clientRole.data){
        setNotice(isAr?'يجب أن يكون العميل حسابًا نشطًا وله دور عميل معتمد.':'The client must have an active account and an explicit client role.')
        return
      }
      const {data,error}=await supabase.from('brokerage_mandates').insert({
        property_id:property.id,
        client_user_id:clientUserId,
        mandate_type:mandateDraft.mandate_type,
        exclusivity:mandateDraft.exclusivity,
        commission_basis:mandateDraft.commission_basis,
        commission_value:commissionValue,
        start_date:mandateDraft.start_date||null,
        end_date:mandateDraft.end_date||null,
        status:'draft',
      }).select('id,property_id,client_user_id,mandate_type,exclusivity,commission_basis,commission_value,start_date,end_date,status,created_at').single()
      if(error)throw error
      setAdminBrokerageMandates(rows=>[data,...rows])
      setMandateDraft(current=>({...current,client_user_id:'',commission_value:'',start_date:'',end_date:''}))
      setNotice(isAr?'تم إنشاء مسودة التكليف. لا تصبح سارية قبل مراجعة المستندات واعتمادها.':'Mandate draft created. It is not active until its documents are reviewed and approved.')
    }catch{
      setNotice(isAr?'تعذر إنشاء مسودة التكليف. راجع صلاحيات الحساب والبيانات.':'Could not create the mandate draft. Check account permissions and input data.')
    }finally{
      setMandateSaving(false)
    }
  }

  async function adminAssignBrokerageCase(event:FormEvent<HTMLFormElement>,item:any) {
    event.preventDefault()
    if(!supabase || !adminAccess || !session?.user?.id)return
    const brokerUserId=(adminAssigneeDrafts[item.id]??item.assigned_to??'').trim()
    const supervisorUserId=(adminSupervisorDrafts[item.id]??'').trim()
    const reason=(adminAssignmentReasonDrafts[item.id]??'').trim()
    const uuidPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
    if(!uuidPattern.test(brokerUserId)||!uuidPattern.test(supervisorUserId)){
      setNotice(isAr?'أدخل معرّف الوسيط ومعرّف المشرف بصيغة UUID صحيحة.':'Enter valid UUIDs for both the brokerage agent and direct supervisor.')
      return
    }
    if(brokerUserId===supervisorUserId){
      setNotice(isAr?'يجب أن يكون الوسيط والمشرف شخصين مختلفين.':'The brokerage agent and direct supervisor must be different people.')
      return
    }
    if(reason.length<8){
      setNotice(isAr?'اكتب سبب الإسناد (8 أحرف على الأقل).':'Enter an assignment reason of at least 8 characters.')
      return
    }
    const {error}=await supabase.rpc('assign_brokerage_case',{
      p_case_id:item.id,
      p_broker_user_id:brokerUserId,
      p_supervisor_user_id:supervisorUserId,
      p_reason:reason,
      p_expected_broker_user_id:item.assigned_to??null,
    })
    if(error){
      setNotice(isAr?'تعذر الإسناد. تحقق من تطبيق ترحيل الصلاحيات واعتماد الوسيط والمشرف، ثم حدّث السجل.':'Assignment failed. Verify the role-scope migration is applied and both users have approved roles, then refresh the case.')
      return
    }
    setAdminBrokerageCases(rows=>rows.map(row=>row.id===item.id?{...row,assigned_to:brokerUserId}:row))
    setAdminAssigneeDrafts(rows=>({...rows,[item.id]:brokerUserId}))
    setAdminAssignmentReasonDrafts(rows=>({...rows,[item.id]:''}))
    setNotice(isAr?'تم إسناد الملف إلى الوسيط مع تسجيل المشرف البشري المباشر.':'Case assigned to the brokerage agent with its direct human supervisor recorded.')
  }

  async function adminScheduleBrokerageViewing(event:FormEvent<HTMLFormElement>,caseId:string) {
    event.preventDefault()
    if(!supabase || !adminAccess || !session?.user?.id)return
    const form=event.currentTarget
    const values=new FormData(form)
    const scheduledAt=String(values.get('scheduled_at')||'')
    const locationNotes=String(values.get('location_notes')||'').trim()
    const parsedDate=new Date(scheduledAt)
    if(!scheduledAt || Number.isNaN(parsedDate.getTime()) || parsedDate.getTime()<=Date.now()){
      setNotice(isAr?'اختر موعد معاينة صحيحًا في المستقبل.':'Choose a valid future viewing date and time.')
      return
    }
    const submit=form.querySelector('button[type="submit"]') as HTMLButtonElement|null
    if(submit)submit.disabled=true
    try{
      const {data,error}=await supabase.from('brokerage_viewings').insert({
        case_id:caseId,scheduled_at:parsedDate.toISOString(),
        location_notes:locationNotes||null,status:'scheduled',created_by:session.user.id
      }).select('id,case_id,scheduled_at,location_notes,status,created_at').single()
      if(error)throw error
      setAdminBrokerageViewings(rows=>[data,...rows])
      form.reset()
      setNotice(isAr?'تم تسجيل موعد المعاينة.':'Property viewing scheduled.')
    }catch{
      setNotice(isAr?'تعذر تسجيل المعاينة. تحقق من صلاحيات الإدارة والبيانات.':'Could not schedule the viewing. Check admin permissions and the submitted details.')
    }finally{if(submit)submit.disabled=false}
  }

  async function adminUpdateBrokerageViewing(item:any,nextStatus:string) {
    const allowed:Record<string,string[]>={scheduled:['completed','cancelled','no_show']}
    if(!supabase || !adminAccess || !allowed[item.status]?.includes(nextStatus))return
    const {data,error}=await supabase.from('brokerage_viewings').update({status:nextStatus})
      .eq('id',item.id).eq('status',item.status)
      .select('id,status').maybeSingle()
    if(error){setNotice(isAr?'تعذر تحديث حالة المعاينة.':'Could not update viewing status.');return}
    if(!data){setNotice(isAr?'تغيرت حالة المعاينة بالفعل. حدّث لوحة الإدارة.':'Viewing status changed elsewhere. Refresh the admin dashboard.');return}
    setAdminBrokerageViewings(rows=>rows.map(row=>row.id===data.id?{...row,status:data.status}:row))
    setNotice(isAr?'تم تحديث حالة المعاينة.':'Viewing status updated.')
  }

  async function adminReviewBrokerageOffer(item:any,nextStatus:string) {
    const allowed:Record<string,string[]>={submitted:['countered','accepted','rejected'],countered:['accepted','rejected']}
    if(!supabase || !adminAccess || !allowed[item.status]?.includes(nextStatus))return
    const {data,error}=await supabase.from('brokerage_offers').update({status:nextStatus})
      .eq('id',item.id).eq('status',item.status)
      .select('id,status').maybeSingle()
    if(error){setNotice(isAr?'تعذر تحديث حالة العرض.':'Could not update offer status.');return}
    if(!data){setNotice(isAr?'تغيرت حالة العرض بالفعل. حدّث لوحة الإدارة.':'Offer status changed elsewhere. Refresh the admin dashboard.');return}
    setAdminBrokerageOffers(rows=>rows.map(row=>row.id===data.id?{...row,status:data.status}:row))
    setNotice(isAr?'تم تحديث حالة العرض.':'Offer status updated.')
  }

  async function adminCreateBrokerageDeal(event:FormEvent<HTMLFormElement>,offer:any) {
    event.preventDefault()
    if(!supabase || !adminAccess || offer.status!=='accepted' || adminBrokerageDeals.some(row=>row.case_id===offer.case_id))return
    const form=event.currentTarget
    const values=new FormData(form)
    const agreedAmount=Number(values.get('agreed_amount'))
    const currency=String(values.get('currency')||'EGP')
    const agreementReference=String(values.get('agreement_reference')||'').trim()
    if(!Number.isFinite(agreedAmount)||agreedAmount<=0||!['EGP','USD','EUR'].includes(currency)){
      setNotice(isAr?'أدخل قيمة صحيحة للعملة والاتفاق.':'Enter a valid deal amount and currency.')
      return
    }
    const submit=form.querySelector('button[type="submit"]') as HTMLButtonElement|null
    if(submit)submit.disabled=true
    try{
      const {data,error}=await supabase.from('brokerage_deals').insert({
        case_id:offer.case_id,agreed_amount:agreedAmount,currency,
        agreement_reference:agreementReference||null,status:'pending'
      }).select('id,case_id,agreed_amount,currency,closed_at,agreement_reference,status,created_at').single()
      if(error)throw error
      setAdminBrokerageDeals(rows=>[data,...rows])
      form.reset()
      setNotice(isAr?'تم إنشاء سجل الصفقة بحالة قيد الإتمام.':'Deal record created as pending completion.')
    }catch{
      setNotice(isAr?'تعذر إنشاء الصفقة. قد توجد صفقة مسجلة لهذا الملف بالفعل.':'Could not create the deal. A deal may already exist for this case.')
    }finally{if(submit)submit.disabled=false}
  }

  async function adminUpdateBrokerageDeal(item:any,nextStatus:string) {
    const allowed:Record<string,string[]>={pending:['completed','cancelled','disputed'],disputed:['completed','cancelled']}
    if(!supabase || !adminAccess || !allowed[item.status]?.includes(nextStatus))return
    const patch:any={status:nextStatus}
    if(nextStatus==='completed')patch.closed_at=new Date().toISOString()
    const {data,error}=await supabase.from('brokerage_deals').update(patch)
      .eq('id',item.id).eq('status',item.status)
      .select('id,status,closed_at').maybeSingle()
    if(error){setNotice(isAr?'تعذر تحديث حالة الصفقة.':'Could not update deal status.');return}
    if(!data){setNotice(isAr?'تغيرت حالة الصفقة بالفعل. حدّث لوحة الإدارة.':'Deal status changed elsewhere. Refresh the admin dashboard.');return}
    setAdminBrokerageDeals(rows=>rows.map(row=>row.id===data.id?{...row,...data}:row))
    setNotice(isAr?'تم تحديث حالة الصفقة.':'Deal status updated.')
  }

  async function adminCreateBrokerageCommission(event:FormEvent<HTMLFormElement>,deal:any) {
    event.preventDefault()
    if(!supabase || !adminAccess || deal.status!=='completed')return
    const form=event.currentTarget
    const values=new FormData(form)
    const amount=Number(values.get('commission_amount'))
    const currency=String(values.get('currency')||deal.currency||'EGP')
    const dueDate=String(values.get('due_date')||'')
    if(!Number.isFinite(amount)||amount<=0||!['EGP','USD','EUR'].includes(currency)){
      setNotice(isAr?'أدخل عمولة موجبة وعملة صحيحة.':'Enter a positive commission amount and valid currency.')
      return
    }
    const submit=form.querySelector('button[type="submit"]') as HTMLButtonElement|null
    if(submit)submit.disabled=true
    try{
      const {data,error}=await supabase.from('brokerage_commissions').insert({
        deal_id:deal.id,commission_amount:amount,currency,due_date:dueDate||null,status:'pending'
      }).select('id,deal_id,commission_amount,currency,due_date,status,created_at').single()
      if(error)throw error
      setAdminBrokerageCommissions(rows=>[data,...rows])
      form.reset()
      setNotice(isAr?'تم تسجيل استحقاق العمولة.':'Commission receivable recorded.')
    }catch{
      setNotice(isAr?'تعذر تسجيل العمولة. راجع الصلاحيات والبيانات.':'Could not record the commission. Review permissions and details.')
    }finally{if(submit)submit.disabled=false}
  }

  async function adminUpdateBrokerageCommission(item:any,nextStatus:string) {
    const allowed:Record<string,string[]>={pending:['invoiced','paid','waived','disputed'],invoiced:['paid','waived','disputed'],disputed:['paid','waived']}
    if(!supabase || !adminAccess || !allowed[item.status]?.includes(nextStatus))return
    if(nextStatus==='paid') {
      const paymentReference=window.prompt(isAr?'أدخل مرجع التحويل البنكي':'Enter bank transfer reference')?.trim()||''
      if(paymentReference.length<4){setNotice(isAr?'يلزم مرجع دفع صحيح (4 أحرف على الأقل).':'A valid payment reference (at least 4 characters) is required.');return}
      const evidenceReference=window.prompt(isAr?'أدخل مرجع مستند الإثبات المحفوظ داخليًا (لا تضع رابطًا عامًا)':'Enter the internal evidence document reference (do not use a public URL)')?.trim()||''
      if(evidenceReference.length<4){setNotice(isAr?'يلزم مرجع مستند إثبات صحيح.':'A valid evidence reference is required.');return}
      const {data,error}=await supabase.rpc('record_brokerage_commission_payment',{
        p_commission_id:item.id,p_amount:Number(item.commission_amount),p_currency:item.currency,
        p_payment_reference:paymentReference,p_evidence_reference:evidenceReference,p_received_at:new Date().toISOString(),
      })
      if(error){setNotice((isAr?'مسار إثبات التحصيل غير متاح بعد. يلزم تطبيق ترحيلات 12 ديسمبر على Staging أولاً. ':'Commission evidence RPC is not available yet. Apply the December 12 migrations to Staging first. ')+error.message);return}
      const {data:updated,error:reloadError}=await supabase.from('brokerage_commissions').select('id,status').eq('id',item.id).single()
      if(reloadError){setNotice(isAr?'تم تسجيل إثبات الدفع؛ تعذر تحديث العرض. أعد تحميل لوحة الإدارة.':'Payment evidence recorded; status refresh failed. Reload the admin dashboard.');return}
      setAdminBrokerageCommissions(rows=>rows.map(row=>row.id===item.id?{...row,status:updated.status}:row))
      setNotice(isAr?'تم تسجيل إثبات التحصيل عبر سجل الدفعات.':'Payment evidence recorded in the commission ledger.')
      return
    }
    const transitionReason=window.prompt(isAr?'اذكر سبب تغيير حالة العمولة (8 أحرف على الأقل)':'Enter the reason for this commission status change (at least 8 characters)')?.trim()||''
    if(transitionReason.length<8){setNotice(isAr?'يلزم توضيح سبب التغيير (8 أحرف على الأقل).':'A transition reason of at least 8 characters is required.');return}
    const {data:transition,error}=await supabase.rpc('transition_brokerage_commission_status',{
      p_commission_id:item.id,p_expected_status:item.status,p_next_status:nextStatus,p_reason:transitionReason,
    })
    if(error){setNotice((isAr?'تعذر اعتماد انتقال حالة العمولة عبر الخادم. ':'Could not authorize the commission status transition on the server. ')+error.message);return}
    const {data:updated,error:reloadError}=await supabase.from('brokerage_commissions').select('id,status').eq('id',item.id).single()
    if(reloadError){setNotice(isAr?'تم تسجيل الانتقال؛ تعذر تحديث العرض. أعد تحميل لوحة الإدارة.':'Transition recorded; status refresh failed. Reload the admin dashboard.');return}
    setAdminBrokerageCommissions(rows=>rows.map(row=>row.id===updated.id?{...row,status:updated.status}:row))
    setNotice(isAr?'تم اعتماد انتقال حالة العمولة وتسجيله في سجل التدقيق.':'Commission status transition authorized and recorded in the audit history.')
  }

  async function submitRequest(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (guestPreview || !session?.user?.id) { setNotice(isAr ? 'لا يمكن إرسال طلب خدمة من وضع المعاينة. تم الاحتفاظ بالمدخلات محلياً.' : 'This action is disabled in guest preview. Your draft remains stored locally.'); return }
    if (!supabase || !session?.user?.id) return
    setRequestBusy(true)
    try {
      let usedLegacyRequestSchema=false
      const {data,error} = await supabase.from('service_requests').insert({
        requester_user_id:session.user.id,
        service_type:serviceType,
        subject:requestSubject.trim(),
        details:requestDetails.trim() || null,
        preferred_language:lang,
        project_id:requestProjectId||null,
        responsibility_owner:requestResponsibility,
        estimated_cost:requestEstimatedCost.trim()?Number(requestEstimatedCost):null,
        currency:requestCurrency,
        target_date:requestTargetDate||null,
        status:'submitted',
      }).select('id,project_id,service_type,subject,status,responsibility_owner,assigned_user_id,estimated_cost,currency,target_date,created_at').single()
      let savedRequest=data
      if(error) {
        const missingLinkageColumns=error.code==='42703'||error.code==='PGRST204'
        const hasLinkageInput=Boolean(requestProjectId||requestResponsibility!=='deferred'||requestEstimatedCost.trim()||requestTargetDate)
        if(!missingLinkageColumns||hasLinkageInput) {
          if(missingLinkageColumns)setNotice(isAr?'حقول ربط الطلب بالمشروع لم تُفعّل على قاعدة Staging بعد. لم يتم حفظ الطلب؛ طبّق ترحيل Service Request Linkage أولاً.':'Service request linkage is not enabled on Staging yet. The request was not saved; apply the Service Request Linkage migration first.')
          throw error
        }
        const legacy=await supabase.from('service_requests').insert({
          requester_user_id:session.user.id,service_type:serviceType,subject:requestSubject.trim(),
          details:requestDetails.trim()||null,preferred_language:lang,status:'submitted',
        }).select('id,service_type,subject,status,created_at').single()
        if(legacy.error)throw legacy.error
        savedRequest={
          ...legacy.data,
          project_id:null,
          responsibility_owner:'deferred',
          assigned_user_id:null,
          estimated_cost:null,
          currency:'EGP',
          target_date:null,
        }
        usedLegacyRequestSchema=true
      }
      if (savedRequest) setMyRequests(current=>[savedRequest,...current])
      setRequestOpen(false)
      setRequestSubject('')
      setRequestDetails('')
      setRequestProjectId('');setRequestResponsibility('deferred');setRequestEstimatedCost('');setRequestCurrency('EGP');setRequestTargetDate('')
      setNotice(usedLegacyRequestSchema?(isAr?'تم حفظ الطلب الأساسي. حقول الربط الجديدة لم تُفعّل بعد على قاعدة البيانات.':'Basic request saved. New linkage fields are not enabled in the database yet.'):(isAr?'تم استلام طلبك وإرساله إلى إدارة EGID للمراجعة.':'Your request has been submitted to EGID for review.'))
      setSection('requests')
    } catch {
      setNotice(isAr?'تعذر إرسال الطلب. تحقق من الاتصال وصلاحيات الحساب.':'Request failed. Check the connection and account permissions.')
    } finally { setRequestBusy(false) }
  }

  if (!sessionChecked) return <main className="entry-shell" dir={isAr?'rtl':'ltr'} lang={lang}>
    <div className="entry-loading"><span className="entry-brand-mark">EG</span><strong>EGID</strong><span>{isAr?'جارٍ التحقق من جلسة الدخول…':'Checking your session…'}</span></div>
  </main>

  if (!session && !guestPreview) return <main className="entry-shell" dir={isAr?'rtl':'ltr'} lang={lang}>
    <div className="entry-topbar"><span className="entry-edition">{isAr?'بوابة تجريبية مستقلة':'INDEPENDENT PREVIEW'}</span><button type="button" className="entry-lang" onClick={()=>setLang(isAr?'en':'ar')}>{isAr?'English':'العربية'} ⇄</button></div>
    <section className="entry-layout">
      <div className="entry-intro">
        <div className="entry-brand"><img className="entry-brand-logo" src={brandLogo} alt={isAr ? "شعار بوابة مصر للتنمية الصناعية" : "EGID emblem"} /><div><strong>EGID</strong><span>{isAr?'بوابة مصر للتنمية الصناعية':'Egypt Gateway for Industrial Development'}</span></div></div>
        <span className="entry-kicker">{isAr?'منظومة متكاملة للاستثمار الصناعي':'AN INTEGRATED INDUSTRIAL INVESTMENT PLATFORM'}</span>
        <h1>{isAr?'من الفرصة إلى التشغيل':'From opportunity to operation'}</h1>
        <p className="entry-tagline">{isAr?'منظومة واحدة تربط الفرص الصناعية والخبراء والخدمات وإدارة المشروع في رحلة متكاملة.':'One platform connecting industrial opportunities, experts, services and project delivery in a unified journey.'}</p>
        <div className="entry-pillars">
          <div><span>01</span><strong>{isAr?'الفرص والعقارات الصناعية':'Industrial opportunities & property'}</strong></div>
          <div><span>02</span><strong>{isAr?'التأسيس والتراخيص':'Setup & licensing'}</strong></div>
          <div><span>03</span><strong>{isAr?'الخبراء والخدمات المتخصصة':'Experts & specialist services'}</strong></div>
          <div><span>04</span><strong>{isAr?'إدارة المشروع حتى التشغيل':'Project management to operation'}</strong></div>
        </div>
      </div>
      <section className="entry-card" aria-labelledby="entry-title">
        <span className="entry-card-kicker">EGID ACCOUNT</span>
        <h2 id="entry-title">{authMode==='signup'?(isAr?'إنشاء حساب جديد':'Create your account'):(isAr?'مرحباً بك في EGID':'Welcome to EGID')}</h2>
        <p>{authMode==='signup'?(isAr?'أنشئ حسابك لمتابعة طلباتك ومشروعاتك.':'Create an account to manage your requests and projects.'):(isAr?'سجّل الدخول للوصول إلى مساحة عملك ومتابعة مشروعاتك.':'Sign in to access your workspace and follow your projects.')}</p>
        <form className="entry-form" onSubmit={submitAuth}>
          {authMode==='signup' && <label>{isAr?'الاسم الكامل':'Full name'}<input required maxLength={120} autoComplete="name" value={authName} onChange={e=>setAuthName(e.target.value)} placeholder={isAr?'أدخل الاسم الكامل':'Enter your full name'} /></label>}
          <label>{isAr?'البريد الإلكتروني':'Email address'}<input type="email" required autoComplete="email" inputMode="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} placeholder={isAr?'name@example.com':'name@example.com'} /></label>
          <label>{isAr?'كلمة المرور':'Password'}<span className="entry-password"><input type={showPassword?'text':'password'} required minLength={authMode==='signup'?12:undefined} autoComplete={authMode==='signup'?'new-password':'current-password'} value={authPassword} onChange={e=>setAuthPassword(e.target.value)} placeholder={isAr?'أدخل كلمة المرور':'Enter your password'} /><button type="button" onClick={()=>setShowPassword(v=>!v)} aria-label={showPassword?(isAr?'إخفاء كلمة المرور':'Hide password'):(isAr?'إظهار كلمة المرور':'Show password')}>{showPassword?(isAr?'إخفاء':'Hide'):(isAr?'إظهار':'Show')}</button></span></label>
          {authMode==='signup' && <small className="entry-hint">{isAr?'12 حرفاً على الأقل، مع حرف إنجليزي كبير وصغير ورقم ورمز خاص.':'At least 12 characters, including uppercase and lowercase letters, a number and a symbol.'}</small>}
          {authMessage && <div className="entry-message" role="status" aria-live="polite">{authMessage}</div>}
          <button className="entry-submit" type="submit" disabled={!backendConfigured || authBusy}>{authBusy?(isAr?'جارٍ التنفيذ…':'Please wait…'):(authMode==='signup'?(isAr?'إنشاء الحساب':'Create account'):(isAr?'تسجيل الدخول':'Sign in'))}</button>
        </form>
        {authMode==='signin' && <button type="button" className="entry-forgot" onClick={requestPasswordReset} disabled={!backendConfigured || authBusy}>{isAr?'هل نسيت كلمة المرور؟':'Forgot password?'}</button>}
        <div className="entry-divider"><span>{isAr?'أو':'OR'}</span></div>
        <button type="button" className="entry-guest" onClick={()=>{setGuestPreview(true);setAuthMessage('')}}>{isAr?'الدخول كزائر — معاينة المنصة':'Continue as guest — preview platform'}</button>
        <button type="button" className="entry-switch" onClick={()=>{setAuthMode(authMode==='signup'?'signin':'signup');setAuthMessage('');setAuthPassword('')}}>{authMode==='signup'?(isAr?'لديك حساب بالفعل؟ تسجيل الدخول':'Already have an account? Sign in'):(isAr?'مستخدم جديد؟ إنشاء حساب':'New to EGID? Create an account')}</button>
        <div className="entry-demo-note"><strong>{isAr?'معاينة تجريبية':'Preview mode'}</strong><span>{isAr?'تُحفظ مسودات التعديلات محلياً في هذا المتصفح لاستكمال التجربة لاحقاً. لا تُنشئ المعاينة حساباً ولا ترسل طلبات أو تحفظ بيانات على الخادم، ويمكنك مسح البيانات المحلية في أي وقت.':'Experiment drafts are saved locally in this browser so you can resume later. Preview does not create accounts, submit requests or store draft data on the server. You can clear local preview data at any time.'}</span></div>
        {!backendConfigured && <div className="entry-config-note">{isAr?'التسجيل والدخول الحقيقيان غير مفعّلين في هذه النسخة؛ يمكنك استعراض المنصة كزائر.':'Real sign-in is not enabled in this build. You can explore the platform as a guest.'}</div>}
      </section>
    </section>
    <footer className="entry-footer"><span>EGID</span><span>{isAr?'بوابة مصر للتنمية الصناعية':'Egypt Gateway for Industrial Development'}</span><span>{isAr?'نسخة معاينة مستقلة':'Independent preview build'}</span></footer>
  </main>

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><img className="brand-logo" src={brandLogo} alt={isAr ? "شعار بوابة مصر للتنمية الصناعية" : "EGID logo"} /><div><strong>EGID</strong><small>{t.subtitle}</small></div></div>
      <div className="nav-caption">{isAr?'مساحة العمل':'WORKSPACE'}</div>
      <nav>{nav.filter(item => item.id !== 'admin' || adminAccess).map(item => <button key={item.id} aria-label={t[item.id]} title={t[item.id]} className={`nav-item ${section===item.id?'selected':''}`} onClick={()=>go(item.id)}>
        <span className="nav-icon">{item.icon}</span><span>{t[item.id]}</span>{item.id==='admin'&&<span className="lock">⌑</span>}
      </button>)}</nav>
      <div className="sidebar-foot"><span className="status-dot"/>{backendState==='connected'?t.backendOn:backendState==='error'?'تعذر الاتصال — وضع العرض':t.backendOff}</div>
    </aside>

    <nav className="mobile-tabbar" aria-label={isAr?'التنقل الرئيسي':'Primary navigation'}>
      {mobilePrimaryIds.map(id => {
        const item = nav.find(entry => entry.id === id)!
        return <button key={id} type="button" aria-label={t[id]} title={t[id]} className={`mobile-tab ${section===id?'selected':''}`} onClick={()=>go(id)}>
          <span className="mobile-tab-icon">{item.icon}</span><span>{t[id]}</span>
        </button>
      })}
      <button type="button" className={`mobile-tab ${mobileMoreOpen || !mobilePrimaryIds.includes(section)?'selected':''}`} onClick={()=>setMobileMoreOpen(open=>!open)} aria-expanded={mobileMoreOpen}>
        <span className="mobile-tab-icon">•••</span><span>{isAr?'المزيد':'More'}</span>
      </button>
    </nav>
    {mobileMoreOpen && <div className="mobile-more-panel" role="menu">
      <div className="mobile-more-heading"><strong>{isAr?'كل تطبيقات EGID':'All EGID apps'}</strong><button type="button" onClick={()=>setMobileMoreOpen(false)} aria-label={isAr?'إغلاق':'Close'}>×</button></div>
      <div className="mobile-more-grid">
        {nav.filter(item => !mobilePrimaryIds.includes(item.id) && (item.id !== 'admin' || adminAccess)).map(item=><button type="button" role="menuitem" key={item.id} className={`mobile-more-item ${section===item.id?'selected':''}`} onClick={()=>go(item.id)}>
          <span>{item.icon}</span>{t[item.id]}
        </button>)}
      </div>
    </div>}

    <main className="main-area">
      <header className="topbar">
        <div className="crumb">{section!=='overview'&&<button className="back-button" onClick={goBack} aria-label={isAr?'رجوع':'Back'}>{isAr?'→':'←'}</button>}EGID <span>/</span> {t[section]}</div>
        <div className="top-actions">{guestPreview && <><span className="guest-preview-chip">{isAr?'معاينة زائر • حفظ محلي':'GUEST PREVIEW • LOCAL SAVE'}</span><button className="guest-clear-button" onClick={clearGuestPreviewData}>{isAr?'مسح بيانات المعاينة':'Clear preview data'}</button><button className="guest-exit-button" onClick={()=>{setGuestPreview(false);try{window.localStorage.removeItem(GUEST_PREVIEW_STORAGE_KEY)}catch{/* storage unavailable */}}}>{isAr?'إنهاء المعاينة':'Exit preview'}</button></>}<a className="guest-exit-button" href={`${import.meta.env.BASE_URL}preview/full-platform-demo.html`} target="_blank" rel="noreferrer">{isAr?'فتح بيئة الاختبار الشاملة':'Open full demo sandbox'} ↗</a><span className="demo-chip">● {t.demo}</span><button className="lang-button" onClick={()=>setLang(isAr?'en':'ar')}>{isAr?'EN':'عربي'} <span>⇄</span></button><button className="print-button" onClick={()=>window.print()}>{isAr?"طباعة / PDF":"Print / PDF"}</button><button className="avatar" aria-label={isAr?'الحساب':'Account'} onClick={()=>{if(session) void supabase?.auth.signOut(); else {setAuthMode('signin');setAuthOpen(true)}}}>{session?'✓':'G'}</button></div>
      </header>

      <section className="print-sheet" aria-hidden="true">
        <header className="print-brand"><img className="print-logo" src={brandLogo} alt="EGID" /><span>بوابة مصر للتنمية الصناعية | Egypt Gateway for Industrial Development</span></header>
        <h1>{copy.ar[section]} / {copy.en[section]}</h1>
        <p className="print-meta">المنظومة الموحدة — Unified Platform • {new Date().toLocaleDateString('en-GB')}</p>
        {section==='overview' && <div><h2>نظرة عامة / Overview</h2><p>منصة واحدة لإدارة الخبرة والفرص والخدمات الصناعية والتجارية / One platform for industrial and commercial expertise, opportunities and services.</p><p>البيانات التجريبية / Demo data • {properties.length} عقارات / properties • {catalogServices.length} خدمات / services • {publicExperts.length} خبراء / experts • {translationCount} مدخل ترجمة / translation entries</p></div>}
        {section==='sectors' && <div><h2>القطاعات والصناعات المكملة / Sectors & Complementary Industries</h2>{sectorIntelligence.map(item=><article className="print-row" key={item.id}><strong>{item.ar} / {item.en}</strong><p>{item.summaryAr} / {item.summaryEn}</p><small>{item.complements.map(x=>`${x.ar} / ${x.en}`).join(' • ')}</small><p>{item.signalAr} / {item.signalEn}</p></article>)}</div>}
        {section==='services' && <div><h2>الخدمات / Services</h2>{catalogServices.map(item=><article className="print-row" key={item.key}><strong>{item.ar} / {item.en}</strong><p>{item.descriptionAr||''} / {item.descriptionEn||''}</p></article>)}</div>}
        {section==='experts' && <div><h2>الخبراء / Experts</h2>{publicExperts.map(item=><article className="print-row" key={item.id}><strong>{item.ar} / {item.en}</strong><p>{item.specialtyAr} / {item.specialtyEn}</p><small>{item.years} سنة خبرة / years of experience</small></article>)}</div>}
        {section==='properties' && <div><h2>العقارات الصناعية / Industrial Properties</h2>{filteredProperties.map(item=><article className="print-row" key={item.reference_code}><strong>{item.title_ar} / {item.title_en}</strong><p>{item.city} • {item.industrial_zone} / {item.governorate}</p><small>{item.land_area_sqm} م² / sqm • {item.asking_price == null ? (isAr?'السعر عند الطلب':'Price on request') : `${Number(item.asking_price).toLocaleString()} ${item.currency}`} • {item.reference_code} • Licence: {item.license_status||'under_review'}</small></article>)}</div>}
        {section==='requests' && <div><h2>طلبات الخدمات / Service Requests</h2>{myRequests.map(item=><article className="print-row" key={item.id}><strong>{item.subject}</strong><p>{item.service_type} • {item.status}</p><small>{new Date(item.created_at).toLocaleString('en-GB')}</small></article>)}</div>}
        {section==='projects' && <div><h2>ملفات المشروعات / Project Files</h2>{myProjects.map(item=><article className="print-row" key={item.id}><strong>{item.title_ar} / {item.title_en||'—'}</strong><p>{item.project_type} • {item.status}</p><small>{item.project_code||item.id}</small><MapLinkActions url={item.google_maps_url} lang={lang} onCopy={()=>setNotice(isAr?'تم نسخ رابط الموقع.':'Location link copied.')}/></article>)}</div>}
        {section==='bookings' && <div><h2>الحجوزات / Bookings</h2>{myBookings.map(item=><article className="print-row" key={item.id}><strong>{item.starts_at?new Date(item.starts_at).toLocaleString('en-GB'):'موعد غير محدد / To be arranged'}</strong><p>{item.duration_minutes} دقيقة / minutes • {item.booking_status} • {item.payment_status} • {item.session_amount??'—'} {item.currency||'EGP'}</p>{myPayments.filter(p=>p.booking_id===item.id).map(p=><small key={p.id}>Transfer: {p.status} • {p.amount} {p.currency} • {p.reference_text}</small>)}</article>)}</div>}
        {section==='dictionary' && <div><h2>القاموس والترجمة / Dictionary &amp; Translation</h2>{filteredDictionary.map(item=><article className="print-row" key={item.id}><strong>{item.term_ar} / {item.term_en}</strong><p>{item.definition_ar||''} / {item.definition_en||''}</p><small>{item.domain}</small></article>)}</div>}
        {section==='admin' && adminAccess && <div><h2>لوحة الإدارة / Administration</h2><p>طلبات الخدمات / Requests: {adminRequests.length} • المشروعات / Projects: {adminProjects.length} • الحجوزات / Bookings: {adminBookings.length} • الخبراء / Experts: {adminExperts.length}</p></div>}
        <footer className="print-footer">EGID • نسخة معاينة مستقلة / Independent preview edition • {new Date().toISOString()}</footer>
      </section>
      {guestPreview && <div className="guest-preview-notice" role="status">{isAr?'وضع المعاينة: تُحفظ مسودات التجربة في هذا المتصفح فقط. لا تُرسل الطلبات ولا تُنشأ حجوزات أو حسابات.':'Preview mode: experiment drafts are saved only in this browser. Requests, bookings and accounts are not submitted or created.'}</div>}
      <div className="page-wrap">
        {section==='sectors' && <>
          <div className="section-heading"><div><span className="eyebrow">SECTOR MAP • DEMO DATA</span><h2>{isAr?'خريطة القطاعات وسلاسل القيمة':'Sector & Value-chain Map'}</h2><p className="muted-note">{isAr?'العلاقات التالية نماذج استكشافية وليست توصيات استثمارية أو فرصاً مؤكدة.':'These are exploratory examples, not investment recommendations or confirmed opportunities.'}</p></div><span className="demo-chip">{isAr?'بيانات تجريبية':'Demo dataset'}</span></div>
          <div className="service-grid sector-grid">{sectorIntelligence.map(item=><article className="service-card sector-card" key={item.id}><div className="service-symbol">{item.icon}</div><span className="sector-code">{item.code}</span><h3>{isAr?item.ar:item.en}</h3><p>{isAr?item.summaryAr:item.summaryEn}</p><div className="sector-subhead">{isAr?'الصناعات الوسيطة والمكملة':'Intermediate & complementary industries'}</div><ul className="sector-links">{item.complements.map(link=><li key={link.en}>{isAr?link.ar:link.en}</li>)}</ul><div className="sector-signal"><strong>{isAr?'مسار تكامل محتمل':'Potential linkage'}</strong><span>{isAr?item.signalAr:item.signalEn}</span></div></article>)}</div>
          <p className="muted-note sector-governance">{isAr?'حوكمة النشر: لا تتحول أي إشارة أو توصية إلى محتوى عام قبل مراجعة الإدارة واعتماد مصدرها وتاريخها ومستوى الثقة بها.':'Publication governance: no signal or recommendation becomes public until management reviews and approves its source, date and confidence level.'}</p>
        </>}
        {section==='overview' && <>
          <section className="hero">
            <div className="hero-copy"><span className="eyebrow">EGYPT GATEWAY • INDUSTRY & COMMERCE</span><h1>{t.welcome}</h1><p>{t.welcomeSub}</p><div className="hero-actions"><button className="primary" onClick={()=>go('services')}>{t.services} <span>←</span></button><button className="secondary" onClick={()=>go('properties')}>{t.properties}</button></div></div>
            <div className="hero-emblem"><img className="hero-logo" src={brandLogo} alt={isAr ? "شعار بوابة مصر للتنمية الصناعية" : "Egypt Gateway for Industrial Development emblem"} /></div>
          </section>
          <div className="metrics-grid">
            <Metric icon="▦" label={t.activeProperties} value={String(properties.length).padStart(2,'0')} tone="blue"/>
            <Metric icon="◈" label={t.servicesCount} value={String(catalogServices.length).padStart(2,"0")} tone="gold"/>
            <Metric icon="✦" label={t.expertsCount} value={String(publicExperts.length).padStart(2,"0")} tone="green"/>
            <Metric icon="文" label={t.translations} value={String(translationCount)} tone="violet"/>
          </div>
          <section className="journey-section" aria-labelledby="journey-title">
            <div className="section-heading"><div><span className="eyebrow">ONE CONNECTED WORKFLOW</span><h2 id="journey-title">{isAr?'رحلة المشروع الصناعي':'The industrial project journey'}</h2><p className="muted-note">{isAr?'من أول فكرة حتى التشغيل والتوسع، بخطوات واضحة وفريق واحد يدير المسار.':'From the first idea to operation and expansion, with clear stages managed through one platform.'}</p></div></div>
            <div className="journey-grid">
              {[
                {step:'01',icon:'⌕',ar:'اكتشف الفرصة',en:'Discover the opportunity',descAr:'استكشف القطاعات والعقارات والخدمات المعتمدة.',descEn:'Explore reviewed sectors, industrial assets and services.',target:'sectors' as Section},
                {step:'02',icon:'◈',ar:'جهّز مشروعك',en:'Prepare your project',descAr:'ابدأ بالجدوى والتراخيص والهندسة والتمويل.',descEn:'Start with feasibility, licensing, engineering and finance.',target:'services' as Section},
                {step:'03',icon:'⇄',ar:'أدر التنفيذ',en:'Manage delivery',descAr:'تابع الطلبات والمهام والمراحل من ملف موحد.',descEn:'Track requests, tasks and milestones in one project file.',target:'projects' as Section},
                {step:'04',icon:'↗',ar:'شغّل وتوسّع',en:'Operate and expand',descAr:'انتقل إلى التشغيل والتسويق والتوسع بثقة.',descEn:'Move into operations, marketing and expansion.',target:'requests' as Section},
              ].map(item=><button type="button" className="journey-card" key={item.step} onClick={()=>go(item.target)}><span className="journey-step">{item.step}</span><span className="journey-icon">{item.icon}</span><strong>{isAr?item.ar:item.en}</strong><p>{isAr?item.descAr:item.descEn}</p><span className="journey-link">{isAr?'استكشف المسار':'Explore stage'} ←</span></button>)}
            </div>
          </section>
          <div className="section-heading"><div><span className="eyebrow">DISCOVER EGID</span><h2>{t.quickAccess}</h2></div></div>
          <div className="quick-grid">{(['experts','properties','services','projects'] as Section[]).map((id,i)=><button className="quick-card" key={id} onClick={()=>go(id)}><span className="quick-icon">{['✦','▦','◈','▤'][i]}</span><strong>{t[id]}</strong><span className="quick-arrow">↗</span></button>)}</div>
          <div className="section-heading"><div><span className="eyebrow">INDUSTRIAL ASSETS</span><h2>{t.recent}</h2></div><button className="text-button" onClick={()=>go('properties')}>{t.viewAll} ←</button></div>
          <PropertyGrid items={filteredProperties.slice(0,3)} lang={lang} onRequest={openPropertyCase}/>
        </>}

        {section==='properties' && <PageTitle eyebrow="INDUSTRIAL REAL ESTATE" title={t.properties} subtitle={isAr?'وساطة وإدارة العقارات الصناعية من خلال فريق EGID':'Managed industrial property brokerage operated by EGID.'}><div className="request-toolbar"><span>{isAr?'اطلب وساطة عقارية':'Request property brokerage'}</span><button className="primary" onClick={()=>openPropertyCase(null)}>{isAr?'طلب جديد':'New request'}</button></div><div className="search-wrap"><span>⌕</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder={t.search}/></div><PropertyGrid items={filteredProperties} lang={lang} onRequest={openPropertyCase}/>{session && <section className="admin-section"><h2>{isAr?'طلبات الوساطة الخاصة بك':'Your brokerage requests'}</h2>{myBrokerageCases.length?myBrokerageCases.map(item=><article className="request-row" key={item.id}><div><strong>{item.requirements?.property_title_ar||item.requirements?.property_reference|| (isAr?'طلب وساطة عام':'General brokerage request')}</strong><small>{item.request_type} • {new Date(item.created_at).toLocaleDateString(isAr?'ar-EG':'en-US')}</small><small>{[item.requirements?.industrial_activity,item.requirements?.preferred_city,item.requirements?.area_min_sqm||item.requirements?.area_max_sqm?((isAr?'المساحة: ':'Area: ')+[item.requirements?.area_min_sqm,item.requirements?.area_max_sqm].filter(value=>value!=null).join('–')+' m²'):null,item.requirements?.budget_min||item.requirements?.budget_max?((isAr?'الميزانية: ':'Budget: ')+[item.requirements?.budget_min,item.requirements?.budget_max].filter(value=>value!=null).join('–')+' EGP'):null].filter(Boolean).join(' • ')}</small></div><span className="state waiting">{item.status}</span></article>):<p className="empty-state">{isAr?'لا توجد طلبات وساطة مسجلة.':'No brokerage requests yet.'}</p>}</section>}</PageTitle>}
        {section==='services' && <PageTitle eyebrow="SERVICE CATALOG" title={t.services} subtitle={isAr?'خدمات متكاملة للمصانع والشركات ورواد الأعمال':'Integrated services for factories, companies and entrepreneurs.'}><div className="service-grid">{catalogServices.map(s=><article className="service-card" key={s.key}><div className="service-symbol">◈</div><span className="eyebrow">{s.group.toUpperCase()}</span><h3>{isAr?s.ar:s.en}</h3><p>{isAr?(s.descriptionAr||'يتم استقبال الطلب ومراجعته وإسناده من خلال إدارة EGID.'):(s.descriptionEn||'Requests are reviewed and assigned by EGID operations.')}</p><button className="outline-button" onClick={()=>requestLogin(s.key)}>{t.request} <span>←</span></button></article>)}</div></PageTitle>}
        {section==='experts' && <PageTitle eyebrow="EXPERT NETWORK" title={t.experts} subtitle={isAr?'ملفات الخبراء المعتمدة مع مراجعة واعتماد الإدارة':'Expert profiles subject to EGID review and approval.'}>
          <div className="request-toolbar"><span>{isAr?'الانضمام إلى شبكة الخبراء':'Join the expert network'}</span>{!session && !guestPreview?<button className="primary" onClick={()=>requestLogin()}>{t.signIn}</button>:myExpertProfile?<span className="state waiting">{isAr?'طلبك قيد المراجعة':'Application under review'}</span>:<button className="primary" onClick={()=>setExpertOpen(true)}>{isAr?'قدّم كخبير':'Apply as an expert'}</button>}</div>
          {myExpertProfile && <div className="form-message">{isAr?'استلمنا ملفك. يظل مخفيًا عن الزوار حتى اعتماد الإدارة.':'Your profile has been received and remains hidden from visitors until approved.'}</div>}
          <div className="expert-grid">{publicExperts.map(e=><article className="expert-card" key={e.id}><div className="expert-avatar">{e.id.slice(-2)}</div><span className={`state ${e.status==='approved'?'good':'waiting'}`}>{e.status==='approved'?t.verified:t.pending}</span><h3>{isAr?e.ar:e.en}</h3><p>{isAr?e.specialtyAr:e.specialtyEn}</p><small>{e.years} {t.years}</small><button className="outline-button" onClick={()=>requestLogin()}>{t.details} ←</button></article>)}</div>
        </PageTitle>}
        {section==='requests' && <PageTitle eyebrow="SERVICE WORKFLOW" title={t.requests} subtitle={isAr?'طلباتك المسجلة وحالة مراجعتها لدى إدارة EGID.':'Your submitted requests and their review status.'}>
          {!session && !guestPreview ? <EmptyPanel title={t.requests} text={isAr?'سجّل الدخول لمتابعة طلباتك أو تقديم طلب جديد.':'Sign in to track your requests or submit a new one.'} onClick={()=>requestLogin()} action={t.signIn}/> : <>
            <div className="request-toolbar"><span>{isAr?'طلباتك الأخيرة':'Your recent requests'}</span><button className="primary" onClick={()=>setRequestOpen(true)}>{isAr?'طلب خدمة جديد':'New service request'}</button></div>
            {myRequests.length ? <div className="request-list">{myRequests.map(item=><div className="request-item" key={item.id}><article className="request-row"><div><strong>{item.subject}</strong><small>{item.service_type} • {new Date(item.created_at).toLocaleDateString(isAr?'ar-EG':'en-US')}</small></div><span className="state waiting">{item.status==='submitted'?(isAr?'تم الاستلام':'Submitted'):item.status==='under_review'?(isAr?'قيد المراجعة':'Under review'):item.status}</span></article><VoiceNoteRecorder requestId={item.id} userId={session.user.id} lang={lang}/>
              <RequestMessages requestId={item.id} userId={session.user.id} lang={lang}/></div>)}</div> : guestPreview ? <section className="demo-workflow-panel"><div className="demo-panel-heading"><strong>{isAr?'مثال توضيحي لمسار الطلب':'Illustrative request workflow'}</strong><span className="demo-label">{isAr?'بيانات تجريبية':'DEMO'}</span></div><div className="workflow-steps"><div className="workflow-step complete"><b>01</b><span>{isAr?'استلام الطلب':'Request received'}</span></div><div className="workflow-step active"><b>02</b><span>{isAr?'مراجعة EGID':'EGID review'}</span></div><div className="workflow-step"><b>03</b><span>{isAr?'تحديد المسؤول':'Assignment'}</span></div><div className="workflow-step"><b>04</b><span>{isAr?'التنفيذ والمتابعة':'Delivery & tracking'}</span></div></div><p>{isAr?'هذا نموذج لشرح الحالات فقط، وليس طلباً حقيقياً أو سجلاً محفوظاً.':'This is a status-flow example only, not a real request or saved record.'}</p></section> : <div className="empty-state">{isAr?'لا توجد طلبات حتى الآن. ابدأ بطلب خدمة جديد.':'No requests yet. Submit your first service request.'}</div>}
          </>}
        </PageTitle>}
        {section==='projects' && <PageTitle eyebrow="PROJECT WORKSPACE" title={t.projects} subtitle={isAr?'ملفات مشروعاتك وطلباتك الاستثمارية، مع مراجعة وإسناد من إدارة EGID.':'Your project and investment files, reviewed and coordinated by EGID.'}>
          {!session && !guestPreview ? <EmptyPanel title={t.projects} text={isAr?'سجّل الدخول لإنشاء ملف مشروع ومتابعة حالته.':'Sign in to create a project file and track its status.'} onClick={()=>requestLogin()} action={t.signIn}/> : <>
            <div className="request-toolbar"><span>{isAr?'ملفاتك':'Your project files'}</span><button className="primary" onClick={()=>setProjectOpen(true)}>{isAr?'إنشاء ملف مشروع':'Create project file'}</button></div>
            {myProjects.length ? <div className="request-list">{myProjects.map(item=><article className="request-row" key={item.id}><div><strong>{isAr?item.title_ar:(item.title_en||item.title_ar)}</strong><small>{item.project_code||item.project_type} • {new Date(item.created_at).toLocaleDateString(isAr?'ar-EG':'en-US')}</small><MapLinkActions url={item.google_maps_url} lang={lang} onCopy={()=>setNotice(isAr?'تم نسخ رابط الموقع.':'Location link copied.')}/></div><span className="state waiting">{item.status==='submitted'?(isAr?'مرسل للمراجعة':'Submitted'):item.status}</span></article>)}</div> : guestPreview ? <section className="demo-project-list"><div className="demo-panel-heading"><strong>{isAr?'أمثلة توضيحية لملفات المشروعات':'Illustrative project files'}</strong><span className="demo-label">{isAr?'غير حقيقية':'SAMPLE'}</span></div><article className="demo-project-row"><span className="demo-project-icon">01</span><div><strong>{isAr?'إنشاء مصنع للصناعات الغذائية':'Food manufacturing facility'}</strong><small>{isAr?'مثال: دراسة جدوى وتجهيز وترخيص':'Example: feasibility, setup and licensing'}</small></div><span className="state waiting">{isAr?'تصور أولي':'Concept'}</span></article><article className="demo-project-row"><span className="demo-project-icon">02</span><div><strong>{isAr?'توسعة منشأة صناعية قائمة':'Existing factory expansion'}</strong><small>{isAr?'مثال: خطوط إنتاج ومرافق وتشغيل':'Example: production lines, utilities and operations'}</small></div><span className="state waiting">{isAr?'قيد التخطيط':'Planning'}</span></article><p>{isAr?'هذه أمثلة لعرض شكل مساحة العمل فقط. لا تمثل عملاء أو مشروعات فعلية.':'These samples illustrate the workspace only; they do not represent real clients or projects.'}</p></section> : <div className="empty-state">{isAr?'لا توجد ملفات مشروعات حتى الآن.':'No project files yet.'}</div>}
          </>}
        </PageTitle>}
        {section==='bookings' && <PageTitle eyebrow="CONSULTATION BOOKINGS" title={t.bookings} subtitle={isAr?'مدة الاستشارة 60 دقيقة. لا يتأكد الموعد إلا بعد مراجعة الإدارة للتحويل البنكي.':'Consultations are 60 minutes. A booking is confirmed only after management verifies the bank transfer.'}>
          {!session && !guestPreview ? <EmptyPanel title={t.bookings} text={isAr?'سجّل الدخول لإرسال طلب حجز ومتابعة حالته.':'Sign in to request a consultation and track its status.'} onClick={()=>requestLogin()} action={t.signIn}/> : <>
            <div className="request-toolbar"><span>{isAr?'حجوزاتك':'Your bookings'}</span><button className="primary" onClick={()=>setBookingOpen(true)}>{isAr?'طلب حجز جديد':'Request a booking'}</button></div>
            {myBookings.length ? <div className="request-list">{myBookings.map(item=>{const transfers=myPayments.filter(p=>p.booking_id===item.id);const transfer=transfers[0];const hasVerifiedTransfer=transfers.some(p=>p.status==='verified');return <article className="booking-card" key={item.id}><div className="request-row"><div><strong>{item.starts_at?new Date(item.starts_at).toLocaleString(isAr?'ar-EG':'en-US'):(isAr?'موعد قيد التحديد':'Time to be arranged')}</strong><small>{item.duration_minutes} {isAr?'دقيقة':'minutes'} • {item.booking_status} • {item.payment_status}</small><small>{isAr?'قيمة الجلسة':'Session amount'}: {item.session_amount??(isAr?'تحددها الإدارة':'Set by management')} {item.currency||'EGP'}</small></div><span className="state waiting">{item.booking_status==='confirmed'?(isAr?'مؤكد':'Confirmed'):item.booking_status==='requested'?(isAr?'طلب جديد':'Requested'):item.booking_status}</span></div>{hasVerifiedTransfer?<p className="form-footnote">{isAr?'تم التحقق من التحويل. الحجز ينتظر تأكيد الإدارة.':'Transfer verified. Booking awaits explicit admin confirmation.'}</p>:transfer && transfer.status!=='rejected'?<p className="form-footnote">{isAr?'حالة التحويل':'Transfer status'}: {transfer.status} • {transfer.amount} {transfer.currency}</p>:item.session_amount>0 && item.payment_status!=='verified' && <><p className="form-footnote">{transfer?.status==='rejected'?(isAr?'تم رفض التحويل السابق. يمكنك تقديم مرجع جديد.':'The previous transfer was rejected. You may submit a new reference.'):''}</p><button className="outline-button" onClick={()=>{setPaymentBooking(item);setPaymentReference('');setPaymentOpen(true)}}>{isAr?'إرسال بيانات التحويل':'Submit bank transfer details'}</button></>}</article>})}</div> : <div className="empty-state">{isAr?'لا توجد حجوزات حتى الآن.':'No bookings yet.'}</div>}
          </>}
        </PageTitle>}
        {section==='dictionary' && <PageTitle eyebrow="BILINGUAL KNOWLEDGE" title={t.dictionary} subtitle={isAr?'قاموس المصطلحات الصناعية والتجارية، مع تعريفات بالعربية والإنجليزية.':'Industrial and commercial terminology with Arabic and English definitions.'}>
          <div className="metrics-grid"><Metric icon="文" label={isAr?'مصطلحات القاموس':'Dictionary terms'} value={String(dictionaryRows.length).padStart(2,'0')} tone="violet"/><Metric icon="⇄" label={isAr?'الترجمات المعتمدة':'Approved translations'} value={String(translationCount).padStart(2,'0')} tone="blue"/></div>
          <div className="search-wrap"><span>⌕</span><input value={dictionaryQuery} onChange={e=>setDictionaryQuery(e.target.value)} placeholder={isAr?'ابحث عن مصطلح أو تعريف…':'Search terms and definitions…'}/></div>
          {filteredDictionary.length ? <div className="dictionary-list">{filteredDictionary.map(item=><article className="dictionary-row" key={item.id}><div><strong>{item.term_ar}</strong><span>{item.term_en}</span></div><p>{isAr?(item.definition_ar||item.definition_en):(item.definition_en||item.definition_ar)}</p><small>{item.domain}</small></article>)}</div> : <div className="empty-state">{isAr?'لا توجد مصطلحات مطابقة أو لم يتم تحميل القاموس.':'No matching terms or dictionary data has not loaded.'}</div>}
        </PageTitle>}
        {section==='admin' && <PageTitle eyebrow="OWNER CONTROL CENTER" title={t.admin} subtitle={isAr?'لوحة تشغيل داخلية لإدارة الطلبات والمشروعات والحجوزات واعتماد الخبراء.':'Private operations dashboard for requests, projects, bookings and expert approvals.'}>
          {!session ? <EmptyPanel title={t.admin} text={isAr?'سجّل الدخول بحساب المالك أو مدير المنصة المعتمد.':'Sign in with an approved platform owner or admin account.'} onClick={()=>requestLogin()} action={t.signIn}/> : adminLoading ? <div className="empty-state">{isAr?'جارٍ التحقق من الصلاحيات وتحميل لوحة الإدارة…':'Verifying permissions and loading the admin dashboard…'}</div> : !adminAccess ? <div className="admin-lock"><div className="lock-large">⌑</div><span className="eyebrow">OWNER CONTROL CENTER</span><h2>{isAr?'وصول مقيد':'Restricted access'}</h2><p>{isAr?'هذا القسم مخصص لحساب المالك أو مدير المنصة الذي تمنحه الإدارة صلاحية صريحة.':'This area is restricted to a platform owner or an explicitly authorized platform admin.'}</p><div className="owner-status"><span className="status-dot warning"/>{isAr?'لا توجد صلاحية إدارية لهذا الحساب.':'This account has no admin privileges.'}</div></div> : <>
            <div className="admin-queue-tools"><label className="admin-queue-search">{isAr?'بحث في الطلبات والمشروعات':'Search requests and projects'}<input type="search" value={adminQueueQuery} onChange={event=>setAdminQueueQuery(event.target.value)} placeholder={isAr?'العنوان أو نوع الخدمة أو كود المشروع…':'Subject, service type or project code…'}/></label><label className="admin-queue-status">{isAr?'تصفية الحالة':'Filter status'}<select value={adminQueueStatus} onChange={event=>setAdminQueueStatus(event.target.value)}><option value="all">{isAr?'كل الحالات':'All statuses'}</option>{adminQueueStatuses.map(status=><option key={status} value={status}>{status}</option>)}</select></label><button className="outline-button" type="button" onClick={()=>{setAdminQueueQuery('');setAdminQueueStatus('all')}}>{isAr?'مسح التصفية':'Clear filters'}</button></div><div className="admin-queue-result-note">{isAr?'النتائج الظاهرة: الطلبات':'Visible results: requests'} {filteredAdminRequests.length}/{adminRequests.length} • {isAr?'المشروعات':'projects'} {filteredAdminProjects.length}/{adminProjects.length}</div><div className="metrics-grid"><Metric icon="↗" label={isAr?'طلبات الخدمات':'Service requests'} value={String(adminRequests.length).padStart(2,'0')} tone="blue"/><Metric icon="▤" label={isAr?'ملفات المشروعات':'Projects'} value={String(adminProjects.length).padStart(2,'0')} tone="gold"/><Metric icon="◷" label={isAr?'الحجوزات':'Bookings'} value={String(adminBookings.length).padStart(2,'0')} tone="green"/><Metric icon="✦" label={isAr?'طلبات الخبراء':'Expert applications'} value={String(adminExperts.length).padStart(2,'0')} tone="violet"/></div>
            <section className="admin-section"><h2>{isAr?'طلبات الخدمات':'Service requests'}</h2>{filteredAdminRequests.map(item=><div className="request-item" key={item.id}><article className="request-row"><div><strong>{item.subject}</strong><small>{item.service_type} • {item.status} • {item.responsibility_owner||'deferred'} • {item.estimated_cost??'—'} {item.currency||'EGP'} • {item.target_date||'—'}</small><small>{isAr?'المشروع':'Project'}: {item.project_id||'—'} • {isAr?'المسؤول':'Assigned'}: {item.assigned_user_id||'—'}</small></div><div className="admin-actions">{item.status==='submitted'&&<button className="outline-button" onClick={()=>adminUpdate('service_requests',item.id,item.status,{status:'under_review'})}>{isAr?'بدء المراجعة':'Start review'}</button>}<input aria-label={isAr?'معرف المسؤول المكلف':'Assigned user UUID'} maxLength={36} placeholder={isAr?'UUID المسؤول':'Assignee UUID'} value={adminRequestAssignees[item.id]??item.assigned_user_id??''} onChange={event=>setAdminRequestAssignees(rows=>({...rows,[item.id]:event.target.value}))}/><button className="outline-button" onClick={()=>{const id=adminRequestAssignees[item.id]?.trim();if(!id){setNotice(isAr?'أدخل معرّف المستخدم المكلف.':'Enter the assigned user UUID.');return}void adminUpdate('service_requests',item.id,item.status,{assigned_user_id:id})}}>{isAr?'حفظ الإسناد':'Save assignment'}</button></div></article><RequestMessages requestId={item.id} userId={session.user.id} lang={lang} adminMode/></div>)}{!filteredAdminRequests.length&&<p className="empty-state">{isAr?'لا توجد طلبات.':'No requests.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'ملفات المشروعات':'Project files'}</h2>{filteredAdminProjects.map(item=><article className="request-row" key={item.id}><div><strong>{item.title_ar}</strong><small>{item.project_code||item.status}</small></div>{item.status==='submitted'&&<button className="outline-button" onClick={()=>adminUpdate('projects',item.id,item.status,{status:'under_review'})}>{isAr?'بدء المراجعة':'Start review'}</button>}</article>)}{!filteredAdminProjects.length&&<p className="empty-state">{isAr?'لا توجد مشروعات.':'No projects.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'طلبات انضمام الخبراء':'Expert applications'}</h2>{adminExperts.map(item=><article className="request-row" key={item.id}><div><strong>{item.headline_ar||item.headline_en}</strong><small>{item.experience_years||0} {isAr?'سنة خبرة':'years'} • {item.approval_status}</small></div>{item.approval_status!=='approved'&&<div className="admin-actions"><button className="outline-button" onClick={()=>adminUpdate('expert_profiles',item.id,item.approval_status,{approval_status:'approved',public_visible:true})}>{isAr?'اعتماد':'Approve'}</button><button className="outline-button" onClick={()=>adminUpdate('expert_profiles',item.id,item.approval_status,{approval_status:'rejected',public_visible:false})}>{isAr?'رفض':'Reject'}</button></div>}</article>)}{!adminExperts.length&&<p className="empty-state">{isAr?'لا توجد طلبات خبراء.':'No expert applications.'}</p>}</section>
            <section className="admin-section"><div className="request-toolbar"><h2>{isAr?'سجل العقارات الصناعية':'Industrial property inventory'}</h2><button className="primary" onClick={()=>openPropertyEditor()}>{isAr?'إضافة عقار':'Add property'}</button></div>{adminProperties.map(item=><article className="request-row property-admin-row" key={item.id}><div><strong>{item.title_ar} {item.reference_code&&`• ${item.reference_code}`}</strong><small>{item.city||'—'} • {item.industrial_zone||'—'} • {item.verification_status} / {item.listing_status} • {item.license_status||'under_review'}</small></div><button className="outline-button" onClick={()=>openPropertyEditor(item)}>{isAr?'تعديل ومراجعة':'Edit & review'}</button></article>)}{!adminProperties.length&&<p className="empty-state">{isAr?'لا توجد سجلات عقارية بعد.':'No property records yet.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'ملفات الوساطة العقارية':'Industrial brokerage cases'}</h2>{adminBrokerageCases.map(item=><article className="request-row" key={item.id}><div><strong>{item.requirements?.property_title_ar||item.requirements?.property_reference||(isAr?'طلب وساطة عام':'General brokerage request')}</strong><small>{item.request_type} • {item.status} • {new Date(item.created_at).toLocaleDateString(isAr?'ar-EG':'en-US')}</small><small>{[item.requirements?.industrial_activity,item.requirements?.preferred_city,item.requirements?.area_min_sqm||item.requirements?.area_max_sqm?((isAr?'المساحة: ':'Area: ')+[item.requirements?.area_min_sqm,item.requirements?.area_max_sqm].filter(value=>value!=null).join('–')+' m²'):null,item.requirements?.budget_min||item.requirements?.budget_max?((isAr?'الميزانية: ':'Budget: ')+[item.requirements?.budget_min,item.requirements?.budget_max].filter(value=>value!=null).join('–')+' EGP'):null,item.requirements?.electrical_capacity_need_kva?((isAr?'القدرة: ':'Power: ')+item.requirements.electrical_capacity_need_kva+' kVA'):null,item.requirements?.license_requirement,item.requirements?.target_timeline].filter(Boolean).join(' • ')}</small></div>{item.status==='new'&&<button className="outline-button" onClick={()=>void adminQualifyBrokerageCase(item)}>{isAr?'تأهيل للمتابعة':'Qualify for follow-up'}</button>}<form className="inline-admin-form" onSubmit={event=>void adminAssignBrokerageCase(event,item)}><label>{isAr?'معرّف الوسيط المعتمد (UUID)':'Approved brokerage agent ID (UUID)'}<input type="text" required maxLength={36} pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89aAbBcCdDeEfF][0-9a-fA-F]{3}-[0-9a-fA-F]{12}" value={adminAssigneeDrafts[item.id]??item.assigned_to??''} onChange={event=>setAdminAssigneeDrafts(rows=>({...rows,[item.id]:event.target.value}))} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"/></label><label>{isAr?'معرّف المشرف البشري المباشر (UUID)':'Direct human supervisor ID (UUID)'}<input type="text" required maxLength={36} pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89aAbBcCdDeEfF][0-9a-fA-F]{3}-[0-9a-fA-F]{12}" value={adminSupervisorDrafts[item.id]??''} onChange={event=>setAdminSupervisorDrafts(rows=>({...rows,[item.id]:event.target.value}))} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"/></label><label>{isAr?'سبب الإسناد':'Assignment reason'}<input type="text" required minLength={8} maxLength={1000} value={adminAssignmentReasonDrafts[item.id]??''} onChange={event=>setAdminAssignmentReasonDrafts(rows=>({...rows,[item.id]:event.target.value}))} placeholder={isAr?'سبب واضح للتكليف أو إعادة الإسناد':'Reason for assignment or reassignment'}/></label><button className="outline-button" type="submit">{item.assigned_to?(isAr?'تحديث الإسناد':'Update assignment'):(isAr?'إسناد للوسيط':'Assign to agent')}</button></form>{!['won','lost','cancelled'].includes(item.status)&&<form className="inline-admin-form" onSubmit={event=>void adminScheduleBrokerageViewing(event,item.id)}><label>{isAr?'موعد المعاينة':'Viewing date & time'}<input type="datetime-local" name="scheduled_at" required /></label><label>{isAr?'ملاحظات الموقع':'Location notes'}<input type="text" name="location_notes" maxLength={500} placeholder={isAr?'تعليمات أو نقطة مقابلة':'Meeting point or instructions'} /></label><button className="outline-button" type="submit">{isAr?'جدولة معاينة':'Schedule viewing'}</button></form>}</article>)}{!adminBrokerageCases.length&&<p className="empty-state">{isAr?'لا توجد ملفات وساطة.':'No brokerage cases.'}</p>}</section>
            <section className="admin-section"><div className="request-toolbar"><h2>{isAr?'تكليفات الوساطة':'Brokerage mandates'}</h2></div>
              <form className="inline-admin-form mandate-create-form" onSubmit={adminCreateBrokerageMandate}>
                <label>{isAr?'العقار المعتمد':'Verified property'}<select required value={mandateDraft.property_id} onChange={event=>setMandateDraft(d=>({...d,property_id:event.target.value}))}><option value="">{isAr?'اختر عقارًا':'Select a property'}</option>{adminProperties.filter(row=>row.verification_status==='verified').map(row=><option key={row.id} value={row.id}>{row.title_ar} {row.reference_code?'• '+row.reference_code:''}</option>)}</select></label>
                <label>{isAr?'معرّف حساب العميل (UUID)':'Client account ID (UUID)'}<input required maxLength={36} pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89aAbBcCdDeEfF][0-9a-fA-F]{3}-[0-9a-fA-F]{12}" value={mandateDraft.client_user_id} onChange={event=>setMandateDraft(d=>({...d,client_user_id:event.target.value}))} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"/></label>
                <label>{isAr?'نوع التكليف':'Mandate type'}<select value={mandateDraft.mandate_type} onChange={event=>setMandateDraft(d=>({...d,mandate_type:event.target.value}))}><option value="sale">{isAr?'بيع':'Sale'}</option><option value="lease">{isAr?'تأجير':'Lease'}</option><option value="purchase">{isAr?'شراء':'Purchase'}</option><option value="rental">{isAr?'استئجار':'Rental'}</option></select></label>
                <label>{isAr?'الحصرية':'Exclusivity'}<select value={mandateDraft.exclusivity} onChange={event=>setMandateDraft(d=>({...d,exclusivity:event.target.value}))}><option value="non_exclusive">{isAr?'غير حصري':'Non-exclusive'}</option><option value="exclusive">{isAr?'حصري':'Exclusive'}</option></select></label>
                <label>{isAr?'أساس العمولة':'Commission basis'}<select value={mandateDraft.commission_basis} onChange={event=>setMandateDraft(d=>({...d,commission_basis:event.target.value,commission_value:''}))}><option value="separate_agreement">{isAr?'اتفاق منفصل':'Separate agreement'}</option><option value="percentage">{isAr?'نسبة مئوية':'Percentage'}</option></select></label>
                {mandateDraft.commission_basis==='percentage'&&<label>{isAr?'نسبة العمولة %':'Commission percentage %'}<input type="number" min="0.01" max="100" step="0.01" required value={mandateDraft.commission_value} onChange={event=>setMandateDraft(d=>({...d,commission_value:event.target.value}))}/></label>}
                <label>{isAr?'بداية التكليف':'Mandate start date'}<input type="date" value={mandateDraft.start_date} onChange={event=>setMandateDraft(d=>({...d,start_date:event.target.value}))}/></label>
                <label>{isAr?'نهاية التكليف':'Mandate end date'}<input type="date" min={mandateDraft.start_date||undefined} value={mandateDraft.end_date} onChange={event=>setMandateDraft(d=>({...d,end_date:event.target.value}))}/></label>
                <button className="outline-button" type="submit" disabled={mandateSaving||!adminProperties.some(row=>row.verification_status==='verified')}>{mandateSaving?(isAr?'جارٍ إنشاء المسودة…':'Creating draft…'):(isAr?'إنشاء مسودة تكليف':'Create mandate draft')}</button>
              </form>
              <p className="form-footnote">{isAr?'تنشأ المسودة فقط. لا تتحول إلى تكليف سارٍ ولا تُستخدم للنشر قبل مراجعة مستندات الملكية والتفويض والتوقيعات واعتماد الإدارة.':'This creates a draft only. It cannot become active or be used for publication until ownership, authority, signatures and management approval are reviewed.'}</p>
              {adminBrokerageMandates.length?adminBrokerageMandates.map(item=><article className="request-row" key={item.id}><div><strong>{item.mandate_type} • {item.exclusivity}</strong><small>{item.commission_basis}{item.commission_value!==null?' • '+item.commission_value+'%':''} • {item.status} • {item.property_id.slice(0,8)} • {item.client_user_id.slice(0,8)}</small></div></article>):<p className="empty-state">{isAr?'لا توجد تكليفات وساطة مسجلة.':'No brokerage mandates recorded.'}</p>}
            </section>
            <section className="admin-section"><h2>{isAr?'معاينات العقارات':'Property viewings'}</h2>{adminBrokerageViewings.length?adminBrokerageViewings.map(item=><article className="request-row" key={item.id}><div><strong>{new Date(item.scheduled_at).toLocaleString(isAr?'ar-EG':'en-US')}</strong><small>{item.status} • {item.case_id.slice(0,8)}{item.location_notes?' • '+item.location_notes:''}</small></div>{item.status==='scheduled'&&<div className="row-actions"><button className="outline-button" onClick={()=>void adminUpdateBrokerageViewing(item,'completed')}>{isAr?'تمت المعاينة':'Completed'}</button><button className="outline-button" onClick={()=>void adminUpdateBrokerageViewing(item,'cancelled')}>{isAr?'إلغاء':'Cancel'}</button><button className="outline-button" onClick={()=>void adminUpdateBrokerageViewing(item,'no_show')}>{isAr?'لم يحضر':'No-show'}</button></div>}</article>):<p className="empty-state">{isAr?'لا توجد معاينات مسجلة.':'No property viewings recorded.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'عروض العملاء':'Client offers'}</h2>{adminBrokerageOffers.length?adminBrokerageOffers.map(item=><article className="request-row" key={item.id}><div><strong>{Number(item.amount).toLocaleString(isAr?'ar-EG':'en-US')} {item.currency}</strong><small>{item.status} • {item.case_id.slice(0,8)}{item.terms_ar?' • '+item.terms_ar:item.terms_en?' • '+item.terms_en:''}</small></div>{(item.status==='submitted'||item.status==='countered')&&<div className="row-actions">{item.status==='submitted'&&<button className="outline-button" onClick={()=>void adminReviewBrokerageOffer(item,'countered')}>{isAr?'عرض مقابل':'Counter'}</button>}<button className="outline-button" onClick={()=>void adminReviewBrokerageOffer(item,'accepted')}>{isAr?'قبول':'Accept'}</button><button className="outline-button" onClick={()=>void adminReviewBrokerageOffer(item,'rejected')}>{isAr?'رفض':'Reject'}</button></div>}{item.status==='accepted'&&!adminBrokerageDeals.some(row=>row.case_id===item.case_id)&&<form className="inline-admin-form deal-create-form" onSubmit={event=>void adminCreateBrokerageDeal(event,item)}><label>{isAr?'قيمة الاتفاق':'Agreed amount'}<input type="number" name="agreed_amount" min="0" step="0.01" required /></label><label>{isAr?'العملة':'Currency'}<select name="currency" defaultValue={item.currency||'EGP'}><option value="EGP">EGP</option><option value="USD">USD</option><option value="EUR">EUR</option></select></label><label>{isAr?'مرجع الاتفاق':'Agreement reference'}<input name="agreement_reference" maxLength={120} /></label><button className="outline-button" type="submit">{isAr?'إنشاء سجل الصفقة':'Create deal record'}</button></form>}</article>):<p className="empty-state">{isAr?'لا توجد عروض مسجلة.':'No offers recorded.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'الصفقات':'Deals'}</h2>{adminBrokerageDeals.length?adminBrokerageDeals.map(item=><article className="request-row" key={item.id}><div><strong>{Number(item.agreed_amount).toLocaleString(isAr?'ar-EG':'en-US')} {item.currency}</strong><small>{item.status} • {item.case_id.slice(0,8)} • {item.agreement_reference||'—'}</small></div>{item.status==='pending'&&<div className="row-actions"><button className="outline-button" onClick={()=>void adminUpdateBrokerageDeal(item,'completed')}>{isAr?'إتمام الصفقة':'Complete deal'}</button><button className="outline-button" onClick={()=>void adminUpdateBrokerageDeal(item,'cancelled')}>{isAr?'إلغاء':'Cancel'}</button><button className="outline-button" onClick={()=>void adminUpdateBrokerageDeal(item,'disputed')}>{isAr?'متنازع عليها':'Dispute'}</button></div>}{item.status==='completed'&&<form className="inline-admin-form deal-create-form" onSubmit={event=>void adminCreateBrokerageCommission(event,item)}><label>{isAr?'قيمة العمولة':'Commission amount'}<input type="number" name="commission_amount" min="0.01" step="0.01" required /></label><label>{isAr?'العملة':'Currency'}<select name="currency" defaultValue={item.currency||'EGP'}><option value="EGP">EGP</option><option value="USD">USD</option><option value="EUR">EUR</option></select></label><label>{isAr?'تاريخ الاستحقاق':'Due date'}<input type="date" name="due_date" /></label><button className="outline-button" type="submit">{isAr?'تسجيل العمولة':'Record commission'}</button></form>}</article>):<p className="empty-state">{isAr?'لا توجد صفقات مسجلة.':'No deals recorded.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'العمولات':'Commissions'}</h2>{adminBrokerageCommissions.length?adminBrokerageCommissions.map(item=><article className="request-row" key={item.id}><div><strong>{Number(item.commission_amount).toLocaleString(isAr?'ar-EG':'en-US')} {item.currency}</strong><small>{item.status} • {item.due_date||'—'} • {item.deal_id.slice(0,8)}</small></div>{(item.status==='pending'||item.status==='invoiced'||item.status==='disputed')&&<div className="row-actions">{item.status==='pending'&&<button className="outline-button" onClick={()=>void adminUpdateBrokerageCommission(item,'invoiced')}>{isAr?'إصدار فاتورة':'Invoice'}</button>}<button className="outline-button" onClick={()=>void adminUpdateBrokerageCommission(item,'paid')}>{isAr?'تم السداد':'Mark paid'}</button><button className="outline-button" onClick={()=>void adminUpdateBrokerageCommission(item,'waived')}>{isAr?'إعفاء':'Waive'}</button>{item.status!=='disputed'&&<button className="outline-button" onClick={()=>void adminUpdateBrokerageCommission(item,'disputed')}>{isAr?'اعتراض':'Dispute'}</button>}</div>}</article>):<p className="empty-state">{isAr?'لا توجد عمولات مسجلة.':'No commissions recorded.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'سجل تدقيق الوساطة والمنصة':'Platform audit log'}</h2>{adminAuditLogs.length?adminAuditLogs.map(item=><article className="request-row" key={item.id}><div><strong>{item.action} • {item.table_name}</strong><small>{item.record_id||'—'} • {new Date(item.occurred_at).toLocaleString(isAr?'ar-EG':'en-US')}</small></div></article>):<p className="empty-state">{isAr?'لا توجد أحداث تدقيق ظاهرة.':'No audit events available.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'الحجوزات والتحويلات':'Bookings and transfers'}</h2>{adminBookings.map(item=><article className="admin-booking-card" key={item.id}><div className="request-row"><div><strong>{item.starts_at?new Date(item.starts_at).toLocaleString(isAr?'ar-EG':'en-US'):(isAr?'موعد غير محدد':'Time not set')}</strong><small>{item.payment_status} • {item.booking_status} • {item.session_amount??'—'} {item.currency||'EGP'}</small></div><span className="state waiting">{item.booking_status==='confirmed'?(isAr?'مؤكد':'Confirmed'):(isAr?'بانتظار الإجراء':'Action required')}</span></div>{item.booking_status!=='confirmed' && <div className="admin-actions"><input type="number" min="0.01" step="0.01" disabled={adminPayments.some(payment=>payment.booking_id===item.id && payment.status!=='rejected')} placeholder={isAr?'قيمة الجلسة بالجنيه':'Session amount (EGP)'} value={bookingAmountDrafts[item.id]??(item.session_amount?String(item.session_amount):'')} onChange={e=>setBookingAmountDrafts(current=>({...current,[item.id]:e.target.value}))}/><button className="outline-button" disabled={adminPayments.some(payment=>payment.booking_id===item.id && payment.status!=='rejected')} onClick={()=>void adminSetBookingAmount(item.id)}>{isAr?'حفظ القيمة':'Save amount'}</button>{adminPayments.some(payment=>payment.booking_id===item.id && payment.status==='verified')&&<button className="primary" onClick={()=>void adminConfirmBooking(item)}>{isAr?'تأكيد الحجز بعد التحقق':'Confirm booking after verification'}</button>}</div>}</article>)}{!adminBookings.length&&<p className="empty-state">{isAr?'لا توجد حجوزات.':'No bookings.'}</p>}</section>
            <section className="admin-section"><h2>{isAr?'مراجعة التحويلات البنكية':'Bank transfer review'}</h2>{adminPayments.map(payment=><article className="request-row" key={payment.id}><div><strong>{payment.amount} {payment.currency} • {payment.reference_text||'—'}</strong><small>{payment.status} • Booking {payment.booking_id?.slice(0,8)||'—'} • {new Date(payment.created_at).toLocaleString(isAr?'ar-EG':'en-US')}</small></div>{payment.status==='submitted'&&<div className="admin-actions"><button className="outline-button" onClick={()=>void adminReviewPayment(payment,'verified')}>{isAr?'اعتماد التحويل':'Verify transfer'}</button><button className="outline-button" onClick={()=>void adminReviewPayment(payment,'rejected')}>{isAr?'رفض':'Reject'}</button></div>}</article>)}{!adminPayments.length&&<p className="empty-state">{isAr?'لا توجد تحويلات مقدمة.':'No transfer submissions.'}</p>}</section>
            <AdminVoiceInbox lang={lang}/>
          </>}
        </PageTitle>}
        {notice && <div className="notice" role="status"><span>ⓘ</span>{notice}<button onClick={()=>setNotice('')}>×</button></div>}
      </div>
      {propertyEditorOpen && <div className="modal-backdrop" onClick={()=>setPropertyEditorOpen(false)}>
        <section className="dialog property-editor-dialog" role="dialog" aria-modal="true" aria-labelledby="property-editor-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setPropertyEditorOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID PROPERTY CONTROL</span><h2 id="property-editor-title">{isAr?'إدارة سجل عقار صناعي':'Manage industrial property'}</h2>
          <form onSubmit={adminSaveProperty}>
            <label>{isAr?'كود المرجع':'Reference code'}<input maxLength={80} value={propertyDraft.reference_code} onChange={e=>setPropertyDraft(d=>({...d,reference_code:e.target.value}))}/></label>
            <label>{isAr?'اسم العقار بالعربية':'Property title (Arabic)'}<input required maxLength={180} value={propertyDraft.title_ar} onChange={e=>setPropertyDraft(d=>({...d,title_ar:e.target.value}))}/></label>
            <label>{isAr?'اسم العقار بالإنجليزية':'Property title (English)'}<input maxLength={180} value={propertyDraft.title_en} onChange={e=>setPropertyDraft(d=>({...d,title_en:e.target.value}))}/></label>
            <div className="form-grid"><label>{isAr?'نوع العقار':'Property type'}<select value={propertyDraft.property_type} onChange={e=>setPropertyDraft(d=>({...d,property_type:e.target.value}))}><option value="factory">Factory / مصنع</option><option value="warehouse">Warehouse / مخزن</option><option value="workshop">Workshop / ورشة</option><option value="industrial_land">Industrial land / أرض صناعية</option><option value="industrial_complex">Industrial complex / مجمع صناعي</option><option value="other">Other / أخرى</option></select></label><label>{isAr?'نوع التعامل':'Transaction'}<select value={propertyDraft.transaction_type} onChange={e=>setPropertyDraft(d=>({...d,transaction_type:e.target.value}))}><option value="sale">Sale / بيع</option><option value="lease">Lease / إيجار</option><option value="both">Both / بيع أو إيجار</option></select></label></div>
            <div className="form-grid"><label>{isAr?'المحافظة':'Governorate'}<input maxLength={100} value={propertyDraft.governorate} onChange={e=>setPropertyDraft(d=>({...d,governorate:e.target.value}))}/></label><label>{isAr?'المدينة':'City'}<input maxLength={100} value={propertyDraft.city} onChange={e=>setPropertyDraft(d=>({...d,city:e.target.value}))}/></label></div>
            <label>{isAr?'المنطقة الصناعية':'Industrial zone'}<input maxLength={160} value={propertyDraft.industrial_zone} onChange={e=>setPropertyDraft(d=>({...d,industrial_zone:e.target.value}))}/></label>
            <label>{isAr?'العنوان النصي':'Address notes'}<input maxLength={300} value={propertyDraft.address_text} onChange={e=>setPropertyDraft(d=>({...d,address_text:e.target.value}))}/></label>
            <label>{isAr?'رابط الموقع على خرائط Google (اختياري)':'Google Maps location link (optional)'}<input type="url" inputMode="url" maxLength={2048} placeholder="https://maps.app.goo.gl/..." value={propertyDraft.google_maps_url} onChange={e=>setPropertyDraft(d=>({...d,google_maps_url:e.target.value}))}/></label>
            <div className="form-section-title">{isAr?'بيانات القطعة والأبعاد':'Plot identity & dimensions'}</div>
            <div className="form-grid"><label>{isAr?'رقم القطعة':'Plot number'}<input maxLength={80} value={propertyDraft.plot_number} onChange={e=>setPropertyDraft(d=>({...d,plot_number:e.target.value}))}/></label><label>{isAr?'رقم البلوك':'Block number'}<input maxLength={80} value={propertyDraft.block_number} onChange={e=>setPropertyDraft(d=>({...d,block_number:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'طول القطعة (م)':'Plot length (m)'}<input type="number" min="0.01" step="0.01" value={propertyDraft.plot_length_m} onChange={e=>setPropertyDraft(d=>({...d,plot_length_m:e.target.value}))}/></label><label>{isAr?'عرض القطعة (م)':'Plot width (m)'}<input type="number" min="0.01" step="0.01" value={propertyDraft.plot_width_m} onChange={e=>setPropertyDraft(d=>({...d,plot_width_m:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'ارتفاع المبنى (م)':'Building height (m)'}<input type="number" min="0.01" step="0.01" value={propertyDraft.building_height_m} onChange={e=>setPropertyDraft(d=>({...d,building_height_m:e.target.value}))}/></label><label>{isAr?'الارتفاع الصافي (م)':'Clear height (m)'}<input type="number" min="0.01" step="0.01" value={propertyDraft.clear_height_m} onChange={e=>setPropertyDraft(d=>({...d,clear_height_m:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'نوع الهيكل':'Building structure'}<select value={propertyDraft.building_structure_type} onChange={e=>setPropertyDraft(d=>({...d,building_structure_type:e.target.value}))}><option value="unknown">{isAr?'غير محدد':'Unknown'}</option><option value="steel">{isAr?'هيكل معدني':'Steel structure'}</option><option value="reinforced_concrete">{isAr?'خرسانة مسلحة':'Reinforced concrete'}</option><option value="mixed">{isAr?'مختلط':'Mixed'}</option><option value="other">{isAr?'أخرى':'Other'}</option></select></label><label>{isAr?'القدرة الكهربائية (kVA)':'Electrical capacity (kVA)'}<input type="number" min="0.01" step="0.01" value={propertyDraft.electrical_capacity_kva} onChange={e=>setPropertyDraft(d=>({...d,electrical_capacity_kva:e.target.value}))}/></label></div>
            <div className="form-section-title">{isAr?'المرافق والسلامة':'Utilities & fire safety'}</div>
            <div className="form-grid">{(['electrical_connection_status','water_status','drainage_status','natural_gas_status','telecom_status'] as const).map(key=><label key={key}>{({electrical_connection_status:isAr?'حالة توصيل الكهرباء':'Electricity connection',water_status:isAr?'المياه':'Water',drainage_status:isAr?'الصرف':'Drainage',natural_gas_status:isAr?'الغاز الطبيعي':'Natural gas',telecom_status:isAr?'الاتصالات':'Telecom'} as Record<string,string>)[key]}<select value={propertyDraft[key]} onChange={e=>setPropertyDraft(d=>({...d,[key]:e.target.value}))}><option value="unknown">{isAr?'غير معلوم':'Unknown'}</option><option value="available">{isAr?'متاح':'Available'}</option><option value="connected">{isAr?'متصل':'Connected'}</option><option value="not_available">{isAr?'غير متاح':'Not available'}</option><option value="planned">{isAr?'مخطط':'Planned'}</option><option value="not_applicable">{isAr?'لا ينطبق':'Not applicable'}</option></select></label>)}</div>
            <div className="form-grid"><label>{isAr?'حالة الحماية المدنية/الحريق':'Fire safety status'}<select value={propertyDraft.fire_safety_status} onChange={e=>setPropertyDraft(d=>({...d,fire_safety_status:e.target.value}))}><option value="unknown">{isAr?'غير معلوم':'Unknown'}</option><option value="compliant">{isAr?'مستوفٍ وفق المستندات':'Documented as compliant'}</option><option value="under_review">{isAr?'قيد المراجعة':'Under review'}</option><option value="non_compliant">{isAr?'غير مستوفٍ':'Non-compliant'}</option><option value="not_applicable">{isAr?'لا ينطبق':'Not applicable'}</option></select></label><label>{isAr?'ملاحظات السلامة':'Fire-safety notes'}<input maxLength={1000} value={propertyDraft.fire_safety_notes} onChange={e=>setPropertyDraft(d=>({...d,fire_safety_notes:e.target.value}))}/></label></div>
            <div className="form-section-title">{isAr?'البيانات القانونية والمستندية':'Legal & evidence references'}</div>
            <div className="form-grid"><label>{isAr?'حالة الملكية':'Ownership status'}<select value={propertyDraft.ownership_status} onChange={e=>setPropertyDraft(d=>({...d,ownership_status:e.target.value}))}><option value="unknown">{isAr?'غير متحقق':'Unverified'}</option><option value="owner_confirmed">{isAr?'أقر المالك':'Owner stated'}</option><option value="documents_received">{isAr?'مستندات مستلمة':'Documents received'}</option><option value="under_legal_review">{isAr?'قيد المراجعة القانونية':'Legal review'}</option><option value="verified">{isAr?'تم التحقق داخليًا':'Internally verified'}</option><option value="disputed">{isAr?'متنازع عليها':'Disputed'}</option></select></label><label>{isAr?'مرجع مستند الملكية (داخلي)':'Ownership evidence reference (internal)'}<input maxLength={160} value={propertyDraft.ownership_reference} onChange={e=>setPropertyDraft(d=>({...d,ownership_reference:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'حالة ترخيص/تصريح البناء':'Building permit status'}<select value={propertyDraft.building_permit_status} onChange={e=>setPropertyDraft(d=>({...d,building_permit_status:e.target.value}))}><option value="unknown">{isAr?'غير معلوم':'Unknown'}</option><option value="not_required">{isAr?'غير مطلوب':'Not required'}</option><option value="documents_received">{isAr?'مستندات مستلمة':'Documents received'}</option><option value="under_review">{isAr?'قيد المراجعة':'Under review'}</option><option value="verified">{isAr?'تم التحقق':'Verified'}</option><option value="missing">{isAr?'غير متوفر':'Missing'}</option></select></label><label>{isAr?'مرجع تصريح البناء (داخلي)':'Building permit reference (internal)'}<input maxLength={160} value={propertyDraft.building_permit_reference} onChange={e=>setPropertyDraft(d=>({...d,building_permit_reference:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'مساحة الأرض م²':'Land area m²'}<input type="number" min="0.01" step="0.01" value={propertyDraft.land_area_sqm} onChange={e=>setPropertyDraft(d=>({...d,land_area_sqm:e.target.value}))}/></label><label>{isAr?'المساحة المبنية م²':'Built area m²'}<input type="number" min="0" step="0.01" value={propertyDraft.built_area_sqm} onChange={e=>setPropertyDraft(d=>({...d,built_area_sqm:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'القيمة الاسترشادية':'Indicative price'}<input type="number" min="0" step="0.01" value={propertyDraft.asking_price} onChange={e=>setPropertyDraft(d=>({...d,asking_price:e.target.value}))}/></label><label>{isAr?'العملة':'Currency'}<select value={propertyDraft.currency} onChange={e=>setPropertyDraft(d=>({...d,currency:e.target.value}))}><option value="EGP">EGP</option><option value="USD">USD</option><option value="EUR">EUR</option></select></label></div>
            <label>{isAr?'الوصف بالعربية':'Description (Arabic)'}<textarea rows={3} maxLength={4000} value={propertyDraft.description_ar} onChange={e=>setPropertyDraft(d=>({...d,description_ar:e.target.value}))}/></label>
            <label>{isAr?'الوصف بالإنجليزية':'Description (English)'}<textarea rows={3} maxLength={4000} value={propertyDraft.description_en} onChange={e=>setPropertyDraft(d=>({...d,description_en:e.target.value}))}/></label>
            <div className="form-grid"><label>{isAr?'حالة الترخيص':'Operating licence status'}<select value={propertyDraft.license_status} onChange={e=>setPropertyDraft(d=>({...d,license_status:e.target.value}))}><option value="under_review">{isAr?'قيد المراجعة':'Under review'}</option><option value="valid">{isAr?'ساري':'Valid'}</option><option value="renewed">{isAr?'تم تجديده':'Renewed'}</option><option value="renewal_required">{isAr?'يحتاج إلى تجديد':'Renewal required'}</option><option value="expired">{isAr?'منتهي':'Expired'}</option><option value="unavailable">{isAr?'غير متاح':'Unavailable'}</option></select></label><label>{isAr?'تاريخ انتهاء الترخيص':'Licence expiry date'}<input type="date" value={propertyDraft.license_expiry_date} onChange={e=>setPropertyDraft(d=>({...d,license_expiry_date:e.target.value}))}/></label></div>
            <div className="form-grid"><label>{isAr?'حالة التحقق':'Verification'}<select value={propertyDraft.verification_status} onChange={e=>setPropertyDraft(d=>({...d,verification_status:e.target.value,listing_status:e.target.value==='verified'?d.listing_status:(d.listing_status==='active'?'draft':d.listing_status)}))}><option value="pending">Pending / قيد التحقق</option><option value="in_review">In review / تحت المراجعة</option><option value="verified">Verified / معتمد</option><option value="rejected">Rejected / مرفوض</option></select></label><label>{isAr?'حالة العرض':'Listing status'}<select value={propertyDraft.listing_status} onChange={e=>setPropertyDraft(d=>({...d,listing_status:e.target.value}))}><option value="draft">Draft / مسودة</option><option value="active">Active / منشور</option><option value="reserved">Reserved / محجوز</option><option value="closed">Closed / مغلق</option><option value="archived">Archived / مؤرشف</option></select></label></div>
            <p className="form-footnote">{isAr?'لا يُنشر العقار إلا بعد ضبط حالة التحقق إلى معتمد. لا تُرفق صورًا أو مستندات من هذه الواجهة.':'A property can be published only after verification is approved. No image or document uploads are available here.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={propertySaving}>{propertySaving?(isAr?'جارٍ الحفظ…':'Saving…'):(isAr?'حفظ سجل العقار':'Save property record')}</button>
          </form>
        </section>
      </div>}
      {propertyCaseOpen && <div className="modal-backdrop" onClick={()=>setPropertyCaseOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="property-case-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setPropertyCaseOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID PROPERTY BROKERAGE</span><h2 id="property-case-title">{isAr?'طلب وساطة عقارية صناعية':'Industrial property brokerage request'}</h2>
          <p>{selectedProperty?(isAr?selectedProperty.title_ar:selectedProperty.title_en): (isAr?'حدد احتياجك العقاري وسيتولى فريق EGID المراجعة والتنسيق.':'Describe your property requirement for EGID review and coordination.')}</p>
          <form onSubmit={submitBrokerageCase}>
            <label>{isAr?'نوع العملية المطلوبة':'Transaction type'}<select value={propertyCaseType} onChange={e=>setPropertyCaseType(e.target.value)}><option value="buy">{isAr?'شراء':'Purchase'}</option><option value="lease">{isAr?'استئجار':'Lease'}</option><option value="sell">{isAr?'بيع عقار أملكه':'Sell my property'}</option><option value="rent">{isAr?'تأجير عقار أملكه':'Rent out my property'}</option><option value="valuation">{isAr?'تقييم عقاري':'Property valuation'}</option><option value="other">{isAr?'طلب آخر':'Other'}</option></select></label>
            <div className="form-grid"><label>{isAr?'الحد الأدنى للميزانية (جنيه)':'Minimum budget (EGP)'}<input type="number" min="0" step="0.01" value={propertyBudgetMin} onChange={e=>setPropertyBudgetMin(e.target.value)}/></label><label>{isAr?'الحد الأقصى للميزانية (جنيه)':'Maximum budget (EGP)'}<input type="number" min="0" step="0.01" value={propertyBudgetMax} onChange={e=>setPropertyBudgetMax(e.target.value)}/></label></div>
            <div className="form-section-title">{isAr?'مواصفات النشاط والموقع':'Activity & location requirements'}</div>
            <div className="form-grid"><label>{isAr?'النشاط الصناعي المطلوب':'Industrial activity'}<input maxLength={180} value={propertyActivity} onChange={e=>setPropertyActivity(e.target.value)} placeholder={isAr?'مثال: غذائي، هندسي، بلاستيك':'e.g. food, engineering, plastics'}/></label><label>{isAr?'المدينة أو المنطقة الصناعية المفضلة':'Preferred city / industrial zone'}<input maxLength={180} value={propertyPreferredCity} onChange={e=>setPropertyPreferredCity(e.target.value)} placeholder={isAr?'مثال: العاشر من رمضان':'e.g. 10th of Ramadan'}/></label></div>
            <div className="form-grid"><label>{isAr?'أقل مساحة (م²)':'Minimum area (sqm)'}<input type="number" min="0.01" step="0.01" value={propertyAreaMin} onChange={e=>setPropertyAreaMin(e.target.value)}/></label><label>{isAr?'أقصى مساحة (م²)':'Maximum area (sqm)'}<input type="number" min="0.01" step="0.01" value={propertyAreaMax} onChange={e=>setPropertyAreaMax(e.target.value)}/></label></div>
            <div className="form-grid"><label>{isAr?'القدرة الكهربائية المطلوبة (kVA)':'Required electrical capacity (kVA)'}<input type="number" min="0.01" step="0.01" value={propertyPowerNeed} onChange={e=>setPropertyPowerNeed(e.target.value)}/></label><label>{isAr?'متطلبات الترخيص':'License requirement'}<select value={propertyLicenseNeed} onChange={e=>setPropertyLicenseNeed(e.target.value)}><option value="any">{isAr?'أي حالة مع مراجعة EGID':'Any, subject to EGID review'}</option><option value="licensed_only">{isAr?'مرخص فقط':'Licensed only'}</option><option value="license_obtainable">{isAr?'قابل لاستخراج الترخيص':'License obtainable'}</option><option value="unlicensed_acceptable">{isAr?'غير مرخص مقبول بعد الفحص':'Unlicensed acceptable after review'}</option></select></label></div>
            <label>{isAr?'الإطار الزمني المستهدف':'Target timeline'}<select value={propertyTargetTimeline} onChange={e=>setPropertyTargetTimeline(e.target.value)}><option value="flexible">{isAr?'مرن':'Flexible'}</option><option value="immediate">{isAr?'فوري':'Immediate'}</option><option value="within_3_months">{isAr?'خلال 3 أشهر':'Within 3 months'}</option><option value="within_6_months">{isAr?'خلال 6 أشهر':'Within 6 months'}</option><option value="over_6_months">{isAr?'أكثر من 6 أشهر':'Over 6 months'}</option></select></label>
            <label>{isAr?'تفاصيل واشتراطات العقار':'Property requirements and notes'}<textarea rows={4} maxLength={3000} value={propertyCaseNotes} onChange={e=>setPropertyCaseNotes(e.target.value)} placeholder={isAr?'المساحة، النشاط، المدينة، حالة التراخيص، المرافق…':'Area, activity, location, licensing and utilities…'}/></label>
            <p className="form-footnote">{isAr?'لا تُرسل صورًا أو مستندات. جميع الطلبات تخضع للمراجعة ولا تُعد عرضًا أو التزامًا تعاقديًا.':'Do not submit images or documents. Requests are reviewed and do not constitute an offer or contractual commitment.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={propertyCaseBusy}>{propertyCaseBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال طلب الوساطة':'Submit brokerage request')}</button>
          </form>
        </section>
      </div>}
      {expertOpen && <div className="modal-backdrop" onClick={()=>setExpertOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="expert-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setExpertOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EXPERT ONBOARDING</span><h2 id="expert-title">{isAr?'طلب الانضمام كخبير':'Expert application'}</h2>
          <p>{isAr?'أدخل نبذة مهنية وملخص خبرتك. لا نستقبل ملفات أو شهادات مرفقة في هذه المرحلة.':'Provide a professional summary. File and certificate uploads are not accepted at this stage.'}</p>
          <form onSubmit={submitExpertProfile}>
            <label>{isAr?'المسمى المهني بالعربية':'Professional headline (Arabic)'}<input required maxLength={180} value={expertHeadlineAr} onChange={e=>setExpertHeadlineAr(e.target.value)}/></label>
            <label>{isAr?'المسمى المهني بالإنجليزية':'Professional headline (English)'}<input maxLength={180} value={expertHeadlineEn} onChange={e=>setExpertHeadlineEn(e.target.value)}/></label>
            <label>{isAr?'نبذة الخبرة بالعربية':'Professional summary (Arabic)'}<textarea required rows={4} maxLength={4000} value={expertBioAr} onChange={e=>setExpertBioAr(e.target.value)}/></label>
            <label>{isAr?'نبذة الخبرة بالإنجليزية':'Professional summary (English)'}<textarea rows={3} maxLength={4000} value={expertBioEn} onChange={e=>setExpertBioEn(e.target.value)}/></label>
            <label>{isAr?'التخصصات (افصل بينها بفاصلة)':'Specialties (comma-separated)'}<input required maxLength={500} value={expertSpecialties} onChange={e=>setExpertSpecialties(e.target.value)}/></label>
            <label>{isAr?'سنوات الخبرة':'Years of experience'}<input type="number" min="0" max="70" value={expertYears} onChange={e=>setExpertYears(e.target.value)}/></label>
            <p className="form-footnote">{isAr?'سيظهر الملف بعد مراجعة واعتماد الإدارة فقط.':'Your profile will become public only after management approval.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={expertBusy}>{expertBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال طلب الانضمام':'Submit application')}</button>
          </form>
        </section>
      </div>}
      {projectOpen && <div className="modal-backdrop" onClick={()=>setProjectOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="project-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setProjectOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID PROJECT FILE</span><h2 id="project-title">{isAr?'إنشاء ملف مشروع':'Create a project file'}</h2>
          <p>{isAr?'يُحفظ الملف باسمك ويُرسل إلى إدارة EGID للمراجعة الأولية.':'The file is saved under your account and sent to EGID for initial review.'}</p>
          <form onSubmit={submitProject}>
            <label>{isAr?'اسم المشروع بالعربية':'Project title (Arabic)'}<input required maxLength={180} value={projectTitleAr} onChange={e=>setProjectTitleAr(e.target.value)}/></label>
            <label>{isAr?'اسم المشروع بالإنجليزية (اختياري)':'Project title (English, optional)'}<input maxLength={180} value={projectTitleEn} onChange={e=>setProjectTitleEn(e.target.value)}/></label>
            <label>{isAr?'تصنيف المشروع':'Project type'}<select value={projectType} onChange={e=>setProjectType(e.target.value)}><option value="general">{isAr?'عام':'General'}</option><option value="industrial">{isAr?'صناعي':'Industrial'}</option><option value="commercial">{isAr?'تجاري':'Commercial'}</option><option value="investment">{isAr?'استثماري':'Investment'}</option></select></label>
            <label>{isAr?'رابط الموقع على خرائط Google (اختياري)':'Google Maps location link (optional)'}<input type="url" inputMode="url" maxLength={2048} placeholder="https://maps.app.goo.gl/..." value={projectGoogleMapsUrl} onChange={e=>setProjectGoogleMapsUrl(e.target.value)}/></label>
            <label>{isAr?'نبذة واحتياجات المشروع':'Project overview and needs'}<textarea rows={4} maxLength={5000} value={projectDescription} onChange={e=>setProjectDescription(e.target.value)}/></label>
            <p className="form-footnote">{isAr?'لا ترفق مستندات أو صورًا في هذه المرحلة.':'Do not attach documents or images at this stage.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={projectBusy}>{projectBusy?(isAr?'جارٍ الحفظ…':'Saving…'):(isAr?'إرسال للمراجعة':'Submit for review')}</button>
          </form>
        </section>
      </div>}
      {bookingOpen && <div className="modal-backdrop" onClick={()=>setBookingOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="booking-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setBookingOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID CONSULTATION</span><h2 id="booking-title">{isAr?'طلب استشارة لمدة 60 دقيقة':'Request a 60-minute consultation'}</h2>
          <p>{isAr?'اختر الموعد المقترح. الدفع بتحويل بنكي، ولا يُعتمد الحجز إلا بعد مراجعة الإدارة.':'Choose a proposed time. Payment is by bank transfer; management approval is required before confirmation.'}</p>
          <form onSubmit={submitBooking}>
            <label>{isAr?'الموعد المقترح':'Proposed date and time'}<input type="datetime-local" required value={bookingStartsAt} onChange={e=>setBookingStartsAt(e.target.value)}/></label>
            <p className="form-footnote">{isAr?'المدة 60 دقيقة • عمولة المنصة 15% • قيمة الجلسة تحددها الإدارة.':'60 minutes • 15% platform commission • Session price is set by management.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={bookingBusy}>{bookingBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال طلب الحجز':'Submit booking request')}</button>
          </form>
        </section>
      </div>}
      {paymentOpen && paymentBooking && <div className="modal-backdrop" onClick={()=>setPaymentOpen(false)}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="payment-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={()=>setPaymentOpen(false)} aria-label="Close">×</button>
          <span className="eyebrow">EGID BANK TRANSFER</span><h2 id="payment-title">{isAr?'بيانات التحويل البنكي':'Bank transfer details'}</h2>
          <p>{isAr?'قيمة الجلسة المعتمدة':'Management-set session amount'}: <strong>{paymentBooking.session_amount} {paymentBooking.currency||'EGP'}</strong></p>
          <form onSubmit={submitPayment}>
            <label>{isAr?'رقم مرجع التحويل البنكي':'Bank transfer reference'}<input required maxLength={160} value={paymentReference} onChange={e=>setPaymentReference(e.target.value)} placeholder={isAr?'أدخل رقم العملية أو المرجع':'Enter bank transaction/reference number'}/></label>
            <p className="form-footnote">{isAr?'لا ترفع إيصالًا أو صورة. سيتم التحقق من المرجع يدويًا، ولن يتأكد الحجز قبل اعتماد الإدارة.':'Do not upload a receipt or image. The reference will be checked manually; the booking stays unconfirmed until management approval.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={paymentBusy}>{paymentBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال بيانات التحويل':'Submit transfer details')}</button>
          </form>
        </section>
      </div>}
      {authOpen && <div className="modal-backdrop" onClick={closeAuth}>
        <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title" onClick={e=>e.stopPropagation()}>
          <button className="dialog-close" onClick={closeAuth} aria-label="Close">×</button>
          <span className="eyebrow">EGID ACCOUNT</span>
          <h2 id="auth-title">{authMode==='signup'?(isAr?'إنشاء حساب جديد':'Create account'):(isAr?'تسجيل الدخول':'Sign in')}</h2>
          <p>{isAr?'التسجيل مطلوب لتقديم الطلبات ومتابعتها.':'Sign in is required to submit and track service requests.'}</p>
          <form onSubmit={submitAuth}>
            {authMode==='signup' && <label>{isAr?'الاسم الكامل':'Full name'}<input required maxLength={120} value={authName} onChange={e=>setAuthName(e.target.value)} /></label>}
            <label>{isAr?'البريد الإلكتروني':'Email'}<input type="email" required autoComplete="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} /></label>
            <label>{isAr?'كلمة المرور':'Password'}<input type="password" required minLength={authMode==='signup'?12:undefined} autoComplete={authMode==='signup'?'new-password':'current-password'} value={authPassword} onChange={e=>setAuthPassword(e.target.value)} /></label>
            {authMode==='signup' && <small>{isAr?'12 حرفًا على الأقل، مع حرف إنجليزي كبير وصغير ورقم ورمز خاص.':'At least 12 characters, including uppercase and lowercase letters, a number, and a symbol.'}</small>}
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
            <label>{isAr?'نوع الخدمة':'Service type'}<select value={serviceType} onChange={e=>setServiceType(e.target.value)}>{catalogServices.map(item=><option key={item.key} value={item.key}>{isAr?item.ar:item.en}</option>)}<option value="general">{isAr?'استفسار عام':'General inquiry'}</option></select></label>
            <label>{isAr?'عنوان الطلب':'Request subject'}<input required maxLength={160} value={requestSubject} onChange={e=>setRequestSubject(e.target.value)} /></label>
            <label>{isAr?'ربط الطلب بملف مشروع (اختياري)':'Link to a project (optional)'}<select value={requestProjectId} onChange={e=>setRequestProjectId(e.target.value)}><option value="">{isAr?'طلب مستقل':'Standalone request'}</option>{myProjects.map(project=><option key={project.id} value={project.id}>{project.title_ar||project.project_code||project.id}</option>)}</select></label>
            <label>{isAr?'جهة مسؤولية التنفيذ':'Execution responsibility'}<select value={requestResponsibility} onChange={e=>setRequestResponsibility(e.target.value)}><option value="egid">EGID</option><option value="client">{isAr?'فريق العميل':'Client team'}</option><option value="external_provider">{isAr?'جهة خارجية':'External provider'}</option><option value="not_required">{isAr?'غير مطلوب':'Not required'}</option><option value="deferred">{isAr?'مؤجل':'Deferred'}</option></select></label>
            <div className="form-grid"><label>{isAr?'التكلفة التقديرية (اختياري)':'Estimated cost (optional)'}<input type="number" min="0" step="0.01" value={requestEstimatedCost} onChange={e=>setRequestEstimatedCost(e.target.value)}/></label><label>{isAr?'العملة':'Currency'}<select value={requestCurrency} onChange={e=>setRequestCurrency(e.target.value)}><option value="EGP">EGP</option><option value="USD">USD</option><option value="EUR">EUR</option></select></label></div>
            <label>{isAr?'التاريخ المستهدف (اختياري)':'Target date (optional)'}<input type="date" value={requestTargetDate} onChange={e=>setRequestTargetDate(e.target.value)}/></label>
            <label>{isAr?'تفاصيل الطلب':'Request details'}<textarea maxLength={5000} rows={4} value={requestDetails} onChange={e=>setRequestDetails(e.target.value)} placeholder={isAr?'اكتب وصفًا مختصرًا لاحتياجك…':'Briefly describe what you need…'} /></label>
            <p className="form-footnote">{isAr?'لا ترفق صورًا أو ملفات. يمكنك إضافة ملاحظة صوتية خاصة أسفل الطلب بعد إرساله.':'Do not attach images or files. Voice notes will be added through a dedicated channel later.'}</p>
            <button className="primary dialog-submit" type="submit" disabled={requestBusy}>{requestBusy?(isAr?'جارٍ الإرسال…':'Submitting…'):(isAr?'إرسال الطلب':'Submit request')}</button>
          </form>
        </section>
      </div>}
      <UiFoundation lang={lang} onLanguageChange={setLang} />
      <footer className="footer">{t.footer}<span>AR / EN • RTL / LTR</span></footer>
    </main>
  </div>
}

function isGoogleMapsUrl(value?:string|null) {
  if(!value)return false
  try {
    const url=new URL(value)
    if(url.protocol!=='https:')return false
    const host=url.hostname.toLowerCase()
    return host==='maps.app.goo.gl'||(host==='goo.gl'&&url.pathname.startsWith('/maps'))||host==='maps.google.com'||((host==='google.com'||host==='www.google.com')&&url.pathname.startsWith('/maps'))
  } catch { return false }
}
function MapLinkActions({url,lang,onCopy}:{url?:string|null;lang:Lang;onCopy:()=>void}) {
  const [copied,setCopied]=useState(false)
  if(!isGoogleMapsUrl(url))return null
  const ar=lang==='ar'
  async function copyLink(){
    try { await navigator.clipboard.writeText(url!); setCopied(true); onCopy() }
    catch { /* Clipboard access may be unavailable in an insecure or restricted browser context. */ }
  }
  return <div className="map-link-actions"><a href={url!} target="_blank" rel="noopener noreferrer">⌖ {ar?'فتح الموقع على خرائط Google':'Open in Google Maps'}</a><button type="button" onClick={()=>void copyLink()}>▢ {copied?(ar?'تم النسخ':'Copied'):(ar?'نسخ الرابط':'Copy link')}</button></div>
}
function Metric({icon,label,value,tone}:{icon:string;label:string;value:string;tone:string}) { return <article className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div></article> }
function PageTitle({eyebrow,title,subtitle,children}:{eyebrow:string;title:string;subtitle:string;children:ReactNode}) { return <><div className="page-title"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div>{children}</> }
function PropertyGrid({items,lang,onRequest}:{items:Property[];lang:Lang;onRequest:(property:Property)=>void}) {
  const ar=lang==='ar'
  if (!items.length) return <div className="empty-state">{copy[lang].noResults}</div>
  return <div className="property-grid">{items.map(p=><article className="property-card" key={p.reference_code}><div className={`property-visual ${p.property_type}`}><span className="property-type">{p.property_type.replace('_',' ')}</span><div className="building-art"><i/><i/><i/><i/><b/></div><span className="ref-code">{p.reference_code}</span></div><div className="property-content"><div className="property-title-row"><h3>{ar?p.title_ar:p.title_en}</h3><span className={`state ${p.verification_status==='verified'?'good':'waiting'}`}>{p.verification_status==='verified'?copy[lang].verified:copy[lang].pending}</span></div><p className="property-location">⌖ {p.city} • {p.industrial_zone}</p><div className="property-stats"><span>{copy[lang].area}<b>{Number(p.land_area_sqm).toLocaleString()} m²</b></span><span>{copy[lang].built}<b>{Number(p.built_area_sqm).toLocaleString()} m²</b></span></div><div className="property-bottom"><strong>{p.asking_price == null ? (ar?'السعر عند الطلب':'Price on request') : `${Number(p.asking_price).toLocaleString()} ${p.currency}`}</strong><button onClick={()=>onRequest(p)}>{copy[lang].details} ←</button></div><MapLinkActions url={p.google_maps_url} lang={lang} onCopy={()=>{}}/></div></article>)}</div>
}
function EmptyPanel({title,text,onClick,action}:{title:string;text:string;onClick:()=>void;action:string}) { return <div className="empty-panel"><div className="empty-symbol">◌</div><span className="eyebrow">EGID WORKFLOW</span><h1>{title}</h1><p>{text}</p><button className="primary" onClick={onClick}>{action} ←</button></div> }
