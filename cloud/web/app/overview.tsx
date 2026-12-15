"use client";
import { useEffect, useState } from "react";
import { Activity, ArrowRight, Gauge, Layers3, ShieldCheck, Upload, Zap } from "lucide-react";

export type Grade = "TruePositive" | "BenignPositive" | "FalsePositive";
export const labels: Record<Grade, string> = {
  TruePositive: "True Positive", BenignPositive: "Benign Positive", FalsePositive: "False Positive",
};
type Incident = { prediction: Grade; risk_score: number; priority_review: boolean };
type Model = { name: string; version: string; threshold: number };
type Batch = { rows: number; label: string; time: string };
const grades: Grade[] = ["TruePositive","BenignPositive","FalsePositive"];
const tones = ["var(--grade-true)","var(--grade-benign)","var(--grade-false)"];

export function Count({ number }: {number:number}) {
  const [shown,setShown]=useState(number);
  useEffect(()=>{
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {setShown(number);return;}
    const start=performance.now();
    let frame=0;
    function tick(now:number) {
      const p=Math.min(1,(now-start)/440);
      setShown(Math.round(number*(1-Math.pow(1-p,3))));
      if(p<1)frame=requestAnimationFrame(tick);
    }
    frame=requestAnimationFrame(tick);
    return ()=>cancelAnimationFrame(frame);
  },[number]);
  return <span aria-label={number.toLocaleString()}>{shown.toLocaleString()}</span>;
}

export function Hero({ online, busy, sample, intake }: {
  online:boolean|null;busy:boolean;sample:()=>void;intake:()=>void;
}) {
  return <section className="command-hero">
    <div className="hero-grid" aria-hidden="true"/>
    <div className="orbital" aria-hidden="true">
      <div className="orbit orbit-outer"/><div className="orbit orbit-inner"/>
      <div className="orbit orbit-core"/><div className="orbit-cross"/>
      <div className="orbit-mark"><img src="/brand/icon.svg" alt="" width={104} height={104}/></div>
    </div>
    <div className="hero-content">
      <div className="eyebrow hero-kicker"><span/> SECURITY OPERATIONS / CET433</div>
      <h1 aria-label="Overview">Incident command<span>.</span></h1>
      <p>Score an intake, prioritize analyst review, and inspect the evidence behind each prediction.</p>
      <div className="hero-actions">
        <button className="primary" onClick={intake} disabled={busy||!online}><Upload size={17}/>Upload intake CSV</button>
        <button className="secondary" disabled={busy||!online} onClick={sample}>
          {busy?"Scoring incidents…":"Run sample intake"}<ArrowRight size={16}/>
        </button>
      </div>
      <div className="hero-foot"><span className="signal-dot"/>{online===null?"Checking local inference":online?"Local inference ready":"Local inference unavailable"}</div>
    </div>
  </section>;
}

