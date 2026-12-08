import type { DashboardSnapshot } from "../domain/contracts";
const snapshot: DashboardSnapshot = {
 properties:[
  {id:"DEMO-IND-001",isDemo:true,title:{ar:"أرض صناعية نموذجية",en:"Industrial land — demo"},category:{ar:"أرض صناعية",en:"Industrial land"},zone:{ar:"العاشر من رمضان",en:"10th of Ramadan"},areaM2:5000,transaction:"sale",verification:"verified-demo",updatedAt:"2026-12-01"},
  {id:"DEMO-IND-002",isDemo:true,title:{ar:"وحدة صناعية نموذجية",en:"Factory unit — demo"},category:{ar:"مصنع",en:"Factory"},zone:{ar:"السادس من أكتوبر",en:"6th of October"},areaM2:2400,transaction:"lease",verification:"verified-demo",updatedAt:"2026-12-02"},
  {id:"DEMO-IND-003",isDemo:true,title:{ar:"مخزن صناعي نموذجي",en:"Industrial warehouse — demo"},category:{ar:"مخزن",en:"Warehouse"},zone:{ar:"برج العرب",en:"Borg El Arab"},areaM2:1800,transaction:"lease",verification:"under-review-demo",updatedAt:"2026-12-03"}
 ],
 cases:[
  {id:"CASE-DEMO-001",reference:"BRK-DEMO-001",isDemo:true,customer:{ar:"شركة النور للصناعات",en:"Al Noor Industries"},stage:{ar:"تأهيل المستثمر",en:"Investor qualification"},status:"review",assignedTo:{ar:"فريق الاستقبال",en:"Intake team"},updatedAt:"2026-12-04"},
  {id:"CASE-DEMO-002",reference:"BRK-DEMO-002",isDemo:true,customer:{ar:"مجموعة المستقبل",en:"Future Group"},stage:{ar:"مطابقة أولية",en:"Initial matching"},status:"in_progress",assignedTo:{ar:"فريق الوساطة",en:"Brokerage team"},updatedAt:"2026-12-05"},
  {id:"CASE-DEMO-003",reference:"BRK-DEMO-003",isDemo:true,customer:{ar:"مصنع الرواد",en:"Pioneers Factory"},stage:{ar:"إغلاق تجريبي",en:"Demo closure"},status:"completed",assignedTo:{ar:"مدير الحالة",en:"Case manager"},updatedAt:"2026-12-02"}
 ],
 projects:[
  {id:"PROJECT-DEMO-001",reference:"PRJ-DEMO-001",isDemo:true,name:{ar:"مشروع تعبئة غذائية",en:"Food packaging project"},stage:{ar:"دراسة الجدوى والتصميم",en:"Feasibility & design"},progress:35,status:"in_progress",updatedAt:"2026-12-03"},
  {id:"PROJECT-DEMO-002",reference:"PRJ-DEMO-002",isDemo:true,name:{ar:"مشروع مكونات هندسية",en:"Engineering components project"},stage:{ar:"مراجعة التراخيص",en:"Licensing review"},progress:62,status:"review",updatedAt:"2026-12-05"}
 ],
 services:[
  {id:"SVC-DEMO-01",isDemo:true,name:{ar:"الدعم القانوني والتراخيص",en:"Legal & licensing support"},description:{ar:"إرشاد حول مسارات التراخيص والمتطلبات التنظيمية.",en:"Guidance on licensing pathways and regulatory requirements."},category:{ar:"تأسيس وامتثال",en:"Setup & compliance"}},
  {id:"SVC-DEMO-02",isDemo:true,name:{ar:"الدراسات والجدوى",en:"Studies & feasibility"},description:{ar:"دعم إعداد الدراسات الأولية وتقييم احتياجات المشروع.",en:"Support for preliminary studies and project needs assessment."},category:{ar:"تخطيط",en:"Planning"}},
  {id:"SVC-DEMO-03",isDemo:true,name:{ar:"الموارد البشرية",en:"Human resources"},description:{ar:"ربط احتياجات المشروع بخدمات الموارد البشرية.",en:"Connect project needs with HR support services."},category:{ar:"تشغيل",en:"Operations"}},
  {id:"SVC-DEMO-04",isDemo:true,name:{ar:"التوريد وسلاسل الإمداد",en:"Procurement & supply"},description:{ar:"تنسيق احتياجات التوريد والخدمات المساندة.",en:"Coordinate procurement and supporting supply needs."},category:{ar:"تشغيل",en:"Operations"}}
 ]
};
export interface EgidDataPort { getSnapshot(): Promise<DashboardSnapshot> }
export const mockAdapter: EgidDataPort = { async getSnapshot(){ return structuredClone(snapshot); } };
