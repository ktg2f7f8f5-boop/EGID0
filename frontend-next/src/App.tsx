import { useEffect, useMemo, useState } from "react";
import { navigation, workspaces, workspaceHome, type PageId, type Workspace } from "./app/navigation";
import { mockAdapter } from "./data/mock-adapter";
import type { DashboardSnapshot } from "./domain/contracts";
import { messages, type Locale, type MessageKey } from "./localization/messages";
import WorkspacePage from "./pages/WorkspacePage";
import ClientHubPage from "./pages/ClientHubPage";
import "./design-system/tokens.css";

export default function App(){
 const [locale,setLocale]=useState<Locale>("ar");
 const [workspace,setWorkspace]=useState<Workspace>("public");
 const [page,setPage]=useState<PageId>("overview");
 const [data,setData]=useState<DashboardSnapshot|null>(null);
 const [loading,setLoading]=useState(true);
 const [globalSearch,setGlobalSearch]=useState("");
 const [searchOpen,setSearchOpen]=useState(false);
 const t=(key:MessageKey)=>messages[locale][key];
 const rtl=locale==="ar";
 const searchCatalog=[
  ["العقارات الصناعية","Industrial properties","الأصول المعتمدة التحقق المساحة المنطقة البيع الإيجار","properties"],
  ["طلباتي ومشاريعي وحجوزاتي","My requests projects bookings","سلة العمل الاستفسارات المواعيد التواصل","clientHub"],
  ["دورة الوساطة والمطابقة","Brokerage lifecycle matching","التأهيل المعاينة التفاوض العرض الرسمي التعاقد العمولة الإغلاق","brokerage"],
  ["رحلة المشروع الصناعي","Industrial project lifecycle","الفكرة الأرض التأسيس التخصيص الجدوى التصميم التراخيص الإنشاءات التشغيل الإنتاج الجودة التصدير","projects"],
  ["اعتماد الأصول والتحقق","Asset approval and verification","المالك المفوض مراجعة اعتماد نشر تعليق","platformMap"],
  ["الخدمات ومقدمو الخدمة","Services and providers","دراسات الجدوى التراخيص الموارد البشرية التوريد المالية الجودة التسويق الخبراء","services"],
  ["إدارة الصفقات وغرفة الصفقة","Deal management and deal room","المعاينة المحضر التفاوض العروض التعاقد","dealRoom"],
  ["المراجعة والاعتماد والردود الرسمية","Review approvals and official replies","مسودة اعتماد إرسال حوكمة RACI","admin"],
  ["الأدوار وعزل الصلاحيات","Roles and permission isolation","عميل مالك عمليات مالية مقدم خدمة مدير نظام","platformMap"],
  ["التواصل والبريد وواتساب","Contact email WhatsApp","الهاتف موعد مناسب قناة الإرسال","clientHub"],
  ["سلة العمل ومراجعة الطلب","Work basket and request review","إضافة تعديل حذف تأكيد","clientHub"],
  ["خريطة المنصة الكاملة","Complete platform map","الشاشات الوحدات المسارات محتوى المنظومة","platformMap"],
  ["ملف العميل والشركة","Client company profile","بيانات ممثل الشركة التواصل","profile"],
  ["الحجوزات والمعاينات","Bookings and viewings","المواعيد تعديل تأكيد إلغاء","bookings"],
  ["المفضلة والمقارنة","Favorites and comparison","حفظ عقار مقارنة المساحة المنطقة","favorites"],
  ["التراخيص والامتثال","Licensing and compliance","تأسيس بناء تشغيل سجل صناعي","licensing"],
  ["الخدمات التخصصية","Specialist services","موارد بشرية توريد مالية لوجستيات خبراء","specialists"],
  ["إدارة علاقات العملاء","CRM","عملاء متابعة تكليفات","crm"],
  ["المراجعة والاعتماد","Review and approvals","رد رسمي مسودة مراجعة اعتماد","approvals"],
  ["التقارير والمؤشرات","Reports and KPIs","مؤشرات أداء تقارير","reports"]
 ];
 const searchResults=[...navigation.filter(item=>(item.workspace==="public"||item.workspace===workspace)&&((t(item.labelKey as MessageKey)+" "+t(item.descriptionKey as MessageKey)).toLowerCase().includes(globalSearch.toLowerCase()))).map(item=>({id:item.id,title:t(item.labelKey as MessageKey),description:t(item.descriptionKey as MessageKey)})),...searchCatalog.filter(row=>row.join(" ").toLowerCase().includes(globalSearch.toLowerCase())).map(row=>({id:row[3] as PageId,title:rtl?row[0]:row[1],description:row[2]}))].filter((item,index,all)=>all.findIndex(x=>x.id===item.id&&x.title===item.title)===index);
 useEffect(()=>{let active=true;mockAdapter.getSnapshot().then(result=>{if(active)setData(result)}).catch(()=>{if(active)setData(null)}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[]);
 const items=useMemo(()=>navigation.filter(item=>item.workspace==="public"||item.workspace===workspace),[workspace]);
 function changeWorkspace(next:Workspace){setWorkspace(next);setPage(workspaceHome[next]);}
 function navigate(next:PageId){setPage(next);const item=navigation.find(x=>x.id===next);if(item&&item.workspace!=="public")setWorkspace(item.workspace);}
 return <div className="app-shell" dir={rtl?"rtl":"ltr"} lang={locale}>
  <div className="demo-ribbon"><span>●</span> {t("demo")} <span className="ribbon-note">{t("demoNotice")}</span></div>
  <header className="topbar"><a className="brand" href="#home" onClick={e=>{e.preventDefault();changeWorkspace("public")}}><span className="brand-mark">E</span><span><strong>EGID</strong><small>{t("brand")}</small></span></a><div className="header-tools"><div className="search-wrap"><label className="global-search"><span>⌕</span><input value={globalSearch} onFocus={()=>setSearchOpen(true)} onChange={e=>{setGlobalSearch(e.target.value);setSearchOpen(true)}} onKeyDown={e=>{if(e.key==="Escape")setSearchOpen(false);if(e.key==="Enter"&&searchResults[0]){navigate(searchResults[0].id);setSearchOpen(false);setGlobalSearch("")}}} placeholder={t("search")} aria-label={t("search")}/></label>{searchOpen&&globalSearch&&<div className="search-results">{searchResults.map(item=><button key={item.id} onClick={()=>{navigate(item.id);setSearchOpen(false);setGlobalSearch("")}}><strong>{item.title}</strong><small>{item.description}</small></button>)}{!searchResults.length&&<span>{rtl?"لا توجد نتائج":"No results"}</span>}</div>}</div><button className="icon-button basket-shortcut" onClick={()=>navigate("clientHub")} aria-label={rtl?"سلة العمل":"Work basket"}>▣<b>2</b></button><button className="icon-button" aria-label={t("notifications")}>♧</button><button className="language-button" onClick={()=>setLocale(rtl?"en":"ar")}>{t("language")}</button></div></header>
  <div className="workspace-switcher"><div className="workspace-label">{t("workspace")}</div>{workspaces.map(w=><button key={w.id} className={workspace===w.id?"workspace-tab selected":"workspace-tab"} onClick={()=>changeWorkspace(w.id)}>{t(w.labelKey as MessageKey)}</button>)}</div>
  <div className="app-body"><aside className="sidebar"><div className="sidebar-caption">{t("workspace")}</div>{items.map(item=><button key={item.id} className={page===item.id?"side-link current":"side-link"} onClick={()=>navigate(item.id)}><span className="side-dot"/>{t(item.labelKey as MessageKey)}</button>)}<div className="sidebar-bottom"><span className="demo-avatar">D</span><div><strong>{rtl?"مستخدم تجريبي":"Demo user"}</strong><small>{rtl?"حساب معاينة":"Preview account"}</small></div></div></aside>
   <main className="main-content"><div className="breadcrumbs"><span>EGID</span><span>/</span><span>{t(workspaces.find(w=>w.id===workspace)!.labelKey as MessageKey)}</span><span>/</span><strong>{t(navigation.find(n=>n.id===page)!.labelKey as MessageKey)}</strong></div>
    {page==="clientHub"?<ClientHubPage locale={locale}/>:loading?<div className="loading-panel"><span className="spinner"/>{rtl?"جارٍ تحميل البيانات التجريبية…":"Loading synthetic data…"}</div>:data?<WorkspacePage page={page} locale={locale} t={t} data={data} onNavigate={navigate}/>:<div className="error-panel"><strong>{rtl?"تعذر تحميل بيانات المعاينة":"Preview data could not be loaded"}</strong><button onClick={()=>location.reload()}>{rtl?"إعادة المحاولة":"Retry"}</button></div>}
    <footer className="content-footer"><span>EGID · FRONTEND PREVIEW</span><span>{t("footer")}</span></footer>
   </main></div>
 </div>
}
