export type DemoRecord = { id:string; isDemo:true; updatedAt:string };
export type PropertyRecord = DemoRecord & { title:{ar:string;en:string}; category:{ar:string;en:string}; zone:{ar:string;en:string}; areaM2:number; transaction:"sale"|"lease"; verification:"verified-demo"|"under-review-demo" };
export type BrokerageCase = DemoRecord & { reference:string; customer:{ar:string;en:string}; stage:{ar:string;en:string}; status:"review"|"in_progress"|"completed"; assignedTo:{ar:string;en:string} };
export type ProjectRecord = DemoRecord & { reference:string; name:{ar:string;en:string}; stage:{ar:string;en:string}; progress:number; status:"in_progress"|"review"|"completed" };
export type ServiceRecord = { id:string; isDemo:true; name:{ar:string;en:string}; description:{ar:string;en:string}; category:{ar:string;en:string} };
export type DashboardSnapshot = { properties:PropertyRecord[]; cases:BrokerageCase[]; projects:ProjectRecord[]; services:ServiceRecord[] };
