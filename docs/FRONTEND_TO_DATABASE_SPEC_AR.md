# مواصفة الواجهة إلى قاعدة البيانات — EGID Frontend-First

**الحالة:** مسودة هندسية مشتقة من واجهات المعاينة، وليست مخطط قاعدة بيانات معتمداً.
**النطاق:** توثيق عقد الانتقال من Mock Adapter إلى طبقة API/Repository بعد اعتماد الواجهة.
**قاعدة التنفيذ:** لا تُنشأ جداول أو migrations أو سياسات RLS أو Storage أو مستخدمون حقيقيون قبل اعتماد الواجهة ومراجعة هذه المواصفة.

## 1. مبادئ الربط

1. تظل واجهة React مستقلة عن Supabase وعن تفاصيل التخزين.
2. جميع السجلات الحالية اصطناعية وموسومة DEMO؛ لا تُرحّل إلى بيئة تشغيل.
3. تستبدل طبقة `EgidDataPort` لاحقاً بتنفيذ Repository/API مع الحفاظ على عقود المجال قدر الإمكان.
4. لا يثق الخادم في قيم الدور أو المالك أو حالة الاعتماد القادمة من العميل.
5. التحقق من الصلاحية، انتقال الحالة، احتساب الرسوم، إصدار الردود، وإغلاق الصفقات قرارات خادمية.
6. لا تُخزّن أسرار أو مفاتيح أو بيانات اعتماد في localStorage أو sessionStorage.
7. الملفات والمرفقات خارج نطاق الواجهة الحالية، وتحتاج تصنيفاً وسياسة احتفاظ وفحصاً قبل أي تصميم تخزين.
8. كل عملية حساسة يجب أن تكون قابلة للتتبع مع actor ووقت العملية والسبب والمرجع.

## 2. وحدات المجال المقترحة

| المجال | الكيانات المنطقية المرشحة | أهم العلاقات |
|---|---|---|
| الهوية والملف | User, Organization, OrganizationMembership, Representative | المستخدم ينتمي إلى كيان عبر عضوية ودور |
| المستثمر والتأهيل | InvestorProfile, QualificationSubmission, QualificationAnswer | ملف المستثمر له إصدارات/إجابات تأهيل |
| الأصول | Property, PropertyLocation, PropertyAttribute, PropertyVerification, PropertyStatusHistory | الأصل له مالك/مفوض وسجل تحقق وحالات |
| الوساطة | BrokerageRequest, BrokerageCase, MatchingCandidate, Viewing, Negotiation, FormalOffer, ContractMilestone, CommissionRecord | الطلب يفتح حالة وساطة؛ الحالة تربط الأصول والمعاينات والعروض |
| المشروع الصناعي | IndustrialProject, ProjectStage, ProjectMilestone, ProjectRequirement, ProjectDependency | المشروع يمر بمراحل ومعالم ومتطلبات |
| التراخيص | LicenseRequirement, LicenseCase, LicenseEvidenceReference, LicenseStatusHistory | ملف الترخيص يرتبط بمشروع ومرحلة وجهة مختصة |
| الخدمات | ServiceCatalogItem, ServiceRequest, ServiceAssignment, ServiceDeliverable, ProviderProfile | طلب الخدمة يرتبط بمشروع ومقدم خدمة ومخرجات |
| الحجوزات | Appointment, AppointmentParticipant, AppointmentChangeRequest | الموعد يرتبط بطلب/أصل/أطراف |
| التواصل | Conversation, Message, OfficialReply, ReplyReview | المحادثة مرتبطة بسياق؛ الرد الرسمي له دورة اعتماد |
| CRM والتكليف | CustomerRecord, WorkItem, Assignment, Queue | عنصر العمل له مسؤول وطابور وحالة |
| الحوكمة | ApprovalTask, ApprovalDecision, AuditEvent, PolicyAcknowledgement | قرارات منفصلة وأثر تدقيقي |
| التقارير | ReportDefinition, ReportRun, MetricSnapshot | التقارير تستند إلى استعلامات مصرح بها |

هذه أسماء مفاهيمية وليست أسماء جداول نهائية أو التزاماً بتصميم relational بعينه.

## 3. العقود الحالية في الواجهة

- `DemoRecord`: معرف، علامة DEMO، وتاريخ تحديث.
- `PropertyRecord`: عنوان متعدد اللغة، فئة، منطقة، مساحة، نوع تعامل، حالة تحقق توضيحية.
- `BrokerageCase`: مرجع، عميل، مرحلة، حالة، مسؤول.
- `ProjectRecord`: مرجع، اسم، مرحلة، تقدم، حالة.
- `ServiceRecord`: اسم ووصف وفئة متعدد اللغة.
- `DashboardSnapshot`: مجموعة ملخصات العقارات والوساطة والمشروعات والخدمات.

قبل الربط، يجب فصل معرفات العرض عن UUIDs الخادمية، وإضافة حقول timestamps موحدة، وإصدار العقد، وحالات المجال المعتمدة، ومراجع الكيانات.

## 4. قاموس حقول الواجهات

