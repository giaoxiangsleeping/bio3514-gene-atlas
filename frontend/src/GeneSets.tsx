import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, Download, GitCompareArrows, Layers3, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'

type UserSession = { username: string; role: string; csrf_token: string }
type Gene = { id:number; symbol:string|null; external_id:string; namespace:string }
type SetSummary = {id:number;name:string;version:number;member_count:number}
type SetDetail = {id:number;name:string;version:number;members:Gene[]}
type Comparison = {left:{name:string};right:{name:string};intersection:Gene[];union:Gene[];left_only:Gene[];right_only:Gene[]}
type Status = 'loading'|'ready'|'error'
type HistoryEvent = {id:number;set_id:number;action:string;version:number;created_at:string;details:{name?:string;old_name?:string;new_name?:string;gene_ids?:number[];gene_id?:number}}

async function api<T>(url:string,options:RequestInit={}):Promise<T> {
  const response=await fetch(url,options)
  const body=await response.json().catch(()=>({}))
  if (!response.ok) {
    const message=response.status===401?'登录已过期，请重新登录。':response.status===403?'没有权限执行此操作，请刷新登录状态。':response.status===409?(body.error?.includes('already exists')?'集合名称已存在，请换一个名称。':'集合已被修改，已为你刷新，请重试。'):response.status===404?'集合或基因不存在，请刷新后重试。':response.status===400?'输入内容无效，请检查后重试。':'服务暂时不可用，请稍后重试。'
    throw new Error(message)
  }
  return body as T
}
function writeOptions(method:string,body:unknown,csrf:string):RequestInit {return {method,headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)}}
function GeneLabels({items}:{items:Gene[]}) { return items.length ? <div className="set-tags">{items.map(g=><span key={g.id} className="set-tag"><strong>{g.symbol || '未命名'}</strong><small>{g.external_id}</small></span>)}</div> : <p className="set-empty-inline">没有基因</p> }

