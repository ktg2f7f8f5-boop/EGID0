export type Lang = 'ar' | 'en'
export type Property = {
  id?: string; reference_code: string; title_ar: string; title_en: string; property_type: string;
  transaction_type: string; governorate: string; city: string; industrial_zone: string; google_maps_url?: string | null;
  land_area_sqm: number; built_area_sqm: number; asking_price: number | null; currency: string;
  verification_status: string; listing_status: string; license_status?: string; license_expiry_date?: string | null
}

export const demoProperties: Property[] = [
  { reference_code:'EGID-DEMO-RE-001', title_ar:'مصنع تجريبي – العاشر من رمضان', title_en:'Demo Factory – 10th of Ramadan', property_type:'factory', transaction_type:'sale', governorate:'الشرقية', city:'العاشر من رمضان', industrial_zone:'المنطقة الصناعية الثالثة', land_area_sqm:2500, built_area_sqm:1800, asking_price:18500000, currency:'EGP', verification_status:'verified', listing_status:'active', license_status:'valid', license_expiry_date:'2027-06-30' },
  { reference_code:'EGID-DEMO-RE-002', title_ar:'مخزن لوجستي تجريبي – السادات', title_en:'Demo Logistics Warehouse – Sadat', property_type:'warehouse', transaction_type:'lease', governorate:'المنوفية', city:'مدينة السادات', industrial_zone:'المنطقة الصناعية', land_area_sqm:1200, built_area_sqm:950, asking_price:85000, currency:'EGP', verification_status:'verified', listing_status:'active', license_status:'renewed', license_expiry_date:'2028-03-31' },
  { reference_code:'EGID-DEMO-RE-003', title_ar:'قطعة أرض صناعية تجريبية – بدر', title_en:'Demo Industrial Land – Badr', property_type:'industrial_land', transaction_type:'both', governorate:'القاهرة', city:'مدينة بدر', industrial_zone:'منطقة بدر الصناعية', land_area_sqm:5000, built_area_sqm:0, asking_price:12000000, currency:'EGP', verification_status:'pending', listing_status:'draft', license_status:'renewal_required', license_expiry_date:'2026-12-20' },
]

