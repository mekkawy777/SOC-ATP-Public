"use client";

import { FormEvent, useState } from "react";
import { LockKeyhole, RefreshCw } from "lucide-react";

type Grade = "TruePositive" | "BenignPositive" | "FalsePositive";
type Incident = { OrgId: string; IncidentId: string; AlertId: string; Category: string | null };
type PoolIncident = Incident & { entropy: number };
type Entry = { id: number; organization: string; incident: string; label: Grade; status: string; reviewed_at: string };
type Candidate = {
  version: string; parent: string; eligible: boolean; created_at_utc?: string; artifact_sha256?: string;
  candidate?: {macro_f1:number;tp_recall:number}; incumbent?: {macro_f1:number;tp_recall:number};
};
type Registry = { active: {name:string; version:string; threshold:number}; candidates: Candidate[] };
type Job = { id?: string; status: string; candidate_version?: string; detail?: string };

export default function AnalystPanel({ api, incident }: {api:string; incident?:Incident}) {
  const [input,setInput]=useState("");
  const [token,setToken]=useState("");
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [error,setError]=useState("");
  const [reviews,setReviews]=useState<Entry[]>([]);
  const [registry,setRegistry]=useState<Registry|null>(null);
  const [pool,setPool]=useState<PoolIncident[]>([]);
  const [poolIndex,setPoolIndex]=useState(0);
  const [job,setJob]=useState<Job|null>(null);
  const [limited,setLimited]=useState(false);

  async function send<T>(path:string, credential:string, payload?:object):Promise<T> {
    const response=await fetch(api+path,{
      method:payload?"POST":"GET",cache:"no-store",redirect:"error",
      headers:{"Authorization":"Bearer "+credential,...(payload?{"Content-Type":"application/json"}:{})},
      body:payload?JSON.stringify(payload):undefined,
    });
    if(!response.ok){
      const detail=await response.json().catch(()=>null);
      throw new Error(typeof detail?.detail==="string"?detail.detail:`Administrative request failed (${response.status}).`);
    }
    return response.json() as Promise<T>;
  }

  async function refresh(credential:string) {
    const [reviewResult, registryResult, poolResult, jobResult]=await Promise.allSettled([
      send<Entry[]>("/admin/feedback",credential),
      send<Registry>("/admin/registry",credential),
      send<PoolIncident[]>("/admin/development",credential),
      send<Job>("/admin/training",credential),
    ]);
    if(reviewResult.status==="rejected"&&registryResult.status==="rejected") throw reviewResult.reason;
    setReviews(reviewResult.status==="fulfilled"?reviewResult.value:[]);
    setRegistry(registryResult.status==="fulfilled"?registryResult.value:null);
    setPool(poolResult.status==="fulfilled"?poolResult.value:[]);
    setJob(jobResult.status==="fulfilled"?jobResult.value:null);
    setPoolIndex(0);
    setLimited([reviewResult,registryResult,poolResult,jobResult].some(result=>result.status==="rejected"));
  }

  async function run(operation:()=>Promise<void>) {
    setMessage("");setError("");setBusy(true);
    try{await operation();}catch(reason){setError(reason instanceof Error?reason.message:String(reason));}
    finally{setBusy(false);}
  }

  async function signIn(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const credential=input.trim();
    await run(async()=>{await refresh(credential);setToken(credential);setInput("");});
  }

  async function save(event:FormEvent<HTMLFormElement>, development:boolean) {
    event.preventDefault();
    const data=new FormData(event.currentTarget);
    const review={label:String(data.get("label")),analyst:String(data.get("analyst")),note:String(data.get("note")||"")};
    if(development&&!pool[poolIndex]||!development&&!incident)return;
    const selected=pool[poolIndex];
    await run(async()=>{
      await send(development?"/admin/development/review":"/admin/feedback",token,
        development?{...review,organization:String(selected.OrgId),incident:String(selected.IncidentId)}
          :{...review,incident,status:String(data.get("status"))});
      await refresh(token);setMessage("Review saved.");
    });
  }

  async function action(path:string, confirmation?:string) {
    if(confirmation&&!window.confirm(confirmation)) return;
    await run(async()=>{await send(path,token,{});await refresh(token);setMessage("Administrative request accepted.");});
  }

  const fields=(development:boolean)=><>
    <label>Analyst<input name="analyst" required maxLength={80} autoComplete="off"/></label>
    <label>Corrected label<select name="label" required defaultValue=""><option value="" disabled>Select a label</option><option value="TruePositive">True Positive</option><option value="BenignPositive">Benign Positive</option><option value="FalsePositive">False Positive</option></select></label>
    {!development&&<label>Review status<select name="status"><option>Reviewed</option><option>In review</option><option>Escalated</option></select></label>}
    <label>Review note<textarea name="note" maxLength={1000}/></label>
    <button className="primary" disabled={busy}>Save review</button>
  </>;

  if(!api) return null;
  return <article className="panel analyst">
    <div className="paneltop"><div><h2><LockKeyhole size={17}/> Protected analyst workspace</h2><p>Administration requires a server-issued credential.</p></div>
      {token&&<div className="tools"><button className="secondary" disabled={busy} onClick={()=>run(()=>refresh(token))}><RefreshCw size={14}/> Refresh</button><button className="secondary" disabled={busy} onClick={()=>{setToken("");setRegistry(null);setReviews([]);setPool([]);setJob(null);setMessage("");setError("");}}>Lock workspace</button></div>}</div>
    {error&&<div className="notice error" role="alert">{error}</div>}{message&&<div className="notice" role="status">{message}</div>}
    {!token?<form className="analyst-form" onSubmit={signIn}><label>Administrator token<input type="password" required autoComplete="off" value={input} onChange={e=>setInput(e.target.value)}/></label><button className="primary" disabled={busy}>Unlock workspace</button></form>:<>
      {limited&&<p>Some administrative services are unavailable on this deployment.</p>}
      {incident&&<form className="analyst-form" onSubmit={event=>save(event,false)}><h3>Review {incident.IncidentId}</h3>{fields(false)}</form>}
      {!incident&&<div className="grid">
        <section><h3>Development review queue</h3>{pool.length?<form className="analyst-form" onSubmit={event=>save(event,true)}>
          <label>Uncertain incident<select value={poolIndex} onChange={e=>setPoolIndex(Number(e.target.value))}>{pool.map((row,index)=><option key={`${row.OrgId}/${row.IncidentId}`} value={index}>{row.IncidentId} · entropy {row.entropy.toFixed(3)}</option>)}</select></label>
          {fields(true)}</form>:<p>No pending development records available.</p>}
          {job&&<div><p>Training status <strong>{job.status}</strong>{job.detail? ` · ${job.detail}`:""}</p><button className="secondary" disabled={busy||["queued","running"].includes(job.status)} onClick={()=>action("/admin/training")}>Queue candidate training</button></div>}
        </section>
        <section><h3>Model registry</h3>{registry?<><p>Active model <strong>{registry.active.name}</strong> · {registry.active.version}</p>
          {registry.candidates.length===0&&<p>No candidates are stored.</p>}
          {registry.candidates.map(candidate=><div className="candidate" key={candidate.version}><strong>{candidate.version.slice(0,12)}</strong><p>{candidate.eligible?"Promotion gate passed":"Promotion gate did not pass"} · {candidate.artifact_sha256?"Checksum recorded":"Legacy artifact"}</p>
            {candidate.candidate&&<p>Candidate macro F1 {candidate.candidate.macro_f1.toFixed(3)} · TP recall {candidate.candidate.tp_recall.toFixed(3)}</p>}
            <button className="secondary" disabled={busy||!candidate.eligible||candidate.parent!==registry.active.version} onClick={()=>action(`/admin/registry/${candidate.version}/promote`,"Promote this eligible candidate?")}>Promote</button></div>)}
          <button className="secondary" disabled={busy||registry.active.version==="initial"} onClick={()=>action("/admin/registry/rollback","Restore the previous active model?")}>Roll back active model</button></>:<p>No registry available.</p>}</section>
      </div>}
      <h3>Recent analyst reviews</h3>
      {reviews.length?<div className="tablewrap"><table><thead><tr><th>Incident</th><th>Label</th><th>Status</th><th>Reviewed</th></tr></thead><tbody>{reviews.slice(0,10).map(item=><tr key={item.id}><td>{item.incident}</td><td>{item.label}</td><td>{item.status}</td><td>{new Date(item.reviewed_at).toLocaleString()}</td></tr>)}</tbody></table></div>:<p>No review records available.</p>}
    </>}
  </article>;
}
