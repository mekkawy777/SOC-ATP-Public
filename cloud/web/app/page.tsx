"use client";

import AnalystPanel from "./analyst-panel";
import publishedEvaluation from "./public-evaluation.json";
import { ChangeEvent, useEffect, useMemo, useState } from "react";
import { Activity, BarChart3, BookOpen, ChevronRight, Download, Layers3, Moon, Search, ShieldCheck, Sun, Upload, Workflow } from "lucide-react";

type Grade = "TruePositive" | "BenignPositive" | "FalsePositive";
type Incident = {
  OrgId: string; IncidentId: string; AlertId: string; Timestamp: string;
  Category: string | null; EntityType: string | null; EvidenceRole: string | null;
  intake_evidence: number; intake_alerts: number; utc_hour: number; utc_weekday: number;
};
type Score = Incident & {
  prediction: Grade; risk_score: number; priority_review: boolean; uncertainty: number;
  p_TruePositive: number; p_BenignPositive: number; p_FalsePositive: number;
};
type Explanation = { Feature: string; "SHAP contribution": number };
type Metrics = { winner: string; comparison: Record<string, {cv_macro_f1:number}>;
  calibrated_test: { ranking: Record<string, {precision:number; recall:number}>;
    classification: {"macro avg": {"f1-score":number; precision:number; recall:number}};
    confusion_matrix:number[][]; confusion_labels: string[];
  };
};
type Evidence = { metrics: Metrics; robustness: Record<string, {macro_f1:number}>;
  active_learning: {rounds: {strategy:string; labels:number; macro_f1:number}[]};
};
const labels: Record<Grade, string> = { TruePositive:"True Positive", BenignPositive:"Benign Positive", FalsePositive:"False Positive" };
const pages = [{name:"Overview", icon:Activity},{name:"Alert triage",icon:Layers3},
  {name:"Model performance",icon:BarChart3},{name:"Active learning",icon:Workflow},
  {name:"Documentation",icon:BookOpen}] as const;