export const services = [
  {key:'industrial_real_estate',ar:'الوساطة العقارية الصناعية',en:'Industrial Real Estate Brokerage',group:'Real Estate',descriptionAr:'تحديد الاحتياج ومراجعة العقارات الصناعية والتنسيق للمعاينة والتفاوض من خلال فريق EGID.',descriptionEn:'Define requirements, review industrial properties, and coordinate viewings and negotiations through EGID.'},
  {key:'feasibility',ar:'دراسات الجدوى والاستشارات',en:'Feasibility & Advisory',group:'Investment',descriptionAr:'دراسات أولية للسوق والتكلفة والتشغيل والجدوى الفنية والاقتصادية.',descriptionEn:'Initial market, cost, operating, technical and economic feasibility studies.'},
  {key:'industrial_licensing',ar:'التراخيص والموافقات الصناعية',en:'Industrial Licensing & Approvals',group:'Compliance',descriptionAr:'تنظيم متطلبات التأسيس والتراخيص والموافقات ومتابعة حالة كل إجراء.',descriptionEn:'Structure establishment, licensing and approval requirements and track each action.'},
  {key:'engineering_design',ar:'الهندسة والتصميم والإنشاء',en:'Engineering, Design & Construction',group:'Engineering',descriptionAr:'تنسيق التصميمات الهندسية والأعمال المدنية والمرافق ومتابعة التنفيذ.',descriptionEn:'Coordinate engineering design, civil works, utilities and project delivery.'},
  {key:'production_lines',ar:'خطوط الإنتاج والتجهيز',en:'Production Lines & Factory Setup',group:'Industrial',descriptionAr:'تحديد احتياجات خطوط الإنتاج والمعدات والتركيب والتشغيل التجريبي.',descriptionEn:'Scope production lines, equipment, installation and commissioning.'},
  {key:'finance',ar:'التمويل والاستثمار',en:'Finance & Investment',group:'Finance',descriptionAr:'تنظيم المتطلبات التمويلية وربط المشروع بالجهات المناسبة بعد مراجعة الاحتياج.',descriptionEn:'Structure funding requirements and coordinate suitable financing pathways.'},
  {key:'legal_accounting_tax',ar:'الخدمات القانونية والمحاسبية والضريبية',en:'Legal, Accounting & Tax',group:'Professional',descriptionAr:'تنسيق الدعم القانوني والمحاسبي والضريبي مع مقدمي خدمات معتمدين.',descriptionEn:'Coordinate legal, accounting and tax support through vetted providers.'},
  {key:'procurement',ar:'المشتريات والتوريد',en:'Procurement & Sourcing',group:'Supply Chain',descriptionAr:'تجميع احتياجات المشروع ومراجعة عروض الموردين ومتابعة التوريد.',descriptionEn:'Consolidate project requirements, review supplier offers and track sourcing.'},
  {key:'human_resources',ar:'العمالة والموارد البشرية',en:'Workforce & Human Resources',group:'Operations',descriptionAr:'تحديد احتياجات العمالة والتخصصات وخطط التوظيف والتشغيل.',descriptionEn:'Define workforce needs, skills, recruitment and operating plans.'},
  {key:'logistics',ar:'النقل واللوجستيات والتخزين',en:'Transport, Logistics & Warehousing',group:'Logistics',descriptionAr:'تنسيق النقل والتخزين والمناولة والخدمات اللوجستية للمشروع.',descriptionEn:'Coordinate transport, storage, handling and project logistics.'},
  {key:'marketing_distribution',ar:'التسويق والمبيعات والتوزيع',en:'Marketing, Sales & Distribution',group:'Growth',descriptionAr:'دعم قنوات البيع والتوزيع والتسويق المحلي وتطوير العملاء.',descriptionEn:'Support sales channels, distribution, local marketing and customer development.'},
  {key:'import_export',ar:'الاستيراد والتصدير والتجارة الدولية',en:'Import, Export & International Trade',group:'Trade',descriptionAr:'تنسيق متطلبات التجارة الدولية وسلاسل الإمداد وإجراءات الاستيراد والتصدير.',descriptionEn:'Coordinate international trade, supply-chain and import/export requirements.'},
]

export const experts = [
  {id:'EXP-DEMO-01',ar:'خبير التراخيص الصناعية',en:'Industrial Licensing Expert',specialtyAr:'التراخيص والاشتراطات الصناعية',specialtyEn:'Licensing & Industrial Compliance',years:18,status:'approved'},
  {id:'EXP-DEMO-02',ar:'استشاري خطوط الإنتاج',en:'Production Line Consultant',specialtyAr:'تخطيط المصانع ورفع الكفاءة',specialtyEn:'Factory Planning & Efficiency',years:22,status:'approved'},
  {id:'EXP-DEMO-03',ar:'مستشار التجارة الدولية',en:'International Trade Advisor',specialtyAr:'الاستيراد والتصدير وسلاسل الإمداد',specialtyEn:'Import, Export & Supply Chains',years:14,status:'under_review'},
]

