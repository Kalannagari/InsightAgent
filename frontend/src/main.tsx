import React,{useState} from 'react'
import {createRoot} from 'react-dom/client'
import {chat,request,type Citation,type Step,type Answer} from './api/client'
import './style.css'

type Turn={question:string;answer?:Answer}
const examples=['Which state had the slowest deliveries?','What risks do the documents identify?','What do customers say about delivery delays?']
function App(){
  const [key,K]=useState(sessionStorage.getItem('insight.key')||''),[question,Q]=useState(''),[turns,T]=useState<Turn[]>([]),[cid,C]=useState<string>(),[busy,B]=useState(false),[steps,S]=useState<Step[]>([]),[partial,P]=useState(''),[error,E]=useState(''),[source,R]=useState<Citation>(),[tab,A]=useState('Ask'),[docs,D]=useState<any[]>([]),[strategy,Y]=useState('fixed'),[upload,U]=useState<File>(),[status,F]=useState('')
  async function send(){
    if(!question.trim()||busy) return
    const q=question.trim(); Q('');E('');P('');S([]);R(undefined);T(t=>[...t,{question:q}]);B(true)
    try {await chat(key,q,cid,(name,data)=>{
      if(name==='step') S(s=>[...s,data])
      if(name==='token') P(v=>v+data.text)
      if(name==='final'){C(data.conversation_id);T(t=>[...t.slice(0,-1),{question:q,answer:data}])}
    })}catch(e){E(String(e));Q(q);T(t=>t.slice(0,-1))}finally{B(false)}
  }
  async function refresh(){D(await (await request('documents',key)).json())}
  async function ingest(){
    if(!upload)return
    B(true);E('')
    try{const body=new FormData();body.append('file',upload);body.append('strategy',strategy)
      const r=await (await request('ingest',key,{method:'POST',body})).json()
      F(r.status+' · '+r.chunks+' chunks');await refresh()
    }catch(e){E(String(e))}finally{B(false)}
  }
  function answerText(a:Answer){return a.answer.split(/(\[(?:sql|doc):[^\]]+\])/g).map((part,i)=>{
    const cite=a.citations.find(c=>part==='['+c.type+':'+c.ref_id+']')
    return cite?<button className="ref" onClick={()=>R(cite)} key={i}>{cite.type==='sql'?'Query':'Source'} {a.citations.indexOf(cite)+1}</button>:part
  })}
  function trace(list:Step[]){return <details><summary>Show steps ({list.length})</summary>{list.map((s,i)=><div className="step" key={i}><strong>{s.agent}</strong> {s.action}<small>{s.latency_ms} ms · {s.tokens} tokens · ${s.cost}</small></div>)}</details>}
  return <><header><b className="mark">ia</b><strong>InsightAgent</strong><span>Analyst workspace</span></header><main><aside><nav>{['Ask','Documents'].map(item=><button disabled={busy} className={item===tab?'active':''} key={item} onClick={()=>{A(item);E('');if(item==='Documents')refresh().catch(e=>E(String(e)))}}>{item}</button>)}</nav><label>Workspace API key<input aria-label="Workspace API key" type="password" value={key} onChange={e=>{K(e.target.value);sessionStorage.setItem('insight.key',e.target.value)}}/></label></aside>
  <section>{tab==='Ask'?<><div className="top"><h1>Ask your data</h1><button disabled={busy} onClick={()=>{T([]);C(undefined);R(undefined);E('');Q('')}}>New chat</button></div>
  {!turns.length&&<><p>Explore delivery performance, customer reviews and reports.</p><div className="examples">{examples.map(q=><button key={q} onClick={()=>Q(q)}>{q} ↗</button>)}</div></>}
  {turns.map((t,i)=><article key={i}><h3>{t.question}</h3><div className="answer">{t.answer?answerText(t.answer):partial||'Analyzing…'}</div>{t.answer?.notes.map(n=><p key={n}>{n}</p>)}{trace(t.answer?.steps||steps)}</article>)}
  <form onSubmit={e=>{e.preventDefault();send()}}><label htmlFor="question">Business question</label><textarea id="question" maxLength={2000} value={question} placeholder="Ask a question about your data…" onChange={e=>Q(e.target.value)}/><button className="primary" disabled={busy||!key||!question.trim()}>{busy?'Analyzing…':'Send question →'}</button></form></>:<>
  <h1>Documents</h1><p>Add a PDF, text file or Olist review CSV to the searchable collection.</p><form onSubmit={e=>{e.preventDefault();ingest()}}><input aria-label="Document" type="file" accept=".pdf,.txt,.csv" onChange={e=>U(e.target.files?.[0])}/><label>Chunking strategy<select value={strategy} onChange={e=>Y(e.target.value)}><option>fixed</option><option>semantic</option></select></label><button className="primary" disabled={!key||!upload||busy}>Index document</button></form><p role="status">{status}</p><button onClick={()=>refresh().catch(e=>E(String(e)))}>Refresh documents</button>{docs.map(d=><article key={d.document_id}><h3>{d.title}</h3>{d.chunks} chunks · {d.status}</article>)}</>}
  {error&&<p role="alert">{error}</p>}</section>{source&&<div className="panel"><button onClick={()=>R(undefined)}>Close ×</button><h2>{source.label}</h2>{source.passage?<><small>Page {source.page}</small><p>{source.passage}</p></>:<><pre>{source.sql}</pre><table><thead><tr>{source.columns?.map((c,i)=><th key={i}>{c}</th>)}</tr></thead><tbody>{source.rows?.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{String(v??'')}</td>)}</tr>)}</tbody></table></>}</div>}</main></>
}
createRoot(document.getElementById('root')!).render(<App/>)
