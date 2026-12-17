# EGID — سجل المقترحات الأسبوعي

**رقم الحزمة:** EGID-PRP-2026-12-15  
**تاريخ الإصدار:** 2026-12-15  
**الحالة:** مقترحات ونماذج محاكاة فقط — لا يوجد تنفيذ إنتاجي.  
**الفرع:** `docs/egid-weekly-proposals-2026-12-15`  
**الفرع المرجعي:** `EGID-UNIFIED-FRAPPE-CORE`

## ضوابط ملزمة
- لا تغيير في معمارية Frappe-first أو ERPNext أو Frappe CRM.
- لا تغيير في هوية EGID أو الألوان أو الهيكل أو تجربة العميل المعتمدة.
- لا اتصال بقاعدة بيانات فعلية أو APIs أو حسابات خارجية من النماذج.
- لا اعتماد مالي أو ترخيص أو نشر أو تعديل سجلات بواسطة وكيل.
- كل نموذج HTML مستقل ومحلي، ويعرض بيانات تجريبية معلّمة بوضوح.
- لا ينتقل أي اقتراح إلى التنفيذ قبل موافقة صريحة على رقمه ونطاقه.

## فهرس المقترحات
| المعرّف | الاقتراح | التصنيف | النموذج |
|---|---|---|---|
| EGID-SEC-001 | تدقيق الأمان وفصل الصلاحيات | أولوية فورية للتقييم | [محاكاة الأمن](./prototype-security.html) |
| EGID-AI-002 | وكيل Frappe Flow للقراءة والتلخيص | تجربة معزولة | [محاكاة Flow](./prototype-flow-agent.html) |
| EGID-BI-003 | تقارير ولوحات Insights | تقييم وظيفي | [محاكاة المؤشرات](./prototype-insights.html) |
| EGID-GOV-004 | حوكمة الوكلاء وسجل التدقيق | تجربة معزولة | [محاكاة الحوكمة](./prototype-agent-governance.html) |
| EGID-DEV-005 | بوابة مراجعة أدوات البرمجة | تجربة معزولة | [محاكاة مراجعة الكود](./prototype-dev-review.html) |

## قواعد التوثيق
كل اقتراح يجب أن يتضمن: المعرّف، تاريخ الإنشاء والتحديث، المشكلة، الدليل والمصدر، الوضع الحالي، التغيير المقترح، حدود النطاق، التأثير، المخاطر، الخصوصية، التكلفة، الاعتماديات، خطة الاختبار، معايير القبول، خطة التراجع، المالك، الحالة، قرار الموافقة، ورابط النموذج.

## المصادر الرسمية
- Frappe Framework: https://github.com/frappe/frappe
- ERPNext: https://github.com/frappe/erpnext
- Frappe CRM: https://github.com/frappe/crm
- Frappe AI documentation: https://docs.frappe.io/framework/user/en/ai
- Frappe Insights: https://github.com/frappe/insights
- Frappe security advisories: https://github.com/frappe/frappe/security/advisories
- Frappe CRM security advisories: https://github.com/frappe/crm/security/advisories
- GitHub Copilot documentation: https://docs.github.com/en/copilot
- Claude Code documentation: https://docs.anthropic.com/en/docs/claude-code/overview

**ضبط الدليل:** كل ادعاء متعلق بإصدار أو ثغرة أو تاريخ يجب ربطه بإصدار محدد من سجل الإصدارات أو Security Advisory قبل اتخاذ قرار ترقية. التقرير الأسبوعي وحده ليس إثباتاً لتصحيح ثغرة.
