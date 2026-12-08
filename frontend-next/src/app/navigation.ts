export type Workspace = "public" | "client" | "owner" | "operations" | "admin";
export type PageId = "overview" | "clientHub" | "platformMap" | "properties" | "brokerage" | "dealRoom" | "request" | "projects" | "services" | "serviceRequest" | "owner" | "operations" | "admin" | "profile" | "qualification" | "bookings" | "favorites" | "licensing" | "specialists" | "crm" | "approvals" | "reports" | "notifications" | "policies" | "publicContact";
export type NavItem = { id: PageId; labelKey: string; workspace: Workspace; descriptionKey: string };
export const workspaces: { id: Workspace; labelKey: string }[] = [
 {id:"public",labelKey:"publicSite"},{id:"client",labelKey:"clientSpace"},{id:"owner",labelKey:"ownerSpace"},{id:"operations",labelKey:"operationsSpace"},{id:"admin",labelKey:"adminSpace"}
];
export const navigation: NavItem[] = [
 {id:"overview",labelKey:"overview",workspace:"public",descriptionKey:"overviewDesc"},
 {id:"platformMap",labelKey:"platformMap",workspace:"public",descriptionKey:"platformMapDesc"},
 {id:"properties",labelKey:"properties",workspace:"public",descriptionKey:"propertyDesc"},
 {id:"services",labelKey:"services",workspace:"public",descriptionKey:"servicesDesc"},
 {id:"policies",labelKey:"policies",workspace:"public",descriptionKey:"policiesDesc"},
 {id:"publicContact",labelKey:"publicContact",workspace:"public",descriptionKey:"publicContactDesc"},
 {id:"clientHub",labelKey:"clientHub",workspace:"client",descriptionKey:"clientHubDesc"},
 {id:"profile",labelKey:"profile",workspace:"client",descriptionKey:"profileDesc"},
 {id:"qualification",labelKey:"qualification",workspace:"client",descriptionKey:"qualificationDesc"},
 {id:"favorites",labelKey:"favorites",workspace:"client",descriptionKey:"favoritesDesc"},
 {id:"bookings",labelKey:"bookings",workspace:"client",descriptionKey:"bookingsDesc"},
 {id:"brokerage",labelKey:"brokerage",workspace:"client",descriptionKey:"brokerageDesc"},
 {id:"request",labelKey:"newRequest",workspace:"client",descriptionKey:"brokerageDesc"},
 {id:"dealRoom",labelKey:"dealRoom",workspace:"client",descriptionKey:"dealRoomDesc"},
 {id:"projects",labelKey:"projects",workspace:"client",descriptionKey:"projectsDesc"},
 {id:"licensing",labelKey:"licensing",workspace:"client",descriptionKey:"licensingDesc"},
 {id:"services",labelKey:"services",workspace:"public",descriptionKey:"servicesDesc"},
 {id:"specialists",labelKey:"specialists",workspace:"client",descriptionKey:"specialistsDesc"},
 {id:"serviceRequest",labelKey:"serviceRequest",workspace:"client",descriptionKey:"serviceRequestDesc"},
 {id:"notifications",labelKey:"notificationsCenter",workspace:"client",descriptionKey:"notificationsDesc"},
 {id:"owner",labelKey:"owner",workspace:"owner",descriptionKey:"ownerDesc"},
 {id:"operations",labelKey:"operations",workspace:"operations",descriptionKey:"operationsDesc"},
 {id:"crm",labelKey:"crm",workspace:"operations",descriptionKey:"crmDesc"},
 {id:"approvals",labelKey:"approvals",workspace:"operations",descriptionKey:"approvalsDesc"},
 {id:"reports",labelKey:"reports",workspace:"admin",descriptionKey:"reportsDesc"},
 {id:"admin",labelKey:"admin",workspace:"admin",descriptionKey:"adminDesc"}
];
export const workspaceHome: Record<Workspace, PageId> = {public:"overview",client:"clientHub",owner:"owner",operations:"operations",admin:"admin"};
