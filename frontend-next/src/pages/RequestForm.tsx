import { useState, type FormEvent } from "react";
import { Button, DemoTag, Panel, SectionTitle } from "../components/Primitives";
import type { Locale, MessageKey } from "../localization/messages";

type Props = { locale: Locale; t: (key: MessageKey) => string };
type RequestValues = {
  assetType: string; transaction: string; sector: string; governorate: string;
  city: string; areaMin: string; areaMax: string; height: string;
  power: string; budget: string; purpose: string; notes: string;
};
const initial: RequestValues = {
  assetType: "", transaction: "", sector: "", governorate: "", city: "",
  areaMin: "", areaMax: "", height: "", power: "", budget: "", purpose: "", notes: ""
};
export default function RequestForm({ locale, t }: Props) {
  const ar = locale === "ar";
  const [values, setValues] = useState<RequestValues>(initial);
  const [errors, setErrors] = useState<string[]>([]);
  const [submitted, setSubmitted] = useState(false);
  const update = (key: keyof RequestValues, value: string) =>
    setValues(current => ({ ...current, [key]: value }));
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const required: (keyof RequestValues)[] = ["assetType", "transaction", "sector", "governorate", "areaMin", "areaMax", "purpose"];
    const missing = required.filter(key => !values[key].trim());
    const min = Number(values.areaMin), max = Number(values.areaMax);
    const nextErrors = [
      ...(missing.length ? [ar ? "يرجى استكمال الحقول الإلزامية المحددة بعلامة *." : "Complete all required fields marked with *."] : []),
      ...(values.areaMin && values.areaMax && (min <= 0 || max <= 0 || min > max) ? [ar ? "تحقق من نطاق المساحة: الحد الأدنى يجب ألا يتجاوز الحد الأقصى." : "Check the area range: minimum must not exceed maximum."] : [])
    ];
    setErrors(nextErrors);
    if (!nextErrors.length) setSubmitted(true);
  }
  const field = (key: keyof RequestValues, label: string, required = false, type = "text", options?: string[]) => (
    <label className="form-field" key={key}><span>{label}{required ? " *" : ""}</span>
      {options ? <select required={required} value={values[key]} onChange={e => update(key, e.target.value)}><option value="">{ar ? "اختر…" : "Select…"}</option>{options.map(option => <option key={option} value={option}>{option}</option>)}</select>
      : <input required={required} type={type} min={type === "number" ? "0" : undefined} value={values[key]} onChange={e => update(key, e.target.value)} />}</label>
  );
  return <div className="page-stack">
    <SectionTitle eyebrow="CLIENT / BROKERAGE" title={ar ? "طلب وساطة عقارية صناعية" : "Industrial brokerage request"} description={ar ? "حدد احتياجاتك ليتمكن فريق الوساطة من مراجعتها — نموذج تجريبي لا يرسل بيانات." : "Describe your requirements for the brokerage team to review — demo form, no data is transmitted."} />
    {submitted ? <Panel><DemoTag/><div className="notice"><strong>{ar ? "تم التحقق من النموذج محلياً" : "Form validated locally"}</strong><p>{ar ? "لم يتم إرسال الطلب أو حفظه على خادم. هذه نتيجة معاينة فقط." : "The request was not sent or saved to a server. This is preview-only feedback."}</p></div><Button onClick={() => { setValues(initial); setSubmitted(false); }}>{ar ? "إنشاء نموذج تجريبي آخر" : "Start another demo form"}</Button></Panel> :
    <Panel><form className="workflow-form" onSubmit={submit} noValidate>
      <div className="form-intro"><DemoTag/><p>{ar ? "الحقول ذات العلامة * إلزامية. لا تدخل بيانات شخصية أو سرية." : "Fields marked * are required. Do not enter personal or confidential data."}</p></div>
      <div className="form-grid">
        {field("assetType", ar ? "نوع الأصل" : "Asset type", true, "text", ar ? ["مصنع جاهز","أرض صناعية","مخزن لوجستي","وحدة صناعية","هنجر"] : ["Ready factory","Industrial land","Logistics warehouse","Industrial unit","Hangar"])}
        {field("transaction", ar ? "نوع العملية" : "Transaction", true, "text", ar ? ["إيجار","شراء","إيجار أو شراء"] : ["Lease","Purchase","Lease or purchase"])}
        {field("sector", ar ? "النشاط الصناعي" : "Industrial sector", true, "text", ar ? ["غذائي","هندسي ومعدني","بلاستيك وتعبئة","دوائي وطبي","كيماوي","أخرى"] : ["Food","Engineering & metals","Plastics & packaging","Pharmaceutical & medical","Chemical","Other"])}
        {field("governorate", ar ? "المحافظة" : "Governorate", true, "text", ar ? ["الشرقية","القاهرة","القليوبية","الجيزة","المنوفية","الإسكندرية","السويس"] : ["Sharqia","Cairo","Qalyubia","Giza","Monufia","Alexandria","Suez"])}
        {field("city", ar ? "المدينة / المنطقة الصناعية" : "City / industrial zone")}
        {field("areaMin", ar ? "المساحة من (م²)" : "Minimum area (m²)", true, "number")}
        {field("areaMax", ar ? "المساحة إلى (م²)" : "Maximum area (m²)", true, "number")}
        {field("height", ar ? "الارتفاع الصافي المطلوب" : "Required clear height", false, "text", ["6 m+","8 m+","10 m+","غير محدد / Not specified"])}
        {field("power", ar ? "احتياج الكهرباء (ك.ف.أ)" : "Power requirement (kVA)")}
        {field("budget", ar ? "الميزانية التقديرية" : "Indicative budget")}
        {field("purpose", ar ? "الغرض من الاستخدام" : "Intended purpose", true, "text", ar ? ["توسع إنتاجي","تأسيس خط جديد","مركز توزيع","تخزين","أخرى"] : ["Production expansion","New production line","Distribution center","Storage","Other"])}
      </div>
      <label className="form-field full-field"><span>{ar ? "ملاحظات ومتطلبات إضافية" : "Additional requirements"}</span><textarea rows={4} value={values.notes} onChange={e => update("notes", e.target.value)} /></label>
      {errors.length > 0 && <div className="form-errors" role="alert">{errors.map(error => <p key={error}>{error}</p>)}</div>}
      <div className="form-actions"><Button type="submit">{ar ? "التحقق من الطلب التجريبي" : "Validate demo request"}</Button><Button type="button" variant="secondary" onClick={() => { setValues(initial); setErrors([]); }}>{ar ? "مسح الحقول" : "Clear fields"}</Button></div>
    </form></Panel>}
  </div>;
}