export default function Overview({ rows, model, champion, activity, openTriage, openGrade, openModel, busy }:{
  rows:Incident[]; model:Model|null; champion:{name:string; f1:number; precision:number}|null;
  activity:Batch[]; openTriage:()=>void; openGrade:(grade:Grade)=>void; openModel:()=>void;busy:boolean;
}) {
  const [focused,setFocused]=useState<Grade|null>(null);
  const counts=grades.map(label=>rows.filter(row=>row.prediction===label).length);
  const bins=Array.from({length:10},(_,i)=>rows.filter(row=>Math.min(9,Math.floor(row.risk_score/10))===i).length);
  const max=Math.max(1,...bins);
  const priority=rows.filter(row=>row.priority_review).length;
  const total=rows.length;
  let offset=0;
  return <>
    <div className="session-strip">
      <div><span><Layers3 size={15}/> Analyzed this session</span><strong><Count number={total}/></strong></div>
      <div><span><Zap size={15}/> Priority review</span><strong><Count number={priority}/></strong></div>
      <div><span><ShieldCheck size={15}/> Standard review</span><strong><Count number={total-priority}/></strong></div>
      <div><span><Gauge size={15}/> Priority threshold</span><strong>{model ? `${(100*model.threshold).toFixed(0)}%` : "—"}</strong></div>
    </div>
    <div className="command-bento">
      <article className="panel risk-panel">
        <div className="paneltop"><div><div className="eyebrow">SESSION ANALYTICS</div><h2>Risk distribution</h2><p>Calibrated True Positive probability × 100</p></div><Activity size={21} className="panel-icon"/></div>
        <div className={`risk-plot ${busy?"skeleton":""}`} role="img" aria-label={total?bins.map((count,i)=>`${i*10} to ${i*10+9}: ${count}`).join("; "):"No session data"}>
          {bins.map((count,i)=><div className="risk-bin" key={i} title={`${i*10}–${i===9?100:i*10+9}: ${count} incidents`}>
            <span className={count?"risk-column filled":"risk-column"} style={{height:count?`${12+88*count/max}%`:"3px"}}/>
          </div>)}
          {!total&&!busy&&<span className="plot-empty">Awaiting intake data</span>}
        </div>
        <div className="plot-axis"><span>0</span><span>25</span><span>50</span><span>75</span><span>100</span></div>
        <div className="panel-foot"><span>{total ? `${total} incidents in the latest batch` : "Run the sample or upload a CSV to populate this chart."}</span><button className="text-action" onClick={openTriage}>Open queue <ArrowRight size={15}/></button></div>
      </article>
      <article className="panel grade-panel">
        <div className="eyebrow">MODEL OUTPUT</div><h2>Classification mix</h2><p>Predicted grades for the latest intake</p>
        <div className="mix">
          <div className="mix-ring">
            <svg viewBox="0 0 124 124" aria-hidden="true"><circle cx="62" cy="62" r="51" className="ring-track"/>
              {counts.map((count,i)=>{ const length=total?count/total*320.44:0;const start=offset;offset+=length;return <circle key={i} cx="62" cy="62" r="51" fill="none" stroke={tones[i]} strokeWidth="11" strokeDasharray={`${Math.max(0,length-3)} 320.44`} strokeDashoffset={-start} opacity={focused && focused !== grades[i] ? 0.32 : 1} transform="rotate(-90 62 62)"/>;})}
            </svg>
            <div><strong><Count number={focused?counts[grades.indexOf(focused)]:total}/></strong><small>{focused?labels[focused]:"Scored"}</small></div>
          </div>
          <div className="mix-legend">{grades.map((label,i)=><button key={label} title={`Filter queue to ${labels[label]}`} disabled={!total} onFocus={()=>setFocused(label)} onBlur={()=>setFocused(null)} onMouseEnter={()=>setFocused(label)} onMouseLeave={()=>setFocused(null)} onClick={()=>openGrade(label)}>
            <i style={{background:tones[i]}}/>{labels[label]}<strong>{counts[i]}</strong>
          </button>)}</div>
        </div>
      </article>
      <article className="panel model-panel">
        <div className="eyebrow">TEMPORAL HOLDOUT</div><h2>{champion?.name??"Benchmark unavailable"}</h2>
        <p>Recorded benchmark results. The active instance is {model?.name??"not available"}.</p>
        {champion&&<div className="benchmark-values"><div><strong>{(100*champion.f1).toFixed(1)}%</strong><span>Macro F1</span></div><div><strong>{(100*champion.precision).toFixed(1)}%</strong><span>Precision@100</span></div></div>}
        <button className="text-action" onClick={openModel}>See model performance <ArrowRight size={15}/></button>
      </article>
      <article className="panel activity-panel">
        <div className="eyebrow">THIS BROWSER SESSION</div><h2>Recent intake</h2>
        {!activity.length?<p>No intake activity yet. Completed local scoring runs will appear here.</p>:
          <ul>{activity.map((entry,i)=><li key={i}><span className="activity-dot"/><div><strong>{entry.label}</strong><small>{entry.rows} incidents scored</small></div><time>{entry.time}</time></li>)}</ul>}
      </article>
    </div>
  </>;
}
