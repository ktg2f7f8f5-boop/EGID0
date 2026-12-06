import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './styles.css'

type BoundaryState = { hasError: boolean }

class AppErrorBoundary extends React.Component<React.PropsWithChildren, BoundaryState> {
  state: BoundaryState = { hasError: false }

  static getDerivedStateFromError(): BoundaryState {
    return { hasError: true }
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.error('EGID application render failed:', error, info.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <main dir="rtl" lang="ar" style={{minHeight:'100vh',display:'grid',placeItems:'center',padding:24,boxSizing:'border-box',background:'#f3f6f8',fontFamily:'system-ui,Tahoma,Arial,sans-serif'}}>
          <section role="alert" style={{width:'min(560px,100%)',boxSizing:'border-box',padding:32,border:'1px solid #e3e8eb',borderRadius:20,background:'#fff',textAlign:'center',color:'#102b3f'}}>
            <img src={`${import.meta.env.BASE_URL}egid-primary-emblem.jpg`} alt="شعار EGID" style={{width:88,height:88,objectFit:'contain'}} />
            <h1>بوابة مصر للتنمية الصناعية</h1>
            <p style={{lineHeight:1.9,color:'#657783'}}>تعذر عرض أحد مكونات الصفحة. لم نفقد بياناتك المحفوظة محليًا.</p>
            <button type="button" onClick={() => window.location.reload()} style={{border:0,borderRadius:10,padding:'12px 22px',background:'#102b3f',color:'#fff',fontWeight:700,cursor:'pointer'}}>إعادة تحميل البوابة</button>
          </section>
        </main>
      )
    }
    return this.props.children
  }
}

const rootElement = document.getElementById('root')
if (rootElement) {
  ReactDOM.createRoot(rootElement).render(
    <React.StrictMode>
      <AppErrorBoundary><App /></AppErrorBoundary>
    </React.StrictMode>,
  )
}
