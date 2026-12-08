export type Workspace = "public" | "client" | "owner" | "operations" | "admin";
export type PageId = "overview" | "clientHub" | "platformMap" | "properties" | "brokerage" | "dealRoom" | "request" | "projects" | "services" | "serviceRequest" | "owner" | "operations" | "admin";
export type NavItem = { id: PageId; labelKey: string; workspace: Workspace; descriptionKey: string };
export const workspaces: { id: Workspace; labelKey: string }[] = [
 {id:"public",labelKey:"publicSite"},{id:"client",labelKey:"clientSpace"},{id:"owner",labelKey:"ownerSpace"},{id:"operations",labelKey:"operationsSpace"},{id:"admin",labelKey:"adminSpace"}
];
export const navigation: NavItem[] = [
 {id:"overview",labelKey:"overview",workspace:"public",descriptionKey:"overviewDesc"},
 {id:"platformMap",labelKey:"platformMap",workspace:"public",descriptionKey:"platformMapDesc"},
 {id:"clientHub",labelKey:"clientHub",workspace:"client",descriptionKey:"clientHubDesc"},
 {id:"properties",labelKey:"properties",workspace:"public",descriptionKey:"propertyDesc"},
 {id:"brokerage",labelKey:"brokerage",workspace:"client",descriptionKey:"brokerageDesc"},
 {id:"request",labelKey:"newRequest",workspace:"client",descriptionKey:"brokerageDesc"},
 {id:"dealRoom",labelKey:"dealRoom",workspace:"client",descriptionKey:"dealRoomDesc"},
 {id:"projects",labelKey:"projects",workspace:"client",descriptionKey:"projectsDesc"},
 {id:"services",labelKey:"services",workspace:"public",descriptionKey:"servicesDesc"},
 {id:"serviceRequest",labelKey:"serviceRequest",workspace:"client",descriptionKey:"serviceRequestDesc"},
 {id:"owner",labelKey:"owner",workspace:"owner",descriptionKey:"ownerDesc"},
 {id:"operations",labelKey:"operations",workspace:"operations",descriptionKey:"operationsDesc"},
 {id:"admin",labelKey:"admin",workspace:"admin",descriptionKey:"adminDesc"}
];
export const workspaceHome: Record<Workspace, PageId> = {public:"overview",client:"clientHub",owner:"owner",operations:"operations",admin:"admin"};