export const copy = {
  ar: {
    brand:'بوابة مصر للتنمية الصناعية', subtitle:'المنظومة الموحدة — Unified Platform', tagline:'من الفرصة إلى التشغيل — منظومة واحدة',
    overview:'نظرة عامة', sectors:'القطاعات وسلاسل القيمة', experts:'الخبراء المعتمدون', properties:'العقارات الصناعية', services:'الخدمات', requests:'طلبات الخدمات', projects:'ملفات المشروعات', bookings:'الحجوزات', dictionary:'القاموس والترجمة', admin:'إدارة المنصة',
    welcome:'منصة واحدة لإدارة الخبرة والفرص والخدمات الصناعية والتجارية', welcomeSub:'استكشف الخدمات والخبراء والعقارات الصناعية، وتابع طلباتك من مكان واحد.',
    demo:'بيانات تجريبية للاختبار', backendOn:'قاعدة EGID0 متصلة', backendOff:'وضع العرض التجريبي — لم تُضف مفاتيح الربط بعد',
    activeProperties:'عقارات صناعية معروضة', servicesCount:'خدمات المنصة', expertsCount:'نماذج خبراء', translations:'مدخلات الترجمة',
    quickAccess:'الوصول السريع', recent:'أحدث العقارات التجريبية', viewAll:'عرض الكل', details:'التفاصيل', request:'طلب الخدمة', signIn:'تسجيل الدخول',
    loginGate:'يتطلب تقديم الطلب تسجيل الدخول. التصفح متاح للزوار.', adminGate:'لوحة الإدارة محمية، وسيتم تفعيلها بعد تسجيل حساب المالك وتثبيت صلاحياته.',
    verified:'تمت المراجعة', pending:'قيد المراجعة', draft:'مسودة', sale:'للبيع', lease:'للإيجار', both:'بيع أو إيجار',
    area:'المساحة', built:'المباني', price:'القيمة الاسترشادية', location:'الموقع', category:'التصنيف', status:'الحالة', years:'سنة خبرة',
    search:'ابحث في المنصة…', noResults:'لا توجد نتائج مطابقة.', footer:'EGID • نسخة معاينة مستقلة', ownerPending:'لم يتم إنشاء حساب مالك المنصة بعد',
  },
  en: {
    brand:'Egypt Gateway for Industrial Development', subtitle:'Unified Industrial Platform', tagline:'From Opportunity to Operation • One Unified Platform',
    overview:'Overview', sectors:'Sectors & Value Chains', experts:'Approved Experts', properties:'Industrial Real Estate', services:'Services', requests:'Service Requests', projects:'Project Files', bookings:'Bookings', dictionary:'Dictionary & Translation', admin:'Platform Admin',
    welcome:'One platform for industrial and commercial expertise, opportunities and services', welcomeSub:'Explore experts, services and industrial properties, and manage requests in one place.',
    demo:'Demo data for testing', backendOn:'EGID0 database connected', backendOff:'Demo mode — backend keys not configured',
    activeProperties:'Industrial listings', servicesCount:'Platform services', expertsCount:'Expert profiles', translations:'Translation entries',
    quickAccess:'Quick access', recent:'Recent demo properties', viewAll:'View all', details:'Details', request:'Request service', signIn:'Sign in',
    loginGate:'Sign in is required to submit a request. Guest browsing is available.', adminGate:'The admin portal is protected and will be enabled after the owner account and permissions are established.',
    verified:'Verified', pending:'Under review', draft:'Draft', sale:'For sale', lease:'For lease', both:'Sale or lease',
    area:'Land area', built:'Built area', price:'Indicative value', location:'Location', category:'Category', status:'Status', years:'years experience',
    search:'Search the platform…', noResults:'No matching results.', footer:'EGID • Independent preview edition', ownerPending:'Platform owner account has not been created yet',
  }
} as const


export type SectorLink = { ar: string; en: string }
export type SectorIntelligence = {
  id: string; code: string; icon: string; ar: string; en: string;
  summaryAr: string; summaryEn: string; complements: SectorLink[];
  signalAr: string; signalEn: string;
}

