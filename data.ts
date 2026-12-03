export type Lang = 'ar' | 'en'
export type Property = {
  id?: string; reference_code: string; title_ar: string; title_en: string; property_type: string;
  transaction_type: string; governorate: string; city: string; industrial_zone: string;
  land_area_sqm: number; built_area_sqm: number; asking_price: number; currency: string;
  verification_status: string; listing_status: string; license_status?: string; license_expiry_date?: string | null
}

export const demoProperties: Property[] = [
  { reference_code:'EGID-DEMO-RE-001', title_ar:'مصنع تجريبي – العاشر من رمضان', title_en:'Demo Factory – 10th of Ramadan', property_type:'factory', transaction_type:'sale', governorate:'الشرقية', city:'العاشر من رمضان', industrial_zone:'المنطقة الصناعية الثالثة', land_area_sqm:2500, built_area_sqm:1800, asking_price:18500000, currency:'EGP', verification_status:'verified', listing_status:'active', license_status:'valid', license_expiry_date:'2027-06-30' },
  { reference_code:'EGID-DEMO-RE-002', title_ar:'مخزن لوجستي تجريبي – السادات', title_en:'Demo Logistics Warehouse – Sadat', property_type:'warehouse', transaction_type:'lease', governorate:'المنوفية', city:'مدينة السادات', industrial_zone:'المنطقة الصناعية', land_area_sqm:1200, built_area_sqm:950, asking_price:85000, currency:'EGP', verification_status:'verified', listing_status:'active', license_status:'renewed', license_expiry_date:'2028-03-31' },
  { reference_code:'EGID-DEMO-RE-003', title_ar:'قطعة أرض صناعية تجريبية – بدر', title_en:'Demo Industrial Land – Badr', property_type:'industrial_land', transaction_type:'both', governorate:'القاهرة', city:'مدينة بدر', industrial_zone:'منطقة بدر الصناعية', land_area_sqm:5000, built_area_sqm:0, asking_price:12000000, currency:'EGP', verification_status:'pending', listing_status:'draft', license_status:'renewal_required', license_expiry_date:'2026-12-20' },
]

export const services = [
  {key:'industrial_licensing',ar:'التراخيص الصناعية',en:'Industrial Licensing',group:'Compliance'},
  {key:'production_lines',ar:'خطوط الإنتاج والتجهيز',en:'Production Lines & Setup',group:'Industrial'},
  {key:'import_export',ar:'الاستيراد والتصدير',en:'Import & Export',group:'Trade'},
  {key:'feasibility',ar:'دراسات الجدوى',en:'Feasibility Studies',group:'Investment'},
  {key:'industrial_real_estate',ar:'الوساطة العقارية الصناعية',en:'Industrial Real Estate Brokerage',group:'Real Estate'},
  {key:'expert_consultation',ar:'استشارات الخبراء',en:'Expert Consultation',group:'Advisory'},
]

export const experts = [
  {id:'EXP-DEMO-01',ar:'خبير التراخيص الصناعية',en:'Industrial Licensing Expert',specialtyAr:'التراخيص والاشتراطات الصناعية',specialtyEn:'Licensing & Industrial Compliance',years:18,status:'approved'},
  {id:'EXP-DEMO-02',ar:'استشاري خطوط الإنتاج',en:'Production Line Consultant',specialtyAr:'تخطيط المصانع ورفع الكفاءة',specialtyEn:'Factory Planning & Efficiency',years:22,status:'approved'},
  {id:'EXP-DEMO-03',ar:'مستشار التجارة الدولية',en:'International Trade Advisor',specialtyAr:'الاستيراد والتصدير وسلاسل الإمداد',specialtyEn:'Import, Export & Supply Chains',years:14,status:'under_review'},
]

export const copy = {
  ar: {
    brand:'بوابة مصر للتنمية الصناعية والتجارية', subtitle:'وسيط الخبراء — Experts Broker', tagline:'خبرة موثوقة، قرار أفضل • وساطة وإدارة متكاملة',
    overview:'نظرة عامة', experts:'الخبراء المعتمدون', properties:'العقارات الصناعية', services:'الخدمات', requests:'طلبات الخدمات', projects:'ملفات المشروعات', bookings:'الحجوزات', dictionary:'القاموس والترجمة', admin:'إدارة المنصة',
    welcome:'منصة واحدة لإدارة الخبرة والفرص والخدمات الصناعية والتجارية', welcomeSub:'استكشف الخدمات والخبراء والعقارات الصناعية، وتابع طلباتك من مكان واحد.',
    demo:'بيانات تجريبية للاختبار', backendOn:'قاعدة EGID0 متصلة', backendOff:'وضع العرض التجريبي — لم تُضف مفاتيح الربط بعد',
    activeProperties:'عقارات صناعية معروضة', servicesCount:'خدمات المنصة', expertsCount:'نماذج خبراء', translations:'مدخلات الترجمة',
    quickAccess:'الوصول السريع', recent:'أحدث العقارات التجريبية', viewAll:'عرض الكل', details:'التفاصيل', request:'طلب الخدمة', signIn:'تسجيل الدخول',
    loginGate:'يتطلب تقديم الطلب تسجيل الدخول. التصفح متاح للزوار.', adminGate:'لوحة الإدارة محمية، وسيتم تفعيلها بعد تسجيل حساب المالك وتثبيت صلاحياته.',
    verified:'تمت المراجعة', pending:'قيد المراجعة', draft:'مسودة', sale:'للبيع', lease:'للإيجار', both:'بيع أو إيجار',
    area:'المساحة', built:'المباني', price:'القيمة الاسترشادية', location:'الموقع', category:'التصنيف', status:'الحالة', years:'سنة خبرة',
    search:'ابحث في المنصة…', noResults:'لا توجد نتائج مطابقة.', footer:'EGID0 • نسخة بناء واختبار مستقلة', ownerPending:'لم يتم إنشاء حساب مالك المنصة بعد',
  },
  en: {
    brand:'Egypt Gateway for Industrial & Commercial Development', subtitle:'Experts Broker', tagline:'Trusted Expertise, Better Decisions • Integrated Brokerage & Management',
    overview:'Overview', experts:'Approved Experts', properties:'Industrial Real Estate', services:'Services', requests:'Service Requests', projects:'Project Files', bookings:'Bookings', dictionary:'Dictionary & Translation', admin:'Platform Admin',
    welcome:'One platform for industrial and commercial expertise, opportunities and services', welcomeSub:'Explore experts, services and industrial properties, and manage requests in one place.',
    demo:'Demo data for testing', backendOn:'EGID0 database connected', backendOff:'Demo mode — backend keys not configured',
    activeProperties:'Industrial listings', servicesCount:'Platform services', expertsCount:'Expert profiles', translations:'Translation entries',
    quickAccess:'Quick access', recent:'Recent demo properties', viewAll:'View all', details:'Details', request:'Request service', signIn:'Sign in',
    loginGate:'Sign in is required to submit a request. Guest browsing is available.', adminGate:'The admin portal is protected and will be enabled after the owner account and permissions are established.',
    verified:'Verified', pending:'Under review', draft:'Draft', sale:'For sale', lease:'For lease', both:'Sale or lease',
    area:'Land area', built:'Built area', price:'Indicative value', location:'Location', category:'Category', status:'Status', years:'years experience',
    search:'Search the platform…', noResults:'No matching results.', footer:'EGID0 • Independent build & test edition', ownerPending:'Platform owner account has not been created yet',
  }
} as const
