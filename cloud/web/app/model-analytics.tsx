"use client";

import { useState, type ReactNode } from "react";
import evidence from "./study-summary.json";

const n = (x: number) => x.toLocaleString("en-US");
const pct = (x: number, digits=1) => (100*x).toFixed(digits)+"%";
const f = (x: number) => x.toFixed(3);
const grade = (s: string) => s.replace("Positive"," Positive");
const panels = ["Benchmark","Review policy","Independent study","Drift & robustness","SHAP","Learning curves"] as const;

function Selectors({items,value,onChange,label}:{items:readonly string[],value:string,onChange:(x:string)=>void,label:string}){
  return <div className="evidence-switch" role="group" aria-label={label}>{items.map(k=>
    <button key={k} type="button" aria-pressed={value===k} onClick={()=>onChange(k)}>{k}</button>)}</div>;
}

function Numbers({items}:{items:[string,string][]}) {
  return <dl className="evidence-figures">{items.map(([name,value])=>
    <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>;
}

function Table({title,columns,rows,active=-1}:{title:string,columns:string[],rows:(string|number)[][],active?:number}) {
  return <div className="evidence-wrap">
    {columns.length>4&&<span className="scroll-tip">Scroll across for all columns →</span>}
    <div className="tablewrap evidence-table" role="region" aria-label={title} tabIndex={0}>
    <table aria-label={title}><thead><tr>{columns.map(c=><th key={c} scope="col">{c}</th>)}</tr></thead>
      <tbody>{rows.map((row,i)=><tr key={String(row[0])} className={active===i?"evidence-highlight":""}>
        <th scope="row">{row[0]}</th>{row.slice(1).map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody>
    </table></div></div>;
}

function Trend({x,series,title}:{x:string[],series:{name:string,values:number[]}[],title:string}) {
  const values=series.flatMap(s=>s.values);
  const min=Math.max(0,Math.floor((Math.min(...values)-.002)*100)/100);
  const max=Math.min(1,Math.ceil((Math.max(...values)+.002)*100)/100);
  const xx=(i:number)=>52+i*420/(x.length-1);
  const yy=(v:number)=>144-(v-min)/(max-min)*124;
  return <figure className="evidence-trend">
    <svg viewBox="0 0 512 180" role="img" aria-label={title}>
      {[min,(min+max)/2,max].map(t=><g key={t}><line x1="52" x2="472" y1={yy(t)} y2={yy(t)} stroke="var(--stroke)" />
        <text x="42" y={yy(t)+4} textAnchor="end">{t.toFixed(3)}</text></g>)}
      {x.map((label,i)=><text key={label} textAnchor="middle" x={xx(i)} y="167">{label}</text>)}
      {series.map(({name,values},j)=><g key={name} stroke={j?"var(--grade-true)":"var(--accent)"}>
        <polyline fill="none" strokeWidth="2.6" strokeDasharray={j?"6 4":"none"} points={values.map((v,i)=>xx(i)+","+yy(v)).join(" ")}/>
        {values.map((v,i)=><circle key={i} cx={xx(i)} cy={yy(v)} r="3.5" fill="var(--panel)" strokeWidth="2"><title>{name+" at "+x[i]+" = "+v.toFixed(4)}</title></circle>)}
      </g>)}
    </svg>
    <figcaption>{series.map((s,i)=><span key={s.name}>{i?"┄ ":"━ "}{s.name}</span>)}</figcaption>
  </figure>;
}

function Benchmark({children}:{children:ReactNode}){
  const op=evidence.policies[1];
  return <>
    <Numbers items={[["Logistic baseline · F1",f(evidence.baseline)],["Deployed forest · F1",f(evidence.original_f1)],["TP classification recall",pct(evidence.original_recall)],["TP priority recall",pct(op.recall)]]}/>
    <article className="panel">
      <div className="eyebrow">ORIGINAL TEMPORAL HOLDOUT</div>
      <h2>Classification and review answer different questions</h2>
      <p>The largest of three probabilities sets the grade. The {pct(evidence.threshold,0)} risk threshold instead sends {n(op.surfaced)} of {n(op.surfaced+op.missed)} genuine incidents to priority review. Both measures use the same {n(evidence.original_n)} incidents.</p>
      <Table title="Original per-class benchmark" columns={["Grade","Logistic P","Logistic R","Logistic F1","Forest P","Forest R","Forest F1","Incidents"]}
        rows={evidence.classes.map((c,i)=>{const a=evidence.baseline_classes[i],b=evidence.classes_report[i];return [grade(c),f(a.precision),f(a.recall),f(a["f1-score"]),f(b.precision),f(b.recall),f(b["f1-score"]),n(b.support)]})}/>
      <p>P and R denote precision and recall. True Positive PR-AUC {f(evidence.original_pr)} · Brier score {f(evidence.original_brier)}. A lower Brier score means smaller probability errors.</p>
    </article>{children}
  </>;
}

function Policy(){
  const [index,setIndex]=useState(1);
  const current=evidence.policies[index];
  return <><div className="command-bento">
    <article className="panel"><div className="eyebrow">ORIGINAL HOLDOUT · SCENARIO</div><h2>What does a missed incident cost?</h2>
      <p>Choose the cost of deferring one genuine incident relative to one review. Each cutoff was selected on validation records. This simulation leaves the original {pct(evidence.threshold,0)} policy unchanged.</p>
      <Selectors label="Missed incident cost ratio" items={evidence.policies.map(p=>p.ratio+":1")} value={current.ratio+":1"} onChange={v=>setIndex(evidence.policies.findIndex(p=>v===p.ratio+":1"))}/>
      <div aria-live="polite" className="policy-total"><strong>{n(current.reviewed)}</strong> prioritized at {pct(current.threshold)} risk or above</div>
      <div className="review-split"><i style={{width:pct(current.reviewed/evidence.original_n,4)}}/></div>
      <p>{n(current.deferred)} deferred · {current.deferred_hours.toFixed(1)} hours of immediate review deferred at five minutes each. Actual time saved is unknown.</p>
    </article>
    <article className="panel"><div className="eyebrow">OPERATIONAL DECISION</div><h2>Priority confusion matrix</h2>
      <p>Rows show recorded outcomes. Columns show the review decision.</p>
      <Table title="Priority confusion matrix" columns={["Actual","Defer","Review"]} rows={[[ "Other",n(current.binary[0][0]),n(current.binary[0][1])],["Genuine",n(current.binary[1][0]),n(current.binary[1][1])]]}/>
      <p>{pct(current.recall)} of genuine incidents surfaced. {n(current.missed)} fell below the threshold.</p>
    </article>
  </div>
  <article className="panel"><h2>Cost sensitivity</h2><p>One unit per review plus the chosen penalty for each genuine incident deferred. Review-all costs {n(current.review_all_cost)} units.</p>
    <Table title="Cost sensitivity" active={index} columns={["Penalty","Cutoff","Review","Defer","Surfaced","Missed","Hours","Cost","vs all"]}
      rows={[...evidence.policies.map(p=>[p.ratio+":1",pct(p.threshold),n(p.reviewed),n(p.deferred),n(p.surfaced),n(p.missed),p.hours.toFixed(1),n(p.cost),n(p.delta_vs_all)]),
      ["Review all","0%",n(evidence.original_n),0,n(current.surfaced+current.missed),0,current.review_all_hours.toFixed(1),n(current.review_all_cost),0]]}/>
  </article></>;
}

function Comparison(){
  const best=evidence.models.find(m=>m.key===evidence.nominee)!;
  const contrast=evidence.contrast;
  return <><article className="panel"><div className="eyebrow">SEPARATE HOLDOUT · {n(evidence.independent_n)} INCIDENTS</div>
    <h2>More context improved classification</h2>
    <p>Validation selected the enriched forest across five measures. Its macro F1 gain over the deployed forest was {f(contrast.delta)} with a 95% organization bootstrap interval of {f(contrast.ci95[0])} to {f(contrast.ci95[1])}.</p>
    <Table title="Independent comparison" active={evidence.models.indexOf(best)} columns={["Model","Raw F1","Cal. F1","Weighted F1","TP recall","P@100","TP PR-AUC","Brier","20:1 cost"]}
      rows={evidence.models.map(m=>[m.name,f(m.raw_f1),f(m.macro_f1),f(m.weighted_f1),pct(m.tp_recall),pct(m.precision100,0),f(m.pr_auc),f(m.brier),n(m.cost20)])}/>
    <p>Raw and calibrated F1 are macro averages. The seven-field logistic comparator was refitted for this study. Calibration hurt its TP recall. The original baseline remains in Benchmark.</p>
    <p>CatBoost had the highest calibrated macro F1 here. The enriched forest’s first 100 results came from a single organization and detector. These research models require fields missing from the live intake. The released model uses the original seven fields.</p>
  </article>
  <article className="panel"><div className="eyebrow">MERGE AUDIT · {n(evidence.merge.n)} NEW INCIDENTS</div>
    <h2>Shared evaluation of both implementations</h2>
    <p>Both saved forests and the locked Codex nominee scored the same new incident keys. The Antigravity diagnostic replaces SuspicionLevel with the trained missing category. Each model uses its frozen review policy.</p>
    <Table title="Joint model comparison" active={0} columns={["Model","Macro F1","TP recall","P@100","Brier","20:1 cost","Review","Missed"]} rows={evidence.merge.rows.map(m=>[m.name,f(m.macro_f1),pct(m.tp_recall),pct(m.precision100,0),f(m.brier),n(m.cost20),n(m.reviewed),n(m.missed)])}/>
    <p>SuspicionLevel lacks documented assignment time. Historical Antigravity extraction also filtered missing labels before aggregation. Both enriched schemas require additional prediction-time input. The original released forest is the approved deployment.</p>
  </article></>;
}

function Drift(){
  const [model,setModel]=useState(0);
  const [kind,setKind]=useState("Missing");
  const group=evidence.drift[model];
  const stress=group.stress.filter(s=>s.change===kind.toLowerCase());
  return <>
    <Selectors label="Drift model" items={evidence.drift.map(m=>m.name)} value={group.name} onChange={s=>setModel(evidence.drift.findIndex(m=>m.name===s))}/>
    <div className="command-bento">
      <article className="panel"><div className="eyebrow">13–17 JUNE 2024 · UTC</div><h2>Performance over time</h2>
        <p>Independent records by published alert date. The first and last days are partial. GUIDE perturbs timestamps for privacy.</p>
        <Trend x={group.days.map(d=>d.day.slice(-2)+" Jun")} series={[{name:"Macro F1",values:group.days.map(d=>d.macro_f1)}]} title="Macro F1 by published day"/>
        <Table title="Daily drift" columns={["June","Cases","Macro F1","TP recall","Missed"]} rows={group.days.map(d=>[d.day.slice(-2),n(d.n),f(d.macro_f1),pct(d.tp_recall),n(d.missed)])}/>
      </article>
      <article className="panel"><div className="eyebrow">DETECTOR COVERAGE</div><h2>Where evidence is sparse</h2>
        <p>Groups count how often each detector appeared in the independent study’s fitting window. The deployed model does not read detector codes.</p>
        <Table title="Detector support" columns={["Fit cases","Test cases","Macro F1","Missed"]} rows={group.support.map(d=>[d.group,n(d.n),f(d.macro_f1),n(d.missed)])}/>
        <p>Route unfamiliar rules for manual inspection. Monitor the mix of categories and labels before changing review policy.</p>
      </article>
    </div>
    <article className="panel"><h2>Degraded inputs</h2><p>Nested random masks affect each categorical field. Review and missed counts use the model’s fixed 20:1 policy.</p>
      <Selectors label="Corruption type" items={["Missing","Unseen"]} value={kind} onChange={setKind}/>
      <Table title="Corruption curve" columns={["Affected","Macro F1","TP recall","Review","Missed","Cost"]} rows={stress.map(s=>[s.percent+"%",f(s.macro_f1),pct(s.tp_recall),n(s.reviewed),n(s.missed),n(s.cost)])}/>
      <p>More reviews can reduce misses even while classification worsens. Check both outcomes together.</p>
    </article>
  </>;
}

function Attribution(){
  return <><article className="panel"><div className="eyebrow">DEPLOYED FOREST · KERNEL SHAP</div><h2>Global feature importance</h2>
    <p>Mean absolute contribution to the raw True Positive probability across 64 original holdout incidents. The reference sample contains 32 training rows.</p>
    {evidence.shap.map(s=><div className="barrow" key={s.feature}><div><span>{s.feature}</span><strong>{s.mean_absolute_shap.toFixed(4)}</strong></div>
      <div className="track"><span style={{width:pct(s.mean_absolute_shap/evidence.shap[0].mean_absolute_shap)}}/></div></div>)}
  </article><div className="command-bento">{evidence.examples.map((e,i)=>
    <article className="panel" key={e.kind}><div className="eyebrow">{i?"MISSED INCIDENT":"UNNECESSARY PRIORITY"}</div>
      <h2>{i?"False negative":"False positive"}</h2>
      <p>{e.features.Category} · {e.features.EntityType} · {pct(e.risk,2)} calibrated risk. The recorded grade was {grade(e.actual)} and the model predicted {grade(e.predicted)}.</p>
      <Table title={"Local SHAP "+e.kind} columns={["Feature","Contribution"]} rows={Object.entries(e.contribution).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,3).map(([k,v])=>[k,(v>0?"+":"")+v.toFixed(4)])}/>
      <p>The full set of contributions moves the raw score from {f(e.expected_raw)} to {f(e.raw_p)}. Inspect the underlying evidence before deciding.</p>
    </article>)}</div></>;
}

export function LearningCurves(){
  const [metric,setMetric]=useState("Macro F1");
  const field=metric==="Macro F1"?"macro_f1":"tp_recall";
  const last=evidence.learning[evidence.learning.length-1][field];
  return <article className="panel study-learning"><div className="eyebrow">DEVELOPMENT POOL · {evidence.pairs} PAIRED RUNS</div>
    <h2>Uncertainty versus random sampling</h2>
    <p>Each pair starts with the same 4,000 incidents and uses the same model seed. Starting samples and seeds vary between pairs. Historical grades simulate feedback.</p>
    <Selectors label="Acquisition metric" items={["Macro F1","TP recall"]} value={metric} onChange={setMetric}/>
    <div className="learning-pair">
      <Trend title={metric+" by additional label budget"} x={evidence.learning.map(k=>String(k.added))}
        series={[{name:"Entropy",values:evidence.learning.map(j=>j[field].entropy.mean)},{name:"Random",values:evidence.learning.map(j=>j[field].random.mean)}]}/>
      <Table title="Learning curves" columns={["Added labels","Entropy ± SD","Random ± SD"]} rows={evidence.learning.map(s=>[n(s.added),...[s[field].entropy,s[field].random].map(v=>v.mean.toFixed(4)+" ± "+v.sd.toFixed(4))])}/>
    </div>
    <p>At 400 labels the paired difference is {last.delta.toFixed(5)}. The 95% interval of {last.paired_ci95[0].toFixed(4)} to {last.paired_ci95[1].toFixed(4)} includes zero. Neither strategy has a clear advantage.</p>
    <p>Separate lifecycle test · {evidence.lifecycle.pass_count} of {evidence.lifecycle.total} candidates passed the promotion gate. All promoted versions were rolled back in isolated storage.</p>
  </article>;
}

export default function ModelAnalytics({children,version}:{children:ReactNode,version?:string}) {
  const [tab,setTab]=useState<string>(panels[0]);
  return <section className="model-study" aria-label="Model analytics">
    <Selectors label="Model analysis" items={panels} value={tab} onChange={setTab}/>
    {version&&version!=="initial"&&<p role="status">The active registry version is {version.slice(0,12)}. These historical scores describe the original release and fixed research runs.</p>}
    <div className="evidence-view" key={tab}>
      {tab==="Benchmark"&&<Benchmark>{children}</Benchmark>}
      {tab==="Review policy"&&<Policy/>}
      {tab==="Independent study"&&<Comparison/>}
      {tab==="Drift & robustness"&&<Drift/>}
      {tab==="SHAP"&&<Attribution/>}
      {tab==="Learning curves"&&<LearningCurves/>}
    </div>
  </section>;
}
