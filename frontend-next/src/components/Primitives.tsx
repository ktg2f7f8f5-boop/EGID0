import type { ButtonHTMLAttributes, ReactNode } from "react";
export function Button({variant="primary",children,...props}:{variant?:"primary"|"secondary"|"quiet";children:ReactNode}&ButtonHTMLAttributes<HTMLButtonElement>){return <button className={`button button-${variant}`} {...props}>{children}</button>}
export function Panel({children,className=""}:{children:ReactNode;className?:string}){return <section className={`panel ${className}`}>{children}</section>}
export function DemoTag(){return <span className="demo-tag">DEMO</span>}
export function EmptyState({title,description}:{title:string;description:string}){return <div className="empty-state"><span className="empty-icon">◇</span><strong>{title}</strong><p>{description}</p></div>}
export function SectionTitle({eyebrow,title,description,action}:{eyebrow:string;title:string;description?:string;action?:ReactNode}){return <div className="section-title"><div><span className="eyebrow">{eyebrow}</span><h2>{title}</h2>{description&&<p>{description}</p>}</div>{action}</div>}
