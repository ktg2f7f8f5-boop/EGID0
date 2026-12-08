export type Locale = "ar" | "en";

export type Property = {
  id: string;
  title: string;
  titleEn: string;
  type: string;
  typeEn: string;
  zone: string;
  zoneEn: string;
  areaM2: number;
  transaction: "sale" | "lease";
  demo: true;
  verification: "verified-demo";
};

export const demoProperties: Property[] = [
  {
    id: "DEMO-IND-001",
    title: "أرض صناعية نموذجية",
    titleEn: "Industrial land — demo",
    type: "أرض صناعية",
    typeEn: "Industrial land",
    zone: "العاشر من رمضان",
    zoneEn: "10th of Ramadan",
    areaM2: 5000,
    transaction: "sale",
    demo: true,
    verification: "verified-demo"
  },
  {
    id: "DEMO-IND-002",
    title: "وحدة صناعية نموذجية",
    titleEn: "Industrial unit — demo",
    type: "مصنع",
    typeEn: "Factory",
    zone: "العاشر من رمضان",
    zoneEn: "10th of Ramadan",
    areaM2: 2400,
    transaction: "lease",
    demo: true,
    verification: "verified-demo"
  }
];