// Illustrative demo taxonomy only. Validate all linkages before public recommendations.
export const sectorIntelligence: SectorIntelligence[] = [
  {id:'textiles',code:'TXT-01',icon:'▧',ar:'المنسوجات والملابس',en:'Textiles & Apparel',summaryAr:'سلسلة قيمة تبدأ من الألياف والغزل وتنتهي بالملابس الجاهزة والتوزيع.',summaryEn:'A value chain spanning fibres, yarn, fabrics, finished apparel and distribution.',complements:[{ar:'الغزل والنسيج والصباغة',en:'Spinning, weaving & dyeing'},{ar:'الإكسسوارات والملصقات',en:'Trims, labels & accessories'},{ar:'التعبئة والتغليف',en:'Packaging'}],signalAr:'فحص فرص الموردين المحليين للعبوات والملصقات ومستلزمات التشغيل.',signalEn:'Assess local sourcing potential for packaging, labels and operating inputs.'},
  {id:'food',code:'FOD-02',icon:'◉',ar:'الصناعات الغذائية',en:'Food Processing',summaryAr:'تصنيع وتجهيز المنتجات الغذائية مع احتياجات التعبئة والتبريد وسلامة الغذاء.',summaryEn:'Food manufacturing and processing linked to packaging, cold-chain and food safety.',complements:[{ar:'مواد التعبئة المرنة والكرتون',en:'Flexible packaging & cartons'},{ar:'التبريد وسلاسل الإمداد',en:'Refrigeration & cold chain'},{ar:'المكونات والإضافات الغذائية',en:'Ingredients & food additives'}],signalAr:'تحليل فجوات التعبئة والتخزين المبرد حسب نوع المنتج والمنطقة.',signalEn:'Map packaging and cold-storage gaps by product category and location.'},
  {id:'engineering',code:'ENG-03',icon:'⚙',ar:'الهندسية والمعدنية',en:'Engineering & Metalworking',summaryAr:'تشغيل المعادن والمكونات والماكينات وقطع الغيار وخدمات الصيانة.',summaryEn:'Metal fabrication, components, machinery, spare parts and maintenance services.',complements:[{ar:'العدد والقوالب والتشغيل الدقيق',en:'Tooling, dies & precision machining'},{ar:'المعالجات والطلاء الصناعي',en:'Heat treatment & industrial coating'},{ar:'المحركات والتحكم الكهربائي',en:'Motors & electrical controls'}],signalAr:'ربط احتياجات المصانع من قطع الغيار بموردي التشغيل المحليين.',signalEn:'Match factory spare-parts demand with qualified local machining suppliers.'},
  {id:'plastics',code:'PLS-04',icon:'⬡',ar:'الكيماويات والبلاستيك',en:'Chemicals & Plastics',summaryAr:'خامات ومركبات ومنتجات بلاستيكية تخدم قطاعات التعبئة والبناء والصناعة.',summaryEn:'Resins, compounds and plastic products serving packaging, construction and manufacturing.',complements:[{ar:'إعادة تدوير الخامات',en:'Materials recycling'},{ar:'القوالب والاسطمبات',en:'Moulds & dies'},{ar:'اختبارات الجودة والمعامل',en:'Quality testing & laboratories'}],signalAr:'دراسة توافر الخامات المعاد تدويرها ومطابقتها للمواصفات المطلوبة.',signalEn:'Evaluate recycled-material availability and conformance to required specifications.'},
  {id:'packaging',code:'PKG-05',icon:'▤',ar:'الورق والطباعة والتغليف',en:'Paper, Printing & Packaging',summaryAr:'عبوات وملصقات ومواد حماية وتغليف تخدم الغذاء والدواء والملابس والتجارة.',summaryEn:'Cartons, labels, protective materials and packaging for food, pharma, apparel and trade.',complements:[{ar:'الورق والكرتون ومستلزماتهما',en:'Paper, board & consumables'},{ar:'الأحبار ومواد الطباعة',en:'Inks & printing materials'},{ar:'ماكينات التعبئة والتغليف',en:'Filling & packaging machinery'}],signalAr:'تحديد الطلب المتكرر على العبوات المتخصصة لدى القطاعات المجاورة.',signalEn:'Identify recurring demand for specialist packaging across adjacent sectors.'},
  {id:'logistics',code:'LOG-06',icon:'⇄',ar:'اللوجستيات والتخزين',en:'Logistics & Warehousing',summaryAr:'خدمات النقل والمخازن والمناولة وإدارة المخزون والتوزيع.',summaryEn:'Transport, warehousing, handling, inventory management and distribution.',complements:[{ar:'المخازن والمناطق اللوجستية',en:'Warehouses & logistics zones'},{ar:'أنظمة إدارة المخزون',en:'Inventory management systems'},{ar:'النقل والتوزيع',en:'Transport & distribution'}],signalAr:'تحليل قرب المخازن من تجمعات المصانع ومنافذ التوزيع.',signalEn:'Assess warehouse proximity to industrial clusters and distribution routes.'}
]
