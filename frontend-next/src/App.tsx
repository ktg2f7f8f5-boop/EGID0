import { useMemo, useState } from "react";
import type { Locale } from "./mock-data";
import { demoProperties } from "./mock-data";

type Section = "overview" | "properties" | "brokerage" | "projects" | "services" | "admin";

const copy = {
  ar: {
    brand: "بوابة مصر للتنمية الصناعية",
    subtitle: "منصة مؤسسية لإدارة رحلة الاستثمار الصناعي",
    demo: "بيئة تجريبية — بيانات اصطناعية",
    overview: "الرئيسية",
    properties: "العقارات الصناعية",
    brokerage: "طلبات الوساطة",
    projects: "ملف المشروع",
    services: "الخدمات",
    admin: "الإدارة",
    explore: "استكشف الفرص الصناعية",
    intro: "من نقطة اتصال واحدة، ننسق رحلة المستثمر من اختيار الأصل الصناعي إلى متابعة الخدمات والمراحل التالية.",
    listings: "عروض تجريبية",
    requests: "طلبات الوساطة",
    projectsCount: "ملفات المشروعات",
    servicesCount: "قطاعات وخدمات",
    featured: "نماذج من العقارات",
    viewAll: "عرض الكل",
    sale: "للبيع",
    lease: "للإيجار",
    area: "المساحة",
    zone: "المنطقة",
    demoTag: "نموذج تجريبي",
    language: "English",
    portal: "مساحة العرض",
    footer: "جميع البيانات المعروضة هنا اصطناعية لأغراض التصميم والاختبار فقط."
  },
  en: {
    brand: "Egypt Industrial Development Gateway",
    subtitle: "An integrated platform for the industrial investment journey",
    demo: "DEMO ENVIRONMENT — SYNTHETIC DATA",
    overview: "Overview",
    properties: "Industrial properties",
    brokerage: "Brokerage requests",
    projects: "Project file",
    services: "Services",
    admin: "Administration",
    explore: "Explore industrial opportunities",
    intro: "One coordinated entry point for industrial investors, from property discovery to project services and next steps.",
    listings: "Demo listings",
    requests: "Brokerage requests",
    projectsCount: "Project files",
    servicesCount: "Service sectors",
    featured: "Property examples",
    viewAll: "View all",
    sale: "For sale",
    lease: "For lease",
    area: "Area",
    zone: "Zone",
    demoTag: "DEMO RECORD",
    language: "العربية",
    portal: "Preview portal",
    footer: "All records shown here are synthetic and provided for interface design and testing only."
  }
} as const;

const nav: Section[] = ["overview", "properties", "brokerage", "projects", "services", "admin"];

export default function App() {
  const [locale, setLocale] = useState<Locale>("ar");
  const [section, setSection] = useState<Section>("overview");
  const t = copy[locale];
  const rtl = locale === "ar";
  const properties = useMemo(() => demoProperties, []);

  return (
    <div className="app-shell" dir={rtl ? "rtl" : "ltr"} lang={locale}>
      <div className="demo-ribbon">{t.demo}</div>
      <header className="topbar">
        <a className="brand" href="#home" onClick={() => setSection("overview")}>
          <span className="brand-mark">E</span>
          <span><strong>EGID</strong><small>{t.brand}</small></span>
        </a>
        <div className="top-actions">
          <span className="portal-label">{t.portal}</span>
          <button className="language-button" onClick={() => setLocale(rtl ? "en" : "ar")}>{t.language}</button>
        </div>
      </header>

      <nav className="main-nav" aria-label={rtl ? "التنقل الرئيسي" : "Main navigation"}>
        {nav.map((item) => (
          <button key={item} className={section === item ? "nav-item active" : "nav-item"} onClick={() => setSection(item)}>
            {t[item]}
          </button>
        ))}
      </nav>

      <main id="home">
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow">EGYPT INDUSTRIAL DEVELOPMENT GATEWAY</span>
            <h1>{section === "overview" ? t.explore : t[section]}</h1>
            <p>{t.intro}</p>
            <div className="hero-actions">
              <button className="primary-button" onClick={() => setSection("properties")}>{t.properties}</button>
              <button className="secondary-button" onClick={() => setSection("brokerage")}>{t.brokerage}</button>
            </div>
          </div>
          <div className="hero-visual" aria-hidden="true">
            <div className="visual-grid"></div>
            <div className="factory-shape"><span></span><span></span><span></span></div>
            <div className="visual-caption">INDUSTRIAL INVESTMENT / EGYPT</div>
          </div>
        </section>

        <section className="stats-grid" aria-label={rtl ? "مؤشرات توضيحية" : "Illustrative metrics"}>
          <article className="stat-card"><span>{t.listings}</span><strong>02</strong><small>{t.demoTag}</small></article>
          <article className="stat-card"><span>{t.requests}</span><strong>—</strong><small>{t.demoTag}</small></article>
          <article className="stat-card"><span>{t.projectsCount}</span><strong>—</strong><small>{t.demoTag}</small></article>
          <article className="stat-card"><span>{t.servicesCount}</span><strong>11</strong><small>{t.demoTag}</small></article>
        </section>

        <section className="content-section">
          <div className="section-heading">
            <div><span className="eyebrow">CURATED INDUSTRIAL ASSETS</span><h2>{t.featured}</h2></div>
            <button className="text-button" onClick={() => setSection("properties")}>{t.viewAll} ←</button>
          </div>
          <div className="property-grid">
            {properties.map((property) => (
              <article className="property-card" key={property.id}>
                <div className="property-art"><span className="demo-chip">{t.demoTag}</span><div className="warehouse-icon">▥</div></div>
                <div className="property-body">
                  <div className="property-meta"><span>{rtl ? property.type : property.typeEn}</span><span>{property.transaction === "sale" ? t.sale : t.lease}</span></div>
                  <h3>{rtl ? property.title : property.titleEn}</h3>
                  <p>{t.zone}: {rtl ? property.zone : property.zoneEn}</p>
                  <strong>{t.area}: {property.areaM2.toLocaleString(locale)} m²</strong>
                </div>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer className="footer"><strong>EGID</strong><span>{t.footer}</span></footer>
    </div>
  );
}