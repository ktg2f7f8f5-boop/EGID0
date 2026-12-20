# EGID0 — بوابة مصر للتنمية الصناعية (Frappe-only)

مسار المنتج المعتمد: **Frappe Framework + ERPNext + تطبيق `egid_core`**.

## الحالة

- فرع التكامل المرجعي: `EGID-UNIFIED-FRAPPE-CORE`
- فرع التنظيف هذا: `chore/frappe-only-strip-legacy-ui`
- أُزيلت طبقة React/Vite/Supabase من شجرة المستودع (ملفات Git فقط).
- **لا يمس** قواعد بيانات حية ولا ملكية بيانات تاريخية (انظر ADR-002).

## البنية الأساسية

| المسار | الدور |
|--------|--------|
| `frappe_app/` | تطبيق Frappe (`egid_core`) — DocTypes · hooks · permissions |
| `docs/` | وثائق ومعايير جودة |
| `reports/` | تقارير تدقيق |

## ما لم يعد جزءاً من المنتج

- لا `App.tsx` / Vite / `package.json` لتطبيق الواجهة
- لا `supabase/` migrations أو client في الشجرة
- لا تشغيل `npm run build` كمسار إنتاج

معاينات HTML ثابتة قد تبقى للمرجع البصري فقط؛ التشغيل الحقيقي عبر **Bench + Frappe**.

## التشغيل (مختصر)

```bash
# على بيئة Bench معتمدة
bench get-app /path/to/EGID0   # أو ربط apps/egid_core من frappe_app
bench --site <site> install-app egid_core
bench --site <site> migrate
```

التفاصيل والبوابات: `docs/` و Stage 8 transfer package.

## الفروع

| فرع | الاستخدام |
|-----|-----------|
| `EGID-UNIFIED-FRAPPE-CORE` | تكامل Frappe |
| `chore/frappe-only-strip-legacy-ui` | تنظيف legacy UI/DB client |
| `main` | لا يُعتمد للبناء حتى مراجعة الجودة |

## الأمان

- لا تضع مفاتيح حقيقية في المستودع.
- الصلاحيات عبر Roles / Permission Manager / User Permissions في Frappe.
