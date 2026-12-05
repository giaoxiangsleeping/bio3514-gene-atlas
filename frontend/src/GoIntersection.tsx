import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, ChevronLeft, ChevronRight, Dna, GitMerge, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

type Gene={id:number;namespace:string;external_id:string;symbol:string|null}
type Protein={accession:string;name:string|null;genes:Gene[]}
type Result={items:Protein[];total:number;page:number;page_size:number}

export function GoIntersection({search,snapshot,goTo}:{search:string;snapshot:string;goTo:(url:string)=>void}){
 const params=new URLSearchParams(search);const first=params.get('go1')||'';const second=params.get('go2')||''
 const page=Math.max(1,parseInt(params.get('page')||'1',10)||1)
 const [input1,setInput1]=useState(first);const [input2,setInput2]=useState(second)
 const [data,setData]=useState<Result|null>(null);const [error,setError]=useState('');const [formError,setFormError]=useState('');const [loading,setLoading]=useState(false)
 useEffect(()=>{setInput1(first);setInput2(second)},[first,second])
 useEffect(()=>{
  if(!first&&!second){setData(null);setError('');setLoading(false);return}
  const c=new AbortController();setData(null);setError('');setLoading(true)
  const q=new URLSearchParams({go_all:`${first},${second}`,species:'9606',page:String(page),page_size:'10'});if(snapshot)q.set('snapshot',snapshot)
  fetch('/api/v1/proteins?'+q,{signal:c.signal}).then(async r=>{if(!r.ok)throw new Error(r.status===400?'请输入两个不同的有效 GO ID。':r.status===404?'所选快照不可用，请重新选择。':'查询失败，请确认后端和数据库已启动。');return r.json()}).then(setData).catch(e=>{if(e.name!=='AbortError')setError(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)})
  return()=>c.abort()
 },[first,second,page,snapshot])
 function navigate(a:string,b:string,p:number){const q=new URLSearchParams({go1:a,go2:b});if(p>1)q.set('page',String(p));goTo('/go-intersection?'+q)}
 function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();const a=input1.trim().toUpperCase(),b=input2.trim().toUpperCase();if(!/^GO:\d{7}$/.test(a)||!/^GO:\d{7}$/.test(b)||a===b){setFormError('请输入两个不同的 GO ID，格式例如 GO:0005515。');return}setFormError('');navigate(a,b,1)}
 const pages=Math.max(1,Math.ceil((data?.total||0)/10))
 return <div className="content go-content"><div className="page-heading"><div><div className="eyebrow"><span/> GO INTERSECTION</div><h1>GO 共同检索<span className="title-dot">.</span></h1><p>查找同时具有两个指定 GO 术语直接注释的蛋白质。</p></div><div className="heading-mark"><GitMerge size={58} strokeWidth={1}/></div></div>
  <section className="intro-strip"><div className="intro-icon"><Dna size={22}/></div><div><strong>一个蛋白质，两个注释条件</strong><p>结果来自当前所选的人类数据快照；排除 NOT 注释，不进行祖先术语传播。</p></div><span className="intro-tag">DIRECT ANNOTATIONS</span></section>
  <div className="section-top"><div><div className="section-kicker">01 / INTERSECT</div><h2>输入 GO 术语</h2><p>请输入两个不同的 GO ID。</p></div><span className="dataset-chip"><span/> 人类 · Taxonomy 9606</span></div>
  <Card className="search-card"><form onSubmit={submit}><div className="form-grid go-form"><label><span>GO 术语 1</span><div className="input-wrap"><Search size={17}/><input value={input1} onChange={e=>setInput1(e.target.value)} maxLength={10} placeholder="例如 GO:0005515" required/></div></label><label><span>GO 术语 2</span><div className="input-wrap"><Search size={17}/><input value={input2} onChange={e=>setInput2(e.target.value)} maxLength={10} placeholder="例如 GO:0005634" required/></div></label><Button type="submit" className="search-button"><Search size={16}/> 查询</Button></div>{formError&&<p className="go-form-error" role="alert">{formError}</p>}<div className="form-bottom"><span>ND 证据表示缺少生物学数据，不应直接解读为功能已获证实。</span></div></form></Card>
  <div className="results-heading"><div><h2>共同匹配 <span>{data&&!formError?String(data.total).padStart(2,'0'):'—'}</span></h2><p>{formError?'请更正输入后重新查询':first&&second?`${first} + ${second} · 按蛋白质编号去重`:'提交两个术语后显示结果'}</p></div><div className="results-caption">数据来源 <strong>UniProt / QuickGO</strong></div></div>
  <Card className="results-card"><Table><TableHeader><TableRow><TableHead>蛋白质编号</TableHead><TableHead>蛋白质名称</TableHead><TableHead>关联基因</TableHead></TableRow></TableHeader><TableBody>{!formError&&data?.items.map(p=><TableRow key={p.accession}><TableCell><span className="term-id">{p.accession}</span></TableCell><TableCell className="go-protein-name">{p.name||'暂无名称'}</TableCell><TableCell>{p.genes.length?p.genes.map(g=><button key={g.id} className="go-gene-link" onClick={()=>{const q=new URLSearchParams({from:'go',go1:first,go2:second});if(page>1)q.set('page',String(page));goTo(`/genes/${g.id}?${q}`)}}>{g.symbol||g.external_id} <ArrowRight size={13}/></button>):'暂无映射'}</TableCell></TableRow>)}</TableBody></Table>
  {formError&&<div className="state">请更正输入后重新查询。</div>}{!formError&&loading&&<div className="state" role="status">正在查询共同注释…</div>}{!formError&&error&&<div className="state error" role="alert">{error}</div>}{!formError&&!loading&&!error&&data?.total===0&&<div className="state">当前快照中没有同时匹配两个术语的蛋白质。</div>}{!formError&&!first&&!second&&<div className="state">请输入两个 GO 术语开始查询。</div>}
  {!formError&&data&&<div className="pagination"><span>共 {data.total} 条 · 第 {page} / {pages} 页</span><div><Button variant="outline" size="sm" disabled={page<=1||loading} onClick={()=>navigate(first,second,page-1)}><ChevronLeft size={15}/> 上一页</Button><Button variant="outline" size="sm" disabled={page>=pages||loading} onClick={()=>navigate(first,second,page+1)}>下一页 <ChevronRight size={15}/></Button></div></div>}</Card>
  <div className="footnote"><span className="note-icon">i</span><span>未查到共同注释不代表蛋白质没有对应功能。不同证据只用于判断是否匹配，同一蛋白质只显示一次。</span></div>
 </div>
}