function HistoryPanel() {
  const [items,setItems]=useState<HistoryEvent[]|null>(null)
  const [loading,setLoading]=useState(false)
  const [error,setError]=useState('')
  const labels:Record<string,string>={create:'创建集合',rename:'重命名',add_members:'添加成员',remove_member:'移除成员',delete:'删除集合'}
  async function load() {
    setLoading(true);setError('')
    try {const result=await api<{items:HistoryEvent[]}>('/api/v1/gene-sets/history');setItems(result.items)}
    catch(e){setError((e as Error).message)}finally{setLoading(false)}
  }
  return <Card className="set-panel"><div className="set-panel-heading"><div><div className="section-kicker">ACTIVITY HISTORY</div><h2>集合操作记录</h2><p>展示最近 200 条记录；启用历史记录以前的操作无法追溯。</p></div><Button variant="outline" size="sm" disabled={loading} onClick={load}>{loading?'加载中…':items?'刷新记录':'查看记录'}</Button></div>
    {error&&<p role="alert">{error}</p>}{items?.length===0&&<p className="set-empty-inline">暂无记录。</p>}
    {items&&items.length>0&&<div className="set-member-list">{items.map(item=><div className="set-gene-row" key={item.id}><div><strong>{labels[item.action]||item.action} · 集合 #{item.set_id}</strong><small>{new Date(item.created_at).toLocaleString()} · 版本 {item.version}{item.details.name?` · ${item.details.name}`:''}{item.details.old_name?` · ${item.details.old_name} → ${item.details.new_name}`:''}{item.details.gene_ids?` · ${item.details.gene_ids.length} 个基因`:''}{item.details.gene_id?` · 基因 ID ${item.details.gene_id}`:''}</small></div></div>)}</div>}
  </Card>
}

export function GeneSets({user,authStatus,goTo,snapshot}:{user:UserSession|null;authStatus:Status;goTo:(url:string)=>void;snapshot:string}) {
  const [sets,setSets]=useState<SetSummary[]>([])
  const [selected,setSelected]=useState<number|null>(null)
  const [detail,setDetail]=useState<SetDetail|null>(null)
  const [listLoading,setListLoading]=useState(false)
  const [detailLoading,setDetailLoading]=useState(false)
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const [error,setError]=useState('')
  const [name,setName]=useState('')
  const [query,setQuery]=useState('')
  const [queryResults,setQueryResults]=useState<Gene[]|null>(null)
  const [searching,setSearching]=useState(false)
  const [other,setOther]=useState('')
  const [comparison,setComparison]=useState<Comparison|null>(null)
  const [comparing,setComparing]=useState(false)
  const [exporting,setExporting]=useState(false)
  const [renaming,setRenaming]=useState(false)
  const [newName,setNewName]=useState('')
  useEffect(()=>{setQueryResults(null);setComparison(null)},[snapshot])
  const loadSets=useCallback(async()=>{const data=await api<{items:SetSummary[]}>('/api/v1/gene-sets'); setSets(data.items);return data.items},[])
  const loadDetail=useCallback(async(id:number)=>{const data=await api<SetDetail>(`/api/v1/gene-sets/${id}`);setDetail(data);return data},[])
  useEffect(()=>{
    if(!user){setSets([]);setSelected(null);setDetail(null);return}
    let active=true;setListLoading(true);setError('')
    api<{items:SetSummary[]}>('/api/v1/gene-sets').then(data=>{if(active){setSets(data.items);setSelected(prev=>prev ?? data.items[0]?.id ?? null)}}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setListLoading(false)})
    return()=>{active=false}
  },[user?.username])
  useEffect(()=>{
    setDetail(null);setQueryResults(null);setComparison(null);setOther('');setRenaming(false);setNewName('')
    if(!selected || !user)return
    let active=true;setDetailLoading(true)
    api<SetDetail>(`/api/v1/gene-sets/${selected}`).then(data=>{if(active)setDetail(data)}).catch(e=>{if(active)setError(e.message)}).finally(()=>{if(active)setDetailLoading(false)})
    return()=>{active=false}
  },[selected,user?.username])
  async function create(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(!user)return
    setBusy(true);setError('');setMessage('')
    try {const item=await api<{id:number}>('/api/v1/gene-sets',writeOptions('POST',{name:name.trim()},user.csrf_token));await loadSets();setSelected(item.id);setName('');setMessage('集合已创建。')}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function search(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(!query.trim()){setQueryResults(null);return}
    setSearching(true);setError('');setMessage('')
    try {const params=new URLSearchParams({q:query.trim(),species:'9606',page:'1',page_size:'20'});if(snapshot)params.set('snapshot',snapshot);const result=await api<{items:Gene[];total:number}>('/api/v1/genes?'+params);setQueryResults(result.items);if(result.total>20)setMessage(`找到 ${result.total} 条，当前显示前 20 条；可输入更精确的关键词。`)}
    catch(e){setError((e as Error).message)}finally{setSearching(false)}
  }
  async function changeMember(geneId:number,remove=false) {
    if(!user||!detail||busy)return
    setBusy(true);setError('');setMessage('');setComparison(null)
    try {
      if(remove) {await api(`/api/v1/gene-sets/${detail.id}/members/${geneId}`,writeOptions('DELETE',{version:detail.version},user.csrf_token));setMessage('基因已从集合中移除。')}
      else {const result=await api<{added:number}>(`/api/v1/gene-sets/${detail.id}/members`,writeOptions('POST',{version:detail.version,gene_ids:[geneId]},user.csrf_token));setMessage(result.added?'基因已加入集合。':'该基因已在集合中。')}
      await Promise.all([loadDetail(detail.id),loadSets()])
    } catch(e) {setError((e as Error).message); try {await Promise.all([loadDetail(detail.id),loadSets()])}catch{/* preserve original error */}}
    finally {setBusy(false)}
  }
  async function compare(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(!detail||!other)return
    setComparing(true);setError('');setMessage('');setComparison(null)
    try {setComparison(await api<Comparison>(`/api/v1/gene-sets/${detail.id}/comparison?other=${encodeURIComponent(other)}`))}
    catch(e){setError((e as Error).message)}finally{setComparing(false)}
  }
  async function exportMembers() {
    if(!detail||exporting)return
    setExporting(true);setError('');setMessage('')
    try {
      const response=await fetch(`/api/v1/gene-sets/${detail.id}/export`)
      if(!response.ok){
        const errors:Record<number,string>={401:'登录已过期，请重新登录。',403:'没有权限导出该集合。',404:'集合不存在或无权访问。',409:'集合超过导出上限，请联系维护者。'}
        throw new Error(errors[response.status]||'导出失败，请检查服务后重试。')
      }
      const blob=await response.blob();const url=URL.createObjectURL(blob)
      const link=document.createElement('a');link.href=url;link.download=`gene-set-${detail.id}.csv`;document.body.appendChild(link);link.click();link.remove()
      window.setTimeout(()=>URL.revokeObjectURL(url),1000)
      setMessage('已导出完整集合的 CSV 文件。')
    } catch(e){setError((e as Error).message||'导出失败，请检查服务后重试。')}
    finally{setExporting(false)}
  }
  async function renameSet(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();if(!user||!detail||busy)return
    setBusy(true);setError('');setMessage('')
    try {
      await api(`/api/v1/gene-sets/${detail.id}`,writeOptions('PATCH',{version:detail.version,name:newName.trim()},user.csrf_token))
      await Promise.all([loadDetail(detail.id),loadSets()]);setRenaming(false);setComparison(null);setMessage('集合名称已更新。')
    } catch(e){setError((e as Error).message);try{await Promise.all([loadDetail(detail.id),loadSets()])}catch{/* preserve original error */}}
    finally{setBusy(false)}
  }
  async function deleteSet() {
    if(!user||!detail||busy)return
    if(!window.confirm(`确定删除集合“${detail.name}”及其中的 ${detail.members.length} 个成员吗？\n此操作无法撤销。`))return
    setBusy(true);setError('');setMessage('')
    try {
      await api(`/api/v1/gene-sets/${detail.id}`,writeOptions('DELETE',{version:detail.version},user.csrf_token))
      setSelected(null);setDetail(null);setComparison(null);setQueryResults(null)
      const remaining=await loadSets();setSelected(remaining[0]?.id??null);setMessage('集合已删除。')
    } catch(e){setError((e as Error).message);try{await Promise.all([loadDetail(detail.id),loadSets()])}catch{/* preserve original error */}}
    finally{setBusy(false)}
  }
  return <div className="content sets-content"><div className="page-heading"><div><div className="eyebrow"><span/> PERSONAL WORKSPACE</div><h1>候选集合<span className="title-dot">.</span></h1><p>整理感兴趣的基因，比较不同集合的成员。</p></div><div className="heading-mark"><Layers3 size={58} strokeWidth={1}/></div></div>
    {authStatus==='loading' ? <Card className="sets-gate"><p>正在检查登录状态…</p></Card> : authStatus==='error' ? <Card className="sets-gate"><p role="alert">无法检查登录状态，请检查服务后刷新页面。</p></Card> : !user ? <Card className="sets-gate"><div className="intro-icon"><Layers3 size={22}/></div><h2>登录后管理候选集合</h2><p>公开基因检索无需登录；集合仅对创建者可见。</p><Button onClick={()=>goTo('/login')} className="sets-primary">维护者登录 <ArrowRight size={15}/></Button></Card> : user.role!=='maintainer' ? <Card className="sets-gate"><h2>需要维护者权限</h2><p>当前账户无法管理候选集合。</p></Card> : <>
      {error&&<div className="sets-alert error" role="alert">{error}</div>}{message&&<div className="sets-alert success" role="status">{message}</div>}
      <div className="sets-layout"><Card className="sets-list-card"><div className="section-kicker">MY COLLECTIONS</div><h2>我的集合 <span className="count-pill">{sets.length}</span></h2><p className="sets-description">创建集合后，从右侧搜索并添加基因。</p><form onSubmit={create} className="sets-create"><label htmlFor="set-name">新集合名称</label><div><input id="set-name" value={name} onChange={e=>setName(e.target.value)} maxLength={100} required placeholder="例如：研究候选基因"/><Button type="submit" disabled={busy||!name.trim()} aria-label="创建集合" className="sets-create-button"><Plus size={16}/></Button></div></form><div className="sets-list-label">集合列表</div>{listLoading?<p className="set-empty-inline">正在加载…</p>:sets.length===0?<p className="set-empty-inline">暂无集合，先创建一个吧。</p>:<div className="sets-list">{sets.map(item=><button key={item.id} className={selected===item.id?'set-choice selected':'set-choice'} disabled={busy||searching||comparing||exporting} onClick={()=>{setError('');setMessage('');setSelected(item.id)}}><span><strong>{item.name}</strong><small>{item.member_count} 个基因</small></span><ArrowRight size={15}/></button>)}</div>}<p className="set-list-note">最多显示前 500 个集合。</p></Card>
      <div className="sets-main">{!selected?<Card className="sets-gate compact"><Layers3 size={25}/><h2>开始整理基因</h2><p>在左侧创建或选择一个集合。</p></Card>:detailLoading?<Card className="sets-gate compact"><p>正在加载集合…</p></Card>:detail?<><Card className="set-panel"><div className="set-panel-heading"><div><div className="section-kicker">SELECTED COLLECTION</div><h2>{detail.name}</h2><p>{detail.members.length} 个基因 · 版本 {detail.version}</p></div><span className="dataset-chip">仅创建者可见</span></div><div className="set-management"><Button variant="outline" size="sm" disabled={busy||exporting||searching||comparing} onClick={()=>{setNewName(detail.name);setRenaming(true);setError('');setMessage('')}}><Pencil size={14}/> 重命名</Button><Button variant="outline" size="sm" disabled={busy||exporting||searching||comparing} onClick={deleteSet} className="set-delete-button"><Trash2 size={14}/> 删除集合</Button></div>{renaming&&<form className="set-rename" onSubmit={renameSet}><label htmlFor="rename-set">新的集合名称</label><div><input id="rename-set" value={newName} onChange={e=>setNewName(e.target.value)} maxLength={100} required autoFocus/><Button type="submit" size="sm" disabled={busy||!newName.trim()} className="sets-primary">保存</Button><Button type="button" variant="outline" size="sm" disabled={busy} onClick={()=>setRenaming(false)}>取消</Button></div></form>}<form className="sets-search" onSubmit={search}><label htmlFor="set-gene-query">搜索基因并添加</label><div><span className="sets-search-input"><Search size={17}/><input id="set-gene-query" value={query} onChange={e=>setQuery(e.target.value)} maxLength={100} placeholder="输入基因名、GeneID 或蛋白质编号"/></span><Button type="submit" disabled={busy||searching||!query.trim()} className="sets-primary">{searching?'搜索中…':'查找基因'}</Button></div></form>{queryResults!==null&&<div className="set-search-results">{queryResults.length===0?<p className="set-empty-inline">没有找到匹配的基因。</p>:queryResults.map(g=><div className="set-gene-row" key={g.id}><div><strong>{g.symbol||'未命名'}</strong><small>GeneID {g.external_id}</small></div><Button variant="outline" size="sm" disabled={busy||detail.members.some(m=>m.id===g.id)} onClick={()=>changeMember(g.id)}>{detail.members.some(m=>m.id===g.id)?'已添加':'+ 添加'}</Button></div>)}</div>}</Card>
      <Card className="set-panel"><div className="set-panel-heading"><div><div className="section-kicker">MEMBERS</div><h2>集合成员 <span className="count-pill">{detail.members.length}</span></h2><p>集合中每个基因仅保留一次；导出包含完整集合。</p></div><Button variant="outline" size="sm" disabled={busy||exporting} onClick={exportMembers}><Download size={15}/>{exporting?'导出中…':'导出 CSV'}</Button></div>{detail.members.length===0?<p className="set-empty-inline set-empty-box">当前集合还没有基因，可在上方搜索并添加。</p>:<div className="set-member-list">{detail.members.map(g=><div className="set-gene-row" key={g.id}><div><strong>{g.symbol||'未命名'}</strong><small>GeneID {g.external_id}</small></div><button className="set-remove" disabled={busy} onClick={()=>changeMember(g.id,true)} aria-label={`从集合移除 ${g.symbol||g.external_id}`}><Trash2 size={15}/> 移除</button></div>)}</div>}</Card>
      <Card className="set-panel"><div className="set-panel-heading"><div><div className="section-kicker">COMPARE COLLECTIONS</div><h2>比较集合</h2><p>以当前集合为左侧，查看交集、并集和差集。</p></div><GitCompareArrows size={21} className="set-icon"/></div><form className="sets-compare" onSubmit={compare}><label htmlFor="set-other">选择另一个集合</label><div><select id="set-other" value={other} onChange={e=>{setOther(e.target.value);setComparison(null)}} required><option value="">请选择集合</option>{sets.filter(s=>s.id!==detail.id).map(s=><option value={s.id} key={s.id}>{s.name}</option>)}</select><Button type="submit" className="sets-primary" disabled={!other||busy||comparing}>{comparing?'比较中…':'比较集合'}</Button></div>{sets.length<2&&<p className="set-list-note">至少需要两个集合才能比较。</p>}</form>{comparison&&<div className="comparison-grid">{([['交集',comparison.intersection],['并集',comparison.union],[`${comparison.left.name} 独有`,comparison.left_only],[`${comparison.right.name} 独有`,comparison.right_only]] as [string,Gene[]][]).map(([label,genes])=><section className="comparison-box" key={label}><h3>{label}<span>{genes.length}</span></h3><GeneLabels items={genes}/></section>)}</div>}</Card></>:<Card className="sets-gate compact"><p>无法加载集合，请重新选择。</p></Card>}</div></div>
      <HistoryPanel/>
    </>}</div>
}