### 4.1 ملف العميل والكيان
| الحقل | النوع المقترح | التحقق/القاعدة |
|---|---|---|
| full_name | string | مطلوب؛ طول وحدود أحرف |
| organization_name | string | مطلوب للملف المؤسسي |
| email | string | صيغة صحيحة وتحقق خادمي |
| phone | string | تنسيق دولي وتحقق ملكية لاحق |
| representative_capacity | enum | owner / authorized_representative / investor |
| organization_id | UUID | يربط بالكيان بعد التحقق |
| membership_status | enum | pending / active / suspended / revoked |

### 4.2 التأهيل
| الحقل | النوع المقترح | القاعدة |
|---|---|---|
| industrial_activity | controlled string/enum | قاموس أنشطة يراجَع ويعتمد |
| required_area_m2 | decimal | أكبر من صفر ووحدة موحدة |
| preferred_governorate | reference | مرجع مكاني مضبوط |
| project_stage | enum | idea / feasibility / setup / operation / expansion |
| operating_capacity | structured value | وحدة قياس مطلوبة |
| qualification_status | enum | draft / submitted / under_review / needs_info / qualified / declined |

### 4.3 الأصل الصناعي
| الحقل | النوع المقترح | القاعدة |
|---|---|---|
| title | localized string | عربي/إنجليزي |
| asset_type | enum | أرض/مصنع/مخزن/وحدة وغيرها بعد اعتماد القاموس |
| transaction_type | enum | sale / lease |
| area_m2 | decimal | موجب؛ لا يغني عن مستند/رفع مساحي |
| location | geometry/reference | يؤجل تصميم GIS إلى مرحلة البيانات |
| owner_organization_id | UUID | لا يحدده مقدم الطلب لنفسه دون تحقق |
| verification_status | enum | draft / submitted / under_review / verified / rejected / suspended |
| publication_status | enum | unpublished / published / suspended / archived |
| verification_evidence | reference | لا يفتح رفع ملفات قبل سياسة التخزين |

### 4.4 الوساطة والحجوزات
| الكيان/الحقل | النوع | القاعدة |
|---|---|---|
| brokerage_request.reference | string | مرجع فريد قابل للعرض |
| brokerage_request.investor_id | UUID | علاقة بملف المستثمر |
| brokerage_request.requirements | JSON schema مضبوط | لا JSON حر غير متحقق |
| brokerage_case.stage | enum | المراحل العشر المعتمدة |
| viewing.scheduled_at | timestamptz | منطقة زمنية واضحة |
| viewing.status | enum | proposed / confirmed / reschedule_requested / cancelled / completed |
| formal_offer.status | enum | draft / review / approved / issued / expired / withdrawn |
| commission_record | decimal + currency | لا يعتمد أي معدل قبل اعتماد قانوني/تجاري |

### 4.5 المشروع والتراخيص والخدمات
- المشروع: الاسم، النشاط، موقع المشروع، مرجع طلب الوساطة/الأصل، المرحلة، المسؤول، نسبة الإنجاز، معالم وتبعيات.
- الترخيص: نوع الترخيص، الجهة المختصة، المتطلبات، الحالة، تاريخ التقديم، تاريخ الانتهاء، ملاحظات المراجعة.
- الخدمة: نوع الخدمة، النطاق، الأولوية، مقدم الخدمة، المسؤول، SLA بعد اعتماده، المخرجات، قبول العميل.
- لا تعتبر قائمة التراخيص المعروضة في UI قائمة قانونية نهائية.

### 4.6 المراجعة والردود الرسمية
| الحقل | النوع | القاعدة |
|---|---|---|
| reply.body | text | إصدار محفوظ؛ لا يرسل من المتصفح |
| reply.status | enum | draft / pending_review / reviewed / approved / sent / rejected / withdrawn |
| reviewer_id / approver_id | UUID | فصل المهام بحسب السياسة |
| decision_reason | text | مطلوب عند الرفض/الإرجاع |
| sent_at | timestamptz | يسجل بعد تأكيد مزود الإرسال فقط |
| audit_event | append-only concept | actor/action/subject/time/reason/correlation_id |

## 5. مصفوفة الصلاحيات المبدئية

| الدور | القراءة | الإنشاء | التعديل | الاعتماد/الإرسال |
|---|---|---|---|---|
| عميل/مستثمر | بياناته والسجلات المصرح بها | طلباته | مسوداته وبياناته المسموح بها | لا |
| مالك/مفوض | أصوله وطلبات التحقق | تقديم أصل | بيانات غير معتمدة ضمن الضوابط | لا نشر ذاتي |
| استقبال/تأهيل | نطاق طابور العمل | سجلات أولية | التأهيل وفق التكليف | لا اعتماد نهائي |
| مسؤول عقارات | الأصول المكلف بها | نتائج تحقق | بيانات الأصل ضمن سجل التغييرات | وفق فصل المهام |
| وسيط/عمليات | ملفات الوساطة المكلف بها | إجراءات الحالة | تحديثات مسموحة | لا اعتماد مالي منفرد |
| مراجع | ملفات المراجعة | قرار مراجعة | ملاحظات المراجعة | لا يجمع المراجعة والاعتماد تلقائياً |
| معتمد | العناصر المحالة للاعتماد | قرار اعتماد | قرار معلل | اعتماد ضمن حدود التفويض |
| مالية | عناصر مالية مصرح بها | قيود/مطالبات بعد تصميم مالي | وفق فصل المهام | لا تسوية ذاتية |
| مقدم خدمة | تكليفاته فقط | تحديث المخرجات | نطاق تكليفه | لا يعتمد نفسه |
| مدير نظام | إعدادات فنية | إعدادات | إعدادات | لا يمنح تلقائياً صلاحية اعتماد أعمال |