const api = process.env.NEXT_PUBLIC_SENTINELAI_API_URL || "";
const initial = "OrgId,IncidentId,AlertId,Timestamp,Category,EntityType,EvidenceRole,intake_evidence,intake_alerts,utc_hour,utc_weekday\nDEMO,DEMO-01,ALERT-01,2025-01-06T10:00:00Z,InitialAccess,User,Related,4,1,10,0\nDEMO,DEMO-02,ALERT-02,2025-01-06T11:00:00Z,Discovery,Device,Impacted,8,2,11,0\nDEMO,DEMO-03,ALERT-03,2025-01-06T12:00:00Z,Execution,Process,Related,2,1,12,0";
const pct = (n:number) => `${(100*n).toFixed(1)}%`;
const key = (row:Score) => `${row.OrgId}/${row.IncidentId}`;
function input(row:Score): Incident {
  const {OrgId,IncidentId,AlertId,Timestamp,Category,EntityType,EvidenceRole,intake_evidence,intake_alerts,utc_hour,utc_weekday}=row;
  return {OrgId,IncidentId,AlertId,Timestamp,Category,EntityType,EvidenceRole,intake_evidence,intake_alerts,utc_hour,utc_weekday};
}
async function request<T>(path:string, init?:RequestInit):Promise<T> {
  if (!api) throw new Error("Live inference service is not configured.");
  const response=await fetch(api+path,{...init,cache:"no-store"});
  if (!response.ok) {
    const body=await response.json().catch(()=>null);
    throw new Error(typeof body?.detail==="string"?body.detail:`Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}
export default function Home() {
  const [section,setSection]=useState<(typeof pages)[number]["name"]>("Overview");
  const [light,setLight]=useState(false);
  const [online,setOnline]=useState<boolean|null>(null);
  const [report,setReport]=useState<Evidence|null>(publishedEvaluation as Evidence);
  const [rows,setRows]=useState<Score[]>([]);
  const [selected,setSelected]=useState<Score|null>(null);
  const [contributions,setContributions]=useState<Explanation[]|null>(null);
  const [query,setQuery]=useState("");
  const [grade,setGrade]=useState<Grade|"">("");
  const [minRisk,setMinRisk]=useState(0);
  const [ascending,setAscending]=useState(false);
  const [page,setPage]=useState(0);
  const [busy,setBusy]=useState(false);
  const [explaining,setExplaining]=useState(false);
  const [message,setMessage]=useState("");
  const [problem,setProblem]=useState("");
  useEffect(()=>{
    if (!api) { setOnline(false); return; }
    request("/ready").then(()=>setOnline(true)).catch(()=>setOnline(false));
    request<Evidence>("/evaluation").then(setReport).catch(()=>undefined);
  },[]);
  const filtered=useMemo(()=>rows.filter(row=>(!grade||grade===row.prediction)&&row.risk_score>=minRisk&&
    [row.OrgId,row.IncidentId,row.AlertId,row.Category].some(v=>v?.toLowerCase().includes(query.toLowerCase())))
    .sort((a,b)=>ascending?a.risk_score-b.risk_score:b.risk_score-a.risk_score),[rows,grade,minRisk,query,ascending]);
  async function analyze(csv:string) {
    setBusy(true); setProblem(""); setMessage("");
    try {
      const scores=await request<Score[]>("/infer/csv",{method:"POST",headers:{"Content-Type":"text/csv"},body:csv});
      setRows(scores);setPage(0);setSelected(null);setContributions(null);setSection("Alert triage");
      setMessage(`${scores.length} incidents analyzed by the champion.`);
    } catch (error) {setProblem(String(error instanceof Error?error.message:error));}
    finally {setBusy(false);}
  }
  async function upload(event:ChangeEvent<HTMLInputElement>) {
    const file=event.target.files?.[0];event.target.value="";
    if (!file) return;
    if (file.size>1048576) {setProblem("Choose a CSV smaller than 1 MiB.");return;}
    await analyze(await file.text());
  }
  async function explain() {
    if (!selected||explaining) return;
    setExplaining(true);setProblem("");
    try {
      setContributions((await request<{contributions:Explanation[]}>("/explain",{method:"POST",
        headers:{"Content-Type":"application/json"},body:JSON.stringify(input(selected))})).contributions);
    } catch(error) {setProblem(String(error instanceof Error?error.message:error));}
    finally {setExplaining(false);}
  }
  function exportCsv() {
    const columns=["OrgId","IncidentId","AlertId","prediction","risk_score","p_TruePositive","p_BenignPositive","p_FalsePositive"] as const;
    const cell=(value:unknown)=>{ let s=String(value??"");if (/^[\s]*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};
    const url=URL.createObjectURL(new Blob([columns.join(",")+"\n"+filtered.map(row=>columns.map(c=>cell(row[c])).join(",")).join("\n")],{type:"text/csv"}));
    const link=document.createElement("a");link.href=url;link.download="sentinelai-queue.csv";link.click();URL.revokeObjectURL(url);
  }
  const champion=report?.metrics;
  const counts=Object.keys(labels).map(k=>({grade:k as Grade,count:rows.filter(row=>row.prediction===k).length}));
  return <div className={`shell ${light?"light":""}`}>
    <aside className="sidebar">
      <div className="brand"><div className="brandmark"><ShieldCheck size={23}/></div><div>SentinelAI<small>SOC WORKSPACE</small></div></div>
      <nav aria-label="Workspace">{pages.map(({name,icon:Icon})=><button key={name} onClick={()=>setSection(name)} className={section===name?"nav active":"nav"}><Icon size={18}/>{name}</button>)}</nav>
      <div className="sidefoot">CET433 <span>Academic security operations</span></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div>Workspace <ChevronRight size={13}/> {section}</div><div><span className={online?"status good":"status"}>{online===null?"Checking API":online?"API ready":api?"API unavailable":"Historical demo"}</span><button className="icon" aria-label={light?"Dark mode":"Light mode"} onClick={()=>setLight(!light)}>{light?<Moon size={18}/>:<Sun size={18}/>}</button></div></header>
      <main>
        <div className="heading"><div><span className="eyebrow">INCIDENT RESPONSE</span><h1>{section}</h1><p>Calibrated incident prioritization with human review.</p></div><button className="primary" disabled={busy||!online} onClick={()=>analyze(initial)}>{busy?"Scoring incidents…":"Run sample intake"}</button></div>
        {!api&&<div className="notice" role="status">Historical demo. Live scoring is unavailable here. Use SentinelAI Local for inference, SHAP, and analyst review.</div>}
        {problem&&<div className="notice error" role="alert">{problem}</div>}
        {message&&<div className="notice" role="status">{message}</div>}
        {section==="Overview"&&<>
          <div className="metrics"><Metric label="Analyzed this session" value={rows.length}/>{counts.map(c=><Metric key={c.grade} label={labels[c.grade]} value={c.count}/>)}</div>
          <div className="grid"><article className="panel"><h2>Live risk distribution</h2><p>Incidents scored in this browser session</p>{rows.length ? [0,25,50,75].map(low=>{const count=rows.filter(r=>r.risk_score>=low&&(low===75||r.risk_score<low+25)).length;return <Bar key={low} label={`${low}–${low+25}`} value={count/rows.length} detail={String(count)}/>;}) : <p className="empty">Run a sample or upload a CSV to populate the queue.</p>}</article>
          <article className="panel"><h2>Measured champion</h2><p>Historical GUIDE temporal holdout</p>{champion?<><div className="big">{champion.winner}</div><Bar label="Macro F1" value={champion.calibrated_test.classification["macro avg"]["f1-score"]} detail={pct(champion.calibrated_test.classification["macro avg"]["f1-score"])}/><Bar label="Precision@100" value={champion.calibrated_test.ranking["100"].precision} detail={pct(champion.calibrated_test.ranking["100"].precision)}/></>:<p className="empty">Evaluation data is unavailable.</p>}</article></div></>}
        {section==="Alert triage"&&<article className="panel">
          <div className="paneltop"><div><h2>Ranked incident queue</h2><p>Highest calibrated True Positive probability first.</p></div><div className="tools"><label className="secondary"><Upload size={16}/> Upload CSV<input type="file" accept=".csv,text/csv" disabled={busy||!online} onChange={upload}/></label><button className="secondary" disabled={!filtered.length} onClick={exportCsv}><Download size={16}/>Export</button></div></div>
          <div className="filters"><label><Search size={16}/><input aria-label="Search incidents" placeholder="Search incident, alert, category" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
            <select aria-label="Predicted grade" value={grade} onChange={e=>{setGrade(e.target.value as Grade|"");setPage(0);}}><option value="">All grades</option>{Object.entries(labels).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select>
            <label>Minimum risk <input aria-label="Minimum risk" type="number" min={0} max={100} value={minRisk} onChange={e=>{setMinRisk(Number(e.target.value));setPage(0);}}/></label></div>
          <div className="tablewrap"><table><thead><tr><th>Incident</th><th>Category</th><th>Prediction</th><th><button onClick={()=>{setAscending(!ascending);setPage(0);}}>Risk {ascending?"↑":"↓"}</button></th><th>Confidence</th><th>Priority</th></tr></thead><tbody>{filtered.slice(page*10,page*10+10).map(row=><tr key={key(row)}><td><button onClick={()=>{setSelected(row);setContributions(null);}}>{row.IncidentId}</button><small>{row.AlertId}</small></td><td>{row.Category??"Unknown"}</td><td><span className="status">{labels[row.prediction]}</span></td><td>{row.risk_score.toFixed(1)}</td><td>{pct(1-row.uncertainty)}</td><td>{row.priority_review?"Priority review":"Standard review"}</td></tr>)}</tbody></table></div>
          {!filtered.length&&<p className="empty">No matching incidents. Upload an intake CSV or run the sample.</p>}
          <div className="pagination"><span>{filtered.length} incidents</span><button disabled={page===0} onClick={()=>setPage(page-1)}>Previous</button><button disabled={(page+1)*10>=filtered.length} onClick={()=>setPage(page+1)}>Next</button></div>
        </article>}
        {section==="Alert triage"&&selected&&<article className="panel investigation"><div className="paneltop"><div><h2>{selected.IncidentId}</h2><p>{selected.Category??"Unknown category"} · {selected.AlertId}</p></div><button className="secondary" onClick={explain} disabled={explaining}>{explaining?"Explaining…":"Generate SHAP explanation"}</button></div><div className="grid">{Object.keys(labels).map(raw=>{const grade=raw as Grade;return <Bar key={grade} label={labels[grade]} value={selected[`p_${grade}`]} detail={pct(selected[`p_${grade}`])}/>;})}</div>{contributions&&<><h3>Feature contributions</h3><p>Signed contributions to the uncalibrated True Positive probability.</p>{contributions.map(c=><Bar key={c.Feature} label={c.Feature} value={Math.min(1,Math.abs(c["SHAP contribution"])*5)} detail={c["SHAP contribution"].toFixed(4)}/>)}</>}</article>}
        {section==="Alert triage"&&selected&&<AnalystPanel api={api} incident={input(selected)}/>}
        {section==="Model performance"&&<article className="panel"><h2>Chronological model comparison</h2><p>Measured historical metrics from the same benchmark used by the native app.</p>{champion&&Object.entries(champion.comparison).map(([name,entry])=><Bar key={name} label={name} value={entry.cv_macro_f1} detail={entry.cv_macro_f1.toFixed(3)}/>)}{champion&&<><h3>Review capacity</h3>{Object.entries(champion.calibrated_test.ranking).map(([k,m])=><p key={k}>Top {k} · Precision {pct(m.precision)} · Recall {pct(m.recall)}</p>)}</>}{report&&<><h3>Robustness</h3>{Object.entries(report.robustness).map(([n,v])=><p key={n}>{n.replaceAll("_"," ")} · Macro F1 {v.macro_f1.toFixed(3)}</p>)}</>}</article>}
        {section==="Active learning"&&<article className="panel"><h2>Three-seed acquisition experiment</h2><p>Historical GUIDE grades simulate analyst labels. Candidate creation and promotion remain protected.</p>{report&&[100,400].map(budget=><div key={budget}><h3>{budget} labels</h3>{["entropy","random"].map(strategy=>{const set=report.active_learning.rounds.filter(r=>r.labels===budget&&r.strategy===strategy);const avg=set.reduce((sum,r)=>sum+r.macro_f1,0)/set.length;return <Bar key={strategy} label={strategy} value={avg} detail={avg.toFixed(4)}/>;})}</div>)}</article>}
        {section==="Active learning"&&<AnalystPanel api={api}/>}
        {section==="Documentation"&&<article className="panel"><h2>SentinelAI</h2><p>CET433 Project 5 · AI SOC Alert Triage and Prioritization.</p><h3>Model and dataset</h3><p>Microsoft GUIDE v2. Calibrated Random Forest trained on observation-time incident features.</p><h3>Responsible review</h3><p>Risk scores guide triage. Verify the underlying evidence before an escalation or final disposition.</p><h3>Native deployment</h3><p>Run setup.sh and start.sh from the portable project. The local app supports offline review and model updates.</p><a href="https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv">Open the Colab notebook</a></article>}
      </main>
    </div>
  </div>;
}
function Metric({label,value}:{label:string;value:number}){return <article className="metric"><span>{label}</span><strong>{value.toLocaleString()}</strong></article>;}
function Bar({label,value,detail}:{label:string;value:number;detail:string}){return <div className="barrow"><div><span>{label}</span><strong>{detail}</strong></div><div className="track"><span style={{width:`${Math.max(0,Math.min(1,value))*100}%`}}/></div></div>;}
