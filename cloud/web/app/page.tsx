"use client";

import { intakeBatches, MAX_UPLOAD_BYTES } from "./csv-intake";
import CommandPalette from "./command-palette";
import Overview, { Hero, labels, type Grade } from "./overview";
import AnalystPanel from "./analyst-panel";
import ModelAnalytics, { LearningCurves } from "./model-analytics";
import publishedEvaluation from "./public-evaluation.json";
import { ChangeEvent, useEffect, useMemo, useRef, useState } from "react";
import { Activity, BarChart3, BookOpen, ChevronRight, Download, Layers3, Moon, Search, Sun, Upload, Workflow } from "lucide-react";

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
const pages = [{name:"Overview", icon:Activity},{name:"Alert triage",icon:Layers3},
  {name:"Model performance",icon:BarChart3},{name:"Active learning",icon:Workflow},
  {name:"Documentation",icon:BookOpen}] as const;
const api = "/api";
const initial = "OrgId,IncidentId,AlertId,Timestamp,Category,EntityType,EvidenceRole,intake_evidence,intake_alerts,utc_hour,utc_weekday\nDEMO,DEMO-01,ALERT-01,2025-01-06T10:00:00Z,InitialAccess,User,Related,4,1,10,0\nDEMO,DEMO-02,ALERT-02,2025-01-06T11:00:00Z,Discovery,Device,Impacted,8,2,11,0\nDEMO,DEMO-03,ALERT-03,2025-01-06T12:00:00Z,Execution,Process,Related,2,1,12,0";
const pct = (n:number) => `${(100*n).toFixed(1)}%`;
const key = (row:Score) => JSON.stringify([row.OrgId,row.IncidentId]);
const compareText = (a:string,b:string) => a < b ? -1 : a > b ? 1 : 0;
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
  const intakeFile = useRef<HTMLInputElement>(null);
  const [model,setModel]=useState<{name:string;version:string;threshold:number}|null>(null);
  const [activity,setActivity]=useState<{rows:number;label:string;time:string}[]>([]);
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
  const [intakeStatus,setIntakeStatus]=useState("Scoring intake locally…");
  const intakeRunning=useRef(false);
  const [explaining,setExplaining]=useState(false);
  const [message,setMessage]=useState("");
  const [problem,setProblem]=useState("");
  useEffect(()=>{
    let present = true;
    async function status() {
      try {
        const [, current] = await Promise.all([request("/ready"),request<{name:string;version:string;threshold:number}>("/model")]);
        if (present) {setOnline(true);setModel(current);}
      } catch { if (present) {setOnline(false);setModel(null);} }
    }
    void status();
    const poll=window.setInterval(status,15000);
    request<Evidence>("/evaluation").then(value=>{if(present)setReport(value);}).catch(()=>undefined);
    return ()=>{present=false;window.clearInterval(poll);};
  },[]);
  const filtered=useMemo(()=>rows.filter(row=>(!grade||grade===row.prediction)&&row.risk_score>=minRisk&&
    [row.OrgId,row.IncidentId,row.AlertId,row.Category].some(v=>v?.toLowerCase().includes(query.toLowerCase())))
    .sort((a,b)=>ascending?a.risk_score-b.risk_score:b.risk_score-a.risk_score),[rows,grade,minRisk,query,ascending]);
  async function analyze(readCsv:()=>Promise<string>, source="Sample intake") {
    if (intakeRunning.current) return;
    intakeRunning.current=true;
    setBusy(true); setProblem(""); setMessage(""); setIntakeStatus("Reading intake CSV…");
    try {
      const batches=intakeBatches(await readCsv());
      const before=batches.length>1 ? await request<{version:string}>("/model") : null;
      const scores:Score[]=[];
      const seen=new Set<string>();
      for (const [index,batch] of batches.entries()) {
        const label=`Scoring batch ${index+1} of ${batches.length}`;
        setIntakeStatus(`${label} · ${scores.length.toLocaleString()} incidents scored`);
        try {
          const send=()=>fetch(api+"/infer/csv",{method:"POST",headers:{"Content-Type":"text/csv"},body:batch.body,cache:"no-store"});
          let response=await send();
          if (response.status===429) {
            const delay=Number(response.headers.get("Retry-After")) || 60;
            setIntakeStatus(`${label} · API limit reached. Retrying in ${delay} seconds…`);
            await new Promise(resolve=>setTimeout(resolve,delay*1000));
            response=await send();
          }
          if (!response.ok) {
            const body=await response.json().catch(()=>null);
            throw new Error(typeof body?.detail==="string"?body.detail:`Request failed (${response.status}).`);
          }
          const result=await response.json() as Score[];
          if (!Array.isArray(result)||result.length!==batch.count) throw new Error("The API returned an unexpected number of incidents.");
          for (const row of result) {
            const id=key(row);
            if (seen.has(id)) throw new Error("The CSV contains a duplicate organization and incident pair.");
            seen.add(id);
            scores.push(row);
          }
        } catch (error) {
          throw new Error(`Batch ${index+1} of ${batches.length}: ${error instanceof Error?error.message:String(error)}`);
        }
      }
      if (before && before.version!==(await request<{version:string}>("/model")).version) {
        throw new Error("The active model changed during scoring. Upload the CSV again.");
      }
      scores.sort((a,b)=>b.risk_score-a.risk_score ||
        compareText(a.Timestamp,b.Timestamp) || compareText(a.OrgId,b.OrgId) || compareText(a.IncidentId,b.IncidentId));
      setActivity(current=>[{rows:scores.length,label:source,time:new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}, ...current].slice(0,4));
      setQuery("");setGrade("");setMinRisk(0);setAscending(false);setRows(scores);setPage(0);setSelected(null);setContributions(null);setSection("Alert triage");
      setMessage(`${scores.length} incidents analyzed by the champion.`);
    } catch (error) {setProblem(error instanceof Error?error.message:String(error));}
    finally {intakeRunning.current=false;setBusy(false);}
  }
  async function upload(event:ChangeEvent<HTMLInputElement>) {
    const file=event.target.files?.[0];event.target.value="";
    if (!file||intakeRunning.current) return;
    if (file.size>MAX_UPLOAD_BYTES) {setMessage("");setProblem("Choose a CSV no larger than 5 MiB.");return;}
    await analyze(()=>file.text(),"CSV upload");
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
    const link=document.createElement("a");link.href=url;link.download="soc-atp-queue.csv";link.click();URL.revokeObjectURL(url);
  }
  const champion=report?.metrics;
  const descriptions = {"Alert triage":"Inspect calibrated scores, filter the queue, and review individual incidents.",
    "Model performance":"Compare the preserved GUIDE benchmark, ranking results, and robustness checks.",
    "Active learning":"Review the acquisition experiment and manage protected candidate workflows.",
    "Documentation":"Understand the dataset, review safeguards, and local operation."};
  function navigate(next: typeof section) {setSection(next);setProblem("");setMessage("");}
  function openGrade(next:Grade) {setGrade(next);setQuery("");setMinRisk(0);setPage(0);navigate("Alert triage");}
  return <div className={`shell ${light?"light":""}`}>
    <aside className="sidebar">
      <div className="brand"><div className="brandmark"><img src="/brand/icon.svg" alt="" width={26} height={26}/></div><div>SOC-ATP<small>SOC WORKSPACE</small></div></div>
      <nav aria-label="Workspace">{pages.map(({name,icon:Icon})=><button key={name} onClick={()=>navigate(name)} aria-current={section===name?"page":undefined} className={section===name?"nav active":"nav"}><Icon size={18}/>{name}</button>)}</nav>
      
    </aside>
    <div className="workspace">
      <header className="topbar"><div>Workspace <ChevronRight size={13}/> {section}</div><div>
        <CommandPalette commands={[...pages.map(({name})=>({label:name,action:()=>navigate(name)})),
          {label:"Upload intake CSV",action:()=>intakeFile.current?.click(),disabled:busy||!online},
          {label:"Run sample intake",action:()=>void analyze(async()=>initial),disabled:busy||!online},
          {label:light?"Switch to dark mode":"Switch to light mode",action:()=>setLight(!light)}]}/>
        <span className={online?"status good":"status"}>{online===null?"Checking API":online?"API ready":"API unavailable"}</span>
        <button className="icon" title={light?"Dark mode":"Light mode"} aria-label={light?"Dark mode":"Light mode"} onClick={()=>setLight(!light)}>{light?<Moon size={18}/>:<Sun size={18}/>}</button></div></header>
      <main>
        <input id="intake-file" ref={intakeFile} type="file" accept=".csv,text/csv" hidden onChange={upload}/>
        <div className="page-enter" key={section}>
        {section==="Overview"?<Hero online={online} busy={busy} intake={()=>intakeFile.current?.click()} sample={()=>void analyze(async()=>initial)}/>:
          <div className="heading section-heading"><div><span className="eyebrow">SOC-ATP WORKSPACE</span><h1>{section}</h1><p>{descriptions[section]}</p></div>
            {section==="Alert triage"&&<button className="primary" disabled={busy||!online} onClick={()=>analyze(async()=>initial)}>{busy?"Scoring incidents…":"Run sample intake"}</button>}</div>}
        {problem&&<div className="notice error" role="alert">{problem}</div>}
        {message&&<div className="notice" role="status">{message}</div>}
        {busy&&<div className="notice" role="status"><span className="loading-ring"/>{intakeStatus}</div>}
        {section==="Overview"&&<Overview rows={rows} model={model} activity={activity} busy={busy}
          champion={champion?{name:champion.winner,f1:champion.calibrated_test.classification["macro avg"]["f1-score"],precision:champion.calibrated_test.ranking["100"].precision}:null}
          openTriage={()=>navigate("Alert triage")} openGrade={openGrade} openModel={()=>navigate("Model performance")}/>}
        {section==="Alert triage"&&<article className="panel">
          <div className="paneltop"><div><h2>Ranked incident queue</h2><p>Highest calibrated True Positive probability first.</p></div><div className="tools"><button className="secondary" disabled={busy||!online} onClick={()=>intakeFile.current?.click()}><Upload size={16}/> Upload CSV</button><button className="secondary" disabled={!filtered.length} onClick={exportCsv}><Download size={16}/>Export</button></div></div>
          <div className="filters"><label><Search size={16}/><input aria-label="Search incidents" placeholder="Search incident, alert, category" value={query} onChange={e=>{setQuery(e.target.value);setPage(0);}}/></label>
            <select aria-label="Predicted grade" value={grade} onChange={e=>{setGrade(e.target.value as Grade|"");setPage(0);}}><option value="">All grades</option>{Object.entries(labels).map(([v,l])=><option key={v} value={v}>{l}</option>)}</select>
            <label>Minimum risk <input aria-label="Minimum risk" type="number" min={0} max={100} value={minRisk} onChange={e=>{setMinRisk(Number(e.target.value));setPage(0);}}/></label></div>
          <div className="tablewrap"><table><thead><tr><th>Incident</th><th>Category</th><th>Prediction</th><th><button onClick={()=>{setAscending(!ascending);setPage(0);}}>Risk {ascending?"↑":"↓"}</button></th><th>Confidence</th><th>Priority</th></tr></thead><tbody>{filtered.slice(page*10,page*10+10).map(row=><tr key={key(row)}><td><button onClick={()=>{setSelected(row);setContributions(null);}}>{row.IncidentId}</button><small>{row.AlertId}</small></td><td>{row.Category??"Unknown"}</td><td><span className="status">{labels[row.prediction]}</span></td><td>{row.risk_score.toFixed(1)}</td><td>{pct(1-row.uncertainty)}</td><td>{row.priority_review?"Priority review":"Standard review"}</td></tr>)}</tbody></table></div>
          {!filtered.length&&<p className="empty">No matching incidents. Upload an intake CSV or run the sample.</p>}
          <div className="pagination"><span>{filtered.length} incidents</span><button disabled={page===0} onClick={()=>setPage(page-1)}>Previous</button><button disabled={(page+1)*10>=filtered.length} onClick={()=>setPage(page+1)}>Next</button></div>
        </article>}
        {section==="Alert triage"&&selected&&<article className="panel investigation"><div className="paneltop"><div><h2>{selected.IncidentId}</h2><p>{selected.Category??"Unknown category"} · {selected.AlertId}</p></div><button className="secondary" onClick={explain} disabled={explaining}>{explaining?"Explaining…":"Generate SHAP explanation"}</button></div><div className="grid">{Object.keys(labels).map(raw=>{const grade=raw as Grade;return <Bar key={grade} label={labels[grade]} value={selected[`p_${grade}`]} detail={pct(selected[`p_${grade}`])}/>;})}</div>{contributions&&<><h3>Feature contributions</h3><p>Signed contributions to the uncalibrated True Positive probability.</p>{contributions.map(c=><Bar key={c.Feature} label={c.Feature} value={Math.min(1,Math.abs(c["SHAP contribution"])*5)} detail={c["SHAP contribution"].toFixed(4)}/>)}</>}</article>}
        {section==="Alert triage"&&selected&&<AnalystPanel api={api} incident={input(selected)}/>}
        {section==="Model performance"&&<ModelAnalytics version={model?.version}><div className="command-bento">
          <article className="panel"><div className="eyebrow">FORWARD CROSS-VALIDATION</div><h2>Chronological model comparison</h2><p>Macro F1 across training folds.</p>
            {champion&&Object.entries(champion.comparison).map(([name,entry])=><Bar key={name} label={name} value={entry.cv_macro_f1} detail={entry.cv_macro_f1.toFixed(3)}/>)}
          </article>
          <article className="panel"><div className="eyebrow">TEMPORAL HOLDOUT</div><h2>Review capacity</h2><p>Precision and recall for the highest-ranked incidents.</p>
            {champion&&Object.entries(champion.calibrated_test.ranking).map(([k,m])=><div className="threshold-row" key={k}><strong>Top {k}</strong><span>Precision {pct(m.precision)}</span><span>Recall {pct(m.recall)}</span></div>)}
          </article>
          {champion&&<article className="panel"><div className="eyebrow">CLASSIFICATION</div><h2>Confusion matrix</h2><p>Rows show actual grades. Columns show predicted grades.</p><div className="tablewrap"><table className="matrix"><thead><tr><th scope="col">Grade</th>{champion.calibrated_test.confusion_labels.map(label=><th scope="col" key={label}>{labels[label as Grade]??label}</th>)}</tr></thead><tbody>{champion.calibrated_test.confusion_matrix.map((row,i)=><tr key={i}><th scope="row">{labels[champion.calibrated_test.confusion_labels[i] as Grade]}</th>{row.map((cell,j)=><td className={i===j?"matrix-diagonal":""} key={j}>{cell.toLocaleString()}</td>)}</tr>)}</tbody></table></div></article>}
          {report&&<article className="panel"><div className="eyebrow">STRESS TESTS</div><h2>Input robustness</h2><p>Historical macro F1 under controlled categorical changes.</p>{Object.entries(report.robustness).map(([name,value])=><Bar key={name} label={name.replaceAll("_"," ")} value={value.macro_f1} detail={value.macro_f1.toFixed(3)}/>)}</article>}
        </div></ModelAnalytics>}
        {section==="Active learning"&&<><LearningCurves/><details className="earlier-trials"><summary>Earlier acquisition experiment</summary><article className="panel"><div className="eyebrow">HISTORICAL EXPERIMENT</div><h2>Original development experiment</h2><p>The earlier entropy runs used identical starts. Use the paired results above to compare strategies.</p><div className="grid">{report&&[100,400].map(budget=><div className="inset" key={budget}><h3>{budget} labels</h3>{["entropy","random"].map(strategy=>{const set=report.active_learning.rounds.filter(r=>r.labels===budget&&r.strategy===strategy);const avg=set.reduce((sum,r)=>sum+r.macro_f1,0)/set.length;return <Bar key={strategy} label={strategy} value={avg} detail={avg.toFixed(4)}/>;})}</div>)}</div></article></details></>}
        {section==="Active learning"&&<AnalystPanel api={api}/>}
        {section==="Documentation"&&<article className="panel"><h2>SOC-ATP</h2><p>AI SOC Alert Triage and Prioritization.</p><h3>Model and dataset</h3><p>Microsoft GUIDE v2. Calibrated Random Forest trained on observation-time incident features.</p><h3>Responsible review</h3><p>Risk scores guide triage. Verify the underlying evidence before an escalation or final disposition.</p><h3>Native deployment</h3><p>Open Start_SOC-ATP.command on macOS or Start_SOC-ATP.bat on Windows. The Streamlit launcher provides a local alternative.</p><h3>Upload a CSV</h3><p>Use the column names in GUIDE_100.csv. Keep one row per organization and incident at its first timestamp. Include the UTC hour, Monday-based weekday and intake counts. Keep grades in a separate file. The queue combines up to 20,000 incidents in requests of at most 500 each.</p><a href="https://colab.research.google.com/github/mekkawy777/SOC-ATP-Public/blob/v1.1.0/notebooks/SOC-ATP.ipynb">Open the Colab notebook</a></article>}
        </div>
      </main>
    </div>
  </div>;
}
function Bar({label,value,detail}:{label:string;value:number;detail:string}){return <div className="barrow"><div><span>{label}</span><strong>{detail}</strong></div><div className="track"><span style={{width:`${Math.max(0,Math.min(1,value))*100}%`}}/></div></div>;}