هذه مصفوفة تصميمية؛ RBAC/ABAC وRLS لم تُصمم أو تنفذ بعد.

## 6. أحداث دورة الحياة

- كل انتقال حالة يجب أن يمر بخدمة مجال خادمية.
- لا يسمح بتجاوز مرحلة أو إعادة فتحها دون صلاحية وسبب.
- تُفصل حالة السجل عن حالة النشر وعن حالة الدفع/التسوية.
- حالات الواجهة الحالية ليست قاموس حالات معتمداً.
- يجب تعريف SLA، المسؤول، المدخلات، المخرجات، شروط الانتقال، والاستثناءات لكل مرحلة.

## 7. واجهات API/Repository المستقبلية

عقود وظيفية مقترحة، وليست endpoints منفذة:
- `getDashboardSnapshot(scope)`
- `searchProperties(filters, pagination)`
- `getProperty(propertyId)`
- `createBrokerageRequest(payload)`
- `submitQualification(payload)`
- `requestViewing(payload)`
- `requestAppointmentChange(id, payload)`
- `createServiceRequest(payload)`
- `assignWorkItem(id, assigneeId)`
- `submitReviewDecision(id, decision)`
- `approveOfficialReply(id)`
- `dispatchOfficialReply(id)`
- `getAuditEvents(filters, pagination)`

يجب أن تكون كل عملية كتابة idempotent حيث يلزم، وتعيد أخطاء مجال قابلة للعرض، وتدعم pagination وcorrelation IDs.

## 8. متطلبات الأمن والخصوصية المؤجلة

1. Auth موثوق وإدارة جلسات ودعوات وتحقق بريد/هاتف.
2. RLS واختبارات عزل بين المؤسسات والأدوار.
3. ABAC لملكية الأصل والتكليف والجهة والنطاق.
4. حماية من IDOR، CSRF، XSS، injection، rate abuse.
5. أسرار الخادم فقط؛ لا مفاتيح مزودين في الواجهة.
6. سجل تدقيق غير قابل للتعديل من المستخدم النهائي.
7. تصنيف البيانات ومدة الاحتفاظ وطلبات التصحيح/الحذف.
8. تشفير النقل والتخزين وإدارة المفاتيح.
9. فحص ملفات قبل التخزين، إذا اعتمد الرفع لاحقاً.
10. اختبار اختراق ومراجعة مستقلة قبل البيانات الحقيقية.

## 9. معايير قبول الواجهة قبل تصميم DB

- اعتماد IA والتنقل حسب الدور.
- إغلاق مصفوفة الشاشات والحقول ومصادر كل حقل.
- تعريف كل Workflow بمدخلات ومخرجات ومسؤول وSLA واعتمادات واستثناءات.
- اكتمال حالات loading/empty/error/forbidden/success/confirmation.
- نجاح RTL/LTR والهواتف والأجهزة اللوحية وسطح المكتب.
- نجاح اختبارات E2E للمسارات الأساسية.
- نجاح اختبارات الوصولية ولوحة المفاتيح وقارئ الشاشة.
- إغلاق الملاحظات البصرية والتفاعلية.
- اعتماد المستخدم صراحةً.
- توثيق الفجوات والقرارات غير المحسومة.

## 10. قرارات مفتوحة لا يجوز افتراضها

- الأسماء المصدرية الدقيقة لمراحل اعتماد الأصل الأربع عشرة.
- دور EGID في الإقامة الفندقية: تشغيل مباشر أم وساطة أم إحالة.
- معدلات العمولة والضرائب والحوافز والرسوم النهائية.
- قائمة التراخيص حسب النشاط والموقع والجهة المختصة.
- SLA ومصفوفة RACI والتفويضات المالية.
- مصادر GIS ودقة بيانات الحدود والمساحات.
- سياسة الملفات والأدلة والمرفقات.
- قنوات الإرسال الرسمية ومزودو البريد/الرسائل.
- سياسة التحقق من المالك والمفوض وسند الملكية.

## 11. حالة التنفيذ

**منفذ في الواجهة:** Mock Adapter، عقود TypeScript أولية، شاشات عرض ونماذج محلية.
**غير منفذ:** ERD معتمد، schema، migrations، RLS، Auth، Storage، API، تكاملات، بيانات حقيقية.
**قرار المرحلة:** لا تبدأ قاعدة البيانات قبل اعتماد الواجهة وهذه المواصفة.
