import { useEffect, useState } from 'react'
import { Activity, BarChart3, Database, Dna, FileText, Info } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

type Breakdown = {category:string;proteins:number;annotations:number}
type Statistics = {species:number;batch:{id:number;retrieved_at:string;sha256:string}|null;totals:{proteins:number;annotations:number};aspects:Breakdown[];evidence:Breakdown[]}
const aspects:Record<string,string>={biological_process:'生物过程',molecular_function:'分子功能',cellular_component:'细胞组分'}

export function StatisticsPage({snapshot}:{snapshot:string}) {
  const [data,setData]=useState<Statistics|null>(null)
  const [mode,setMode]=useState<'aspects'|'evidence'>('aspects')
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  const [retry,setRetry]=useState(0)
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError('');setData(null)
    fetch('/api/v1/statistics/annotations?species=9606'+(snapshot?'&snapshot='+encodeURIComponent(snapshot):''),{signal:controller.signal}).then(async response=>{
      if(!response.ok)throw new Error('统计服务暂时不可用，请确认后端和数据库已启动。')
      setData(await response.json())
    }).catch(e=>{if(e.name!=='AbortError')setError(e.message||'无法连接统计服务。')}).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return()=>controller.abort()
  },[retry,snapshot])
  const rows=data?.[mode]||[]
  const maxProtein=Math.max(1,...rows.map(x=>x.proteins)); const maxAnnotation=Math.max(1,...rows.map(x=>x.annotations))
  const displayDate=data?.batch?new Date(data.batch.retrieved_at).toISOString().replace('T',' ').slice(0,19)+' UTC':''
  return <div className="content stats-content"><div className="page-heading"><div><div className="eyebrow"><span/> ANNOTATION OVERVIEW</div><h1>统计分析<span className="title-dot">.</span></h1><p>按 GO 类别或证据类型，了解当前数据子集中的注释分布。</p></div><div className="heading-mark"><BarChart3 size={58} strokeWidth={1}/></div></div>
    <section className="intro-strip"><div className="intro-icon"><Activity size={22}/></div><div><strong>从不同角度理解功能注释</strong><p>同一蛋白质可能有多条证据，也可能出现在多个类别中。数量分开统计。</p></div><span className="intro-tag">HOMO SAPIENS</span></section>
    {loading&&<div className="state" role="status">正在计算注释统计…</div>}
    {error&&<Card className="stats-state"><p role="alert">{error}</p><Button variant="outline" onClick={()=>setRetry(retry+1)}>重新加载</Button></Card>}
    {data&&!data.batch&&<Card className="stats-state"><p>当前没有可用的 QuickGO 导入批次。</p></Card>}
    {data?.batch&&<><div className="stats-metrics"><Card className="stats-metric"><div><span className="stats-icon"><Dna size={18}/></span><span className="metric-label">具有非 NOT 注释的蛋白质</span></div><strong>{data.totals.proteins.toLocaleString()}</strong><small>个唯一 UniProt accession</small></Card><Card className="stats-metric"><div><span className="stats-icon secondary"><FileText size={18}/></span><span className="metric-label">非 NOT 注释记录</span></div><strong>{data.totals.annotations.toLocaleString()}</strong><small>条注释记录</small></Card><Card className="stats-metric source-metric"><div><span className="stats-icon muted"><Database size={18}/></span><span className="metric-label">统计范围</span></div><strong>人类数据子集</strong><small>QuickGO 批次 #{data.batch.id}</small></Card></div>
    <div className="results-heading stats-heading"><div><div className="section-kicker">DISTRIBUTION</div><h2>注释分布</h2><p>同一组内蛋白质按编号去重，注释按证据记录计数。</p></div><div className="stats-toggle" role="group" aria-label="统计分组"><button className={mode==='aspects'?'selected':''} aria-pressed={mode==='aspects'} onClick={()=>setMode('aspects')}>GO 类别</button><button className={mode==='evidence'?'selected':''} aria-pressed={mode==='evidence'} onClick={()=>setMode('evidence')}>证据类型</button></div></div>
    <Card className="stats-table"><div className="stats-table-heading"><div><strong>{mode==='aspects'?'按 GO 类别':'按证据类型'}</strong><p>条形长度分别按该指标在当前分组中的最大值缩放</p></div><span className="dataset-chip">直接注释 · 排除 NOT</span></div><Table><TableHeader><TableRow><TableHead>{mode==='aspects'?'GO 类别':'证据代码'}</TableHead><TableHead>蛋白质数 <span className="stats-unit">个</span></TableHead><TableHead>注释证据数 <span className="stats-unit">条</span></TableHead></TableRow></TableHeader><TableBody>{rows.map(row=><TableRow key={row.category}><TableCell><strong className="stats-category">{mode==='aspects'?(aspects[row.category]||row.category):row.category}</strong>{mode==='aspects'&&<small className="cell-sub">{row.category.replaceAll('_',' ')}</small>}</TableCell><TableCell><div className="metric-cell"><span>{row.proteins.toLocaleString()}</span><div className="bar-track"><div className="bar-protein" style={{width:`${row.proteins/maxProtein*100}%`}}/></div></div></TableCell><TableCell><div className="metric-cell"><span>{row.annotations.toLocaleString()}</span><div className="bar-track"><div className="bar-annotation" style={{width:`${row.annotations/maxAnnotation*100}%`}}/></div></div></TableCell></TableRow>)}</TableBody></Table>{rows.length===0&&<div className="state">当前条件下没有符合条件的注释记录。</div>}</Card>
    <div className="stats-notes"><div><Info size={16}/><p><strong>统计口径</strong>　仅统计所选 QuickGO 批次、人类蛋白质及直接注释；排除 NOT，不传播到祖先术语。ND 表示缺少生物学数据，不应解读为具体功能证据。不同类别之间的蛋白质可能重复，不能将各行蛋白质数相加作为总数。</p></div><div><Database size={16}/><p><strong>数据快照</strong>　获取时间 {displayDate}；SHA-256：<code>{data.batch.sha256}</code>。没有注释不代表没有相应功能。</p></div></div></>}
  </div>
}
