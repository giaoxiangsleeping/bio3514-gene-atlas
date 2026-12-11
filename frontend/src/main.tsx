import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, ArrowDownRight, ArrowLeft, ArrowRight, BookOpen, ChevronLeft, ChevronRight, Dna, ExternalLink, FlaskConical, GitMerge, Layers3, LogIn, LogOut, Microscope, Search, ShieldCheck, SlidersHorizontal } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { GeneSets } from './GeneSets'
import { StatisticsPage } from './Statistics'
import { ImportsPage } from './Imports'
import { GoIntersection } from './GoIntersection'
import './style.css'

type Gene = { id: number; external_id: string; namespace: string; symbol: string | null; species_id: number }
type GeneDetail = Gene & { aliases: string[]; proteins: {accession: string; name: string | null}[] }
type Annotation = { external_id: string; go_id: string; go_name: string; aspect: string; qualifier: string; is_not: boolean; evidence_code: string; reference: string; assigned_by: string }
type Result<T> = { items: T[]; page: number; page_size: number; total: number }
type UserSession = {username: string; role: string; csrf_token: string}
type Snapshot = {quickgo_id:number;uniprot_id:number;retrieved_at:string;uniprot_release:string|null}

function useApi<T>(url: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    if (!url) { setData(null); setError(''); setLoading(false); return }
    const controller = new AbortController()
    setData(null); setLoading(true); setError('')
    fetch(url, { signal: controller.signal }).then(async response => {
      const body = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(body.error || `请求失败 (${response.status})`)
      setData(body as T)
    }).catch(err => { if (err.name !== 'AbortError') setError(err.message || '无法连接服务') })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [url])
  return {data, error, loading}
}
function initialLocation() { return window.location.pathname + window.location.search }
function App() {
  const [location, setLocation] = useState(initialLocation)
  const [user,setUser] = useState<UserSession | null>(null)
  const [authStatus,setAuthStatus] = useState<'loading'|'ready'|'error'>('loading')
  const [authMessage,setAuthMessage] = useState('')
  const [snapshot,setSnapshot] = useState(() => sessionStorage.getItem('geneAtlasSnapshot') || '')
  const [snapshots,setSnapshots] = useState<Snapshot[]>([])
  const [snapshotError,setSnapshotError] = useState('')
  useEffect(() => {
    const controller=new AbortController()
    fetch('/api/v1/snapshots',{signal:controller.signal}).then(async r=>{if(!r.ok)throw new Error('无法获取快照列表');return r.json()}).then(d=>setSnapshots(d.items)).catch(e=>{if(e.name!=='AbortError')setSnapshotError('无法获取快照列表，请刷新页面重试。')})
    return ()=>controller.abort()
  },[])
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/v1/auth/session', {signal:controller.signal}).then(async response => {
      if (response.status === 401) { setUser(null); setAuthStatus('ready'); return }
      if (!response.ok) throw new Error('无法检查登录状态')
      setUser(await response.json()); setAuthStatus('ready')
    }).catch(error => { if (error.name !== 'AbortError') { setAuthStatus('error'); setAuthMessage('无法连接登录服务，请确认后端已启动。') } })
    return () => controller.abort()
  }, [])
  useEffect(() => { const onPop = () => setLocation(initialLocation()); window.addEventListener('popstate',onPop); return () => window.removeEventListener('popstate',onPop) }, [])
  const current = new URL(location,window.location.origin)
  const match = current.pathname.match(/^\/genes\/(\d+)$/)
  const isLogin = current.pathname === '/login'
  const isSets = current.pathname === '/sets'
  const isStats = current.pathname === '/statistics'
  const isImports = current.pathname === '/imports'
  const isGo = current.pathname === '/go-intersection'
  const goTo = (url: string) => { window.history.pushState(null,'',url); setLocation(initialLocation()); window.scrollTo(0,0) }
  function chooseSnapshot(value:string) {
    setSnapshot(value)
    if(value) sessionStorage.setItem('geneAtlasSnapshot',value); else sessionStorage.removeItem('geneAtlasSnapshot')
    if((current.pathname==='/'||isGo) && current.searchParams.has('page')) { current.searchParams.delete('page'); goTo(current.pathname+current.search) }
  }
  async function logout() {
    if (!user) return
    setAuthMessage('')
    try {
      const response = await fetch('/api/v1/auth/logout', {method:'POST',headers:{'X-CSRF-Token':user.csrf_token}})
      if (response.status === 401) { setUser(null); return }
      if (!response.ok) throw new Error('退出失败，请刷新后重试。')
      setUser(null)
    } catch { setAuthMessage('退出失败，请检查后端连接后重试。') }
  }
  return <div className="app-shell">
    <aside className="sidebar">
      <button className="brand" onClick={() => goTo('/')} aria-label="返回基因检索"><span className="brand-icon"><Dna size={22}/></span><span><b>Gene Atlas</b><small>HUMAN ANNOTATIONS</small></span></button>
      <div className="sidebar-label">WORKSPACE <span>工作空间</span></div>
      <nav aria-label="主导航"><button className={!isSets&&!isStats&&!isImports&&!isGo?'nav-active':'nav-link'} onClick={() => goTo('/')}><Search size={18}/> 基因检索 {!isSets&&!isStats&&!isImports&&!isGo && <span className="active-dot"/>}</button><button className={isGo?'nav-active':'nav-link'} onClick={() => goTo('/go-intersection')}><GitMerge size={18}/> GO 共同检索 {isGo && <span className="active-dot"/>}</button><button className={isSets?'nav-active':'nav-link'} onClick={() => goTo('/sets')}><Layers3 size={18}/> 候选集合 {isSets && <span className="active-dot"/>}</button><button className={isStats?'nav-active':'nav-link'} onClick={() => goTo('/statistics')}><Activity size={18}/> 统计分析 {isStats && <span className="active-dot"/>}</button><button className={isImports?'nav-active':'nav-link'} onClick={() => goTo('/imports')}><BookOpen size={18}/> 导入记录 {isImports && <span className="active-dot"/>}</button></nav>
      <div className="sidebar-bottom"><div className="sidebar-note"><FlaskConical size={18}/><div><strong>探索基因的功能</strong><p>从标识符出发，追溯每一条功能证据。</p></div></div><div className="project-label">BIO3514 <span>课程项目</span></div></div>
    </aside>
    <main className="main"><header className="topbar"><div className="breadcrumb">工作空间 <span>/</span> {isLogin ? '维护者登录' : isGo ? 'GO 共同检索' : isSets ? '候选集合' : isStats ? '统计分析' : isImports ? '导入记录' : '基因检索'} {match && <><span>/</span> 基因详情</>}</div><div className="top-meta"><span className="live-dot"/> <span className="top-dataset">人类参考数据</span><span className="divider"/>{authStatus === 'loading' ? <span>检查登录状态…</span> : user ? <><span className="auth-user"><ShieldCheck size={15}/>{user.username}</span><button className="auth-top-button" onClick={logout}><LogOut size={14}/>退出</button></> : <button className="auth-top-button" onClick={()=>goTo('/login')}><LogIn size={14}/>维护者登录</button>}</div></header>
      {authMessage && <div className="auth-notice" role="alert">{authMessage}</div>}
      {!isLogin&&!isImports && <div className="snapshot-bar"><label htmlFor="snapshot">数据快照</label><select id="snapshot" value={snapshot} onChange={e=>chooseSnapshot(e.target.value)}><option value="">最新完整快照</option>{snapshots.map(s=><option key={s.quickgo_id} value={s.quickgo_id}>批次 #{s.uniprot_id} / #{s.quickgo_id} · {new Date(s.retrieved_at).toISOString().slice(0,10)} UTC</option>)}{snapshot&&!snapshots.some(s=>String(s.quickgo_id)===snapshot)&&<option value={snapshot}>所选快照不可用，请重新选择</option>}</select><span>基因名称与别名为当前保存值</span></div>}
      {snapshotError&&!isLogin&&!isImports&&<div className="auth-notice" role="alert">{snapshotError}</div>}
      {isLogin ? <Login user={user} onLogin={u=>{setUser(u);setAuthStatus('ready');setAuthMessage('');goTo('/sets')}} goTo={goTo}/> : isSets ? <GeneSets user={user} authStatus={authStatus} goTo={goTo} snapshot={snapshot}/> : isStats ? <StatisticsPage snapshot={snapshot}/> : isImports ? <ImportsPage isMaintainer={user?.role==='maintainer'}/> : isGo ? <GoIntersection search={current.search} snapshot={snapshot} goTo={goTo}/> : match ? <Detail geneId={Number(match[1])} search={current.search} goTo={goTo} snapshot={snapshot}/> : <SearchPage search={current.search} goTo={goTo} snapshot={snapshot}/>}
      <footer>GENE ATLAS <span>·</span> BIO3514 数据库原理课程项目 <span className="footer-right">UniProt / QuickGO</span></footer>
    </main>
  </div>
}
function Login({user,onLogin,goTo}:{user:UserSession|null;onLogin:(user:UserSession)=>void;goTo:(url:string)=>void}) {
  const [username,setUsername]=useState('')
  const [password,setPassword]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true)
    try {
      const response=await fetch('/api/v1/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})})
      if (response.status===401) { setError('用户名或密码不正确，请重试。'); return }
      if (!response.ok) { setError('登录服务暂时不可用，请稍后重试。'); return }
      const current:UserSession=await response.json()
      setPassword(''); onLogin(current)
    } catch { setError('无法连接登录服务，请确认后端已启动。') }
    finally { setBusy(false) }
  }
  return <div className="content login-content"><button className="back-link" onClick={()=>goTo('/')}><ArrowLeft size={16}/> 返回基因检索</button><div className="login-layout"><div className="login-intro"><div className="eyebrow"><span/> GENE ATLAS / WORKSPACE</div><h1>欢迎回来<span className="title-dot">.</span></h1><p>登录维护者账户，为后续的基因集合管理做好准备。</p><div className="login-aside"><ShieldCheck size={20}/><div><strong>维护者工作空间</strong><p>公开数据检索无需登录。登录后将可使用需要授权的管理功能。</p></div></div></div><Card className="login-card"><div className="section-kicker">ACCOUNT ACCESS</div><h2>维护者登录</h2><p className="login-subtitle">使用本机项目账户登录</p>{user ? <div className="login-signed">已登录为 <strong>{user.username}</strong>。<Button type="button" onClick={()=>goTo('/')}>返回检索</Button></div> : <form onSubmit={submit} className="login-form"><label><span>用户名</span><input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="username" maxLength={100} required placeholder="输入用户名"/></label><label><span>密码</span><input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" maxLength={256} required placeholder="输入密码"/></label>{error && <p className="login-error" role="alert">{error}</p>}<Button type="submit" disabled={busy} className="login-submit">{busy ? '正在登录…' : '登录工作空间'} <ArrowRight size={16}/></Button><p className="login-help">本机初始账户信息可在项目的 .env 文件中查看。</p></form>}</Card></div></div>
}
function SearchPage({search,goTo,snapshot}:{search:string;goTo:(url:string)=>void;snapshot:string}) {
  const params=new URLSearchParams(search); const q=params.get('q') || ''; const go=params.get('go') || ''; const page=Math.max(1,parseInt(params.get('page') || '1',10) || 1)
  const [input,setInput]=useState(q); const [term,setTerm]=useState(go)
  useEffect(()=>{setInput(q);setTerm(go)},[q,go])
  const query=new URLSearchParams({species:'9606',page:String(page),page_size:'10'}); if(q)query.set('q',q); if(go)query.set('go',go); if(snapshot)query.set('snapshot',snapshot)
  const {data,error,loading}=useApi<Result<Gene>>('/api/v1/genes?'+query.toString())
  function navigate(queryText:string, goText:string, p:number) { const n=new URLSearchParams(); if(queryText.trim()) n.set('q',queryText.trim()); if(goText.trim())n.set('go',goText.trim()); if(p>1)n.set('page',String(p)); goTo('/'+(n.toString()?'?'+n.toString():'')) }
  const pages=Math.max(1,Math.ceil((data?.total || 0)/10))
  return <div className="content"><div className="page-heading"><div><div className="eyebrow"><span/> HUMAN GENE EXPLORER</div><h1>基因检索<span className="title-dot">.</span></h1><p>从基因到功能，探索每一条注释背后的证据。</p></div><div className="heading-mark"><Dna size={62} strokeWidth={1}/></div></div>
    <section className="intro-strip"><div className="intro-icon"><Microscope size={22}/></div><div><strong>探索人类基因与蛋白质功能</strong><p>输入基因名、GeneID、别名或 UniProt 编号，查询公开数据中的直接注释。</p></div><span className="intro-tag">HOMO SAPIENS <ArrowDownRight size={15}/></span></section>
    <div className="section-top"><div><div className="section-kicker">01 / DISCOVER</div><h2>检索数据库</h2><p>通过标识符快速定位感兴趣的基因。</p></div><span className="dataset-chip"><span/> 人类 · Taxonomy 9606</span></div>
    <Card className="search-card"><form onSubmit={e=>{e.preventDefault();navigate(input,term,1)}}><div className="form-grid"><label><span>基因或蛋白质 <em>关键词</em></span><div className="input-wrap"><Search size={18}/><input value={input} onChange={e=>setInput(e.target.value)} placeholder="例如 NUDT4B、440672 或 A0A024RBG1" maxLength={100}/></div></label><label><span>GO 术语 <em>可选</em></span><div className="input-wrap"><SlidersHorizontal size={17}/><input value={term} onChange={e=>setTerm(e.target.value)} placeholder="例如 GO:0005515"/></div></label><Button type="submit" className="search-button"><Search size={16}/> 搜索</Button></div><div className="form-bottom"><span>仅显示直接正向 GO 注释，不包含 NOT 或祖先传播。</span>{(q||go) && <button type="button" onClick={()=>navigate('','',1)}>清除筛选</button>}</div></form></Card>
    <div className="results-heading"><div><h2>检索结果 <span>{data ? String(data.total).padStart(2,'0') : '—'}</span></h2><p>{q || go ? '当前筛选条件下的基因记录' : '浏览当前数据子集中的基因记录'}</p></div><div className="results-caption">数据来源 <strong>UniProt / QuickGO</strong></div></div>
    <Card className="results-card"><Table><TableHeader><TableRow><TableHead>基因名称</TableHead><TableHead>NCBI GENE ID</TableHead><TableHead>物种</TableHead><TableHead className="right">详情</TableHead></TableRow></TableHeader><TableBody>{data?.items.map(g=><TableRow key={g.id}><TableCell><button className="gene-link" onClick={()=>goTo(`/genes/${g.id}${search}`)}><span className="gene-glyph"><Dna size={16}/></span><span><strong>{g.symbol || '未命名'}</strong><small>Gene symbol</small></span></button></TableCell><TableCell><span className="mono">{g.external_id}</span></TableCell><TableCell><span className="species-pill"><span/> Homo sapiens</span></TableCell><TableCell className="right"><button className="view-button" onClick={()=>goTo(`/genes/${g.id}${search}`)} aria-label={`查看 ${g.symbol || g.external_id} 详情`}><ArrowRight size={17}/></button></TableCell></TableRow>)}</TableBody></Table>
      {loading && <div className="state" role="status">正在加载基因数据…</div>}{error && <div className="state error" role="alert">无法加载数据：{error}。请确认后端和数据库已启动。</div>}{!loading&&!error&&data?.items.length===0&&<div className="state">没有找到匹配的基因，请尝试其他关键词或清除筛选。</div>}
      <div className="pagination"><span>{data ? `共 ${data.total} 条 · 第 ${page} / ${pages} 页` : '数据加载中'}</span><div><Button variant="outline" size="sm" disabled={loading||page<=1} onClick={()=>navigate(q,go,page-1)}><ChevronLeft size={15}/> 上一页</Button><Button variant="outline" size="sm" disabled={loading||!data||page>=pages} onClick={()=>navigate(q,go,page+1)}>下一页 <ChevronRight size={15}/></Button></div></div></Card>
    <div className="footnote"><span className="note-icon">i</span><span>没有查到注释并不意味着该基因没有相应的生物学功能。当前数据为课程项目选取的子集。</span></div>
  </div>
}
function Detail({geneId,search,goTo,snapshot}:{geneId:number;search:string;goTo:(url:string)=>void;snapshot:string}) {
  const backParams=new URLSearchParams(search)
  const fromGo=backParams.get('from')==='go'
  if(fromGo)backParams.delete('from')
  const backTarget=fromGo?'/go-intersection?'+backParams.toString():'/'+search
  const {data:gene,error,loading}=useApi<GeneDetail>(`/api/v1/genes/${geneId}${snapshot?'?snapshot='+encodeURIComponent(snapshot):''}`)
  const [selected,setSelected]=useState(''); const [page,setPage]=useState(1)
  useEffect(()=>{setSelected('');setPage(1)},[geneId,snapshot])
  const accession=selected || gene?.proteins[0]?.accession || ''
  const annotations=useApi<Result<Annotation>>(accession?`/api/v1/proteins/${encodeURIComponent(accession)}/annotations?page=${page}&page_size=10${snapshot?'&snapshot='+encodeURIComponent(snapshot):''}`:null)
  const pages=Math.max(1,Math.ceil((annotations.data?.total||0)/10))
  const aspects:Record<string,string>={biological_process:'生物过程',molecular_function:'分子功能',cellular_component:'细胞组分'}
  return <div className="content detail-content"><button className="back-link" onClick={()=>goTo(backTarget)}><ArrowLeft size={16}/> 返回检索结果</button>{loading&&<div className="state">正在加载基因详情…</div>}{error&&<div className="state error">无法加载详情：{error}</div>}{gene&&<><div className="page-heading detail-heading"><div><div className="eyebrow"><span/> GENE PROFILE</div><h1>{gene.symbol || '未命名基因'}<span className="title-dot">.</span></h1><p>人类基因详情与蛋白质功能注释</p></div><div className="heading-mark"><Dna size={62} strokeWidth={1}/></div></div>
    <div className="detail-grid"><Card className="info-card"><div className="section-kicker">GENE IDENTITY</div><h2>基因信息</h2><dl><div><dt>NCBI Gene ID</dt><dd className="mono">{gene.external_id}</dd></div><div><dt>物种</dt><dd>Homo sapiens <span className="subtle">/ 9606</span></dd></div><div><dt>别名</dt><dd>{gene.aliases.length ? gene.aliases.join('、') : '暂无记录'}</dd></div></dl><a href={`https://www.ncbi.nlm.nih.gov/gene/${encodeURIComponent(gene.external_id)}`} target="_blank" rel="noreferrer" className="external">查看 NCBI Gene <ExternalLink size={14}/></a></Card>
    <Card className="info-card"><div className="section-kicker">LINKED PROTEINS</div><h2>关联蛋白质 <span className="count-pill">{gene.proteins.length}</span></h2>{gene.proteins.length ? <div className="protein-list">{gene.proteins.map(p=><button key={p.accession} className={accession===p.accession?'protein-row selected':'protein-row'} onClick={()=>{setSelected(p.accession);setPage(1)}}><span><strong>{p.accession}</strong><small>{p.name || '暂无名称'}</small></span><ArrowRight size={17}/></button>)}</div>:<p className="subtle">暂无关联蛋白质。</p>}</Card></div>
    <div className="results-heading annotations-heading"><div><div className="section-kicker">FUNCTIONAL EVIDENCE</div><h2>GO 功能注释 <span>{annotations.data?.total ?? '—'}</span></h2><p>{accession ? `显示 ${accession} 的直接注释与证据` : '选择蛋白质查看注释'}</p></div><span className="dataset-chip">包含正向及 NOT 注释</span></div>
    <Card className="results-card"><Table><TableHeader><TableRow><TableHead>GO 术语</TableHead><TableHead>类别 / 关系</TableHead><TableHead>证据</TableHead><TableHead>参考来源</TableHead></TableRow></TableHeader><TableBody>{annotations.data?.items.map(a=><TableRow key={a.external_id}><TableCell><span className="term-id">{a.go_id}</span><small className="cell-sub">{a.go_name}</small></TableCell><TableCell>{aspects[a.aspect]||a.aspect}<small className="cell-sub">{a.qualifier} {a.is_not && <strong className="not-badge">NOT</strong>}</small></TableCell><TableCell><span className="evidence-badge">{a.evidence_code}</span></TableCell><TableCell><span className="mono">{a.reference}</span><small className="cell-sub">{a.assigned_by}</small></TableCell></TableRow>)}</TableBody></Table>{annotations.loading&&<div className="state">正在加载注释…</div>}{annotations.error&&<div className="state error" role="alert">无法加载注释：{annotations.error}</div>}{!annotations.loading&&!annotations.error&&annotations.data?.total===0&&<div className="state">当前快照中没有查到注释，不代表该蛋白质没有功能。</div>}{annotations.data&&<div className="pagination"><span>共 {annotations.data.total} 条 · 第 {page} / {pages} 页</span><div><Button variant="outline" size="sm" disabled={page<=1} onClick={()=>setPage(page-1)}><ChevronLeft size={15}/> 上一页</Button><Button variant="outline" size="sm" disabled={page>=pages} onClick={()=>setPage(page+1)}>下一页 <ChevronRight size={15}/></Button></div></div>}</Card><div className="footnote"><span className="note-icon">i</span><span>注释来源于公开数据库，证据类型和参考来源逐条保留。NOT 标记表示否定注释。</span></div></>}</div>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>)
