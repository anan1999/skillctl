// Only the reviewed environment line can go to the clipboard.
$('feedback-open').addEventListener('click', () => {
  $('feedback-status').textContent = '';
  $('feedback-dialog').showModal();
});
$('feedback-close').addEventListener('click', () => $('feedback-dialog').close());
$('feedback-copy').addEventListener('click', async () => {
  const info = $('feedback-info');
  try {
    await navigator.clipboard.writeText(info.value);
    $('feedback-status').textContent = '已複製';
  } catch {
    info.focus();
    info.select();
    $('feedback-status').textContent = '請手動複製選取的文字';
  }
});

// Orientation, dashboard evidence and local-only experiment comparisons.
function renderGuide(t) {
  $('guide').hidden = !fresh || !t?.skills?.length || !!selected;
  if ($('guide').hidden) return;
  const actions = [
    ['update-available','上游有新版本','先比較變更，確認目的位置後再套用。','檢查更新'],
    ['local-drift','保護你的本機修改','比較兩邊的變更，再決定要保留還是合併。','檢查差異'],
    ['invalid','有技能需要檢查','開啟診斷查看問題與處理方式。','查看診斷'],
    ['unmanaged-conflict','本機內容與來源不同','先核對差異，再決定是否接管。','比較內容'],
    ['missing','有可安裝的技能','先預覽檔案與目的位置，確認後才會寫入。','查看技能']
  ];
  if (inventory.demo) actions.unshift(['local-drift','練習一次安全更新','選擇「預覽合併更新」，核對差異後套用，再試試復原。','開始練習']);
  let row;
  const suggestion = actions.find(([status]) => {
    row = t.skills.find(r=>r.status===status && (!inventory.demo || status!=='local-drift' || r.name==='merge-demo'));
    return row;
  });
  $('guide').hidden = !suggestion || activeFilter!=='all' || !!$('query').value || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(row.name);
  if (!suggestion) return;
  $('guide-title').textContent = suggestion[1] + ' · ' + row.name;
  $('guide-text').textContent = suggestion[2];
  $('guide-action').textContent = suggestion[3] + ' →';
  $('guide-action').onclick = () => task(()=>selectSkill(row));
}

function renderProject(data) {
  document.body.classList.add('scan-only');
  $('task-start').hidden=true;
  $('project-view').hidden=false;
  $('page-title').textContent='專案檢查';
  $('page-eyebrow').textContent='唯讀模式 · 不會修改檔案';
  $('project-path').textContent=data.project;
  $('project-summary').replaceChildren();
  for (const [key,title] of [['unique','技能名稱'],['copies','實體副本'],['repeated','同名技能'],['different','有差異的副本']]) {
    const el=node('div',undefined,'metric');
    el.append(node('span',title,'metric-label'),node('b',data.summary[key],'metric-value'));
    $('project-summary').append(el);
  }
  $('project-issues').replaceChildren();
  for(const item of data.issues) $('project-issues').append(node('p',item.path+' · '+item.reason,'conflict'));
  for(const item of data.aliases) $('project-issues').append(node('p',item.path+' → '+item.target+' · 共用副本','caption'));
  const draw=()=>{
    const filter=$('project-filter').value, rows=$('project-rows');
    rows.replaceChildren();
    for(const r of data.skills) {
      if(filter!=='all' && !(filter==='unknown' ? !r.upstream : r[filter])) continue;
      const item=node('details'), title=node('summary');
      title.append(node('strong',r.name),node('span',r.path,'path'),
                   node('span',r.different?'有差異':r.duplicate?'同名副本':r.upstream?'符合來源':'上游未知','badge'+(r.different?' warn':'')));
      item.append(title);
      if(!r.upstream) item.append(node('p','沒有可比較的上游版本。','caption'));
      for (const [label,changes] of [['同名副本 '+(r.compared_copy||''),r.copy_changes],['專案鎖檔',r.pinned_changes],['上游來源',r.upstream_changes]]) {
        if(changes===null) continue;
        item.append(node('p',label+' · '+(changes.length?changes.length+' 個檔案不同':'內容相同')));
        for(const c of changes) patch(item,c.file+' · '+c.change,c.diff,true);
      }
      rows.append(item);
    }
    if(!rows.childElementCount) rows.append(node('p',data.skills.length?'沒有符合的副本。':'找不到技能。已檢查 '+data.locations.join('、'),'caption'));
  };
  $('project-filter').onchange=draw; draw();
  notice('已檢查 '+data.summary.copies+' 份副本 · '+data.summary.unknown+' 份上游未知 · '+data.issues.length+' 個掃描問題',!!data.issues.length);
}

let period=7, reportVersion=0;
function resetPerformance() {
  reportVersion++;
  $('performance').replaceChildren();
  $('report-scope').textContent='等待完成掃描…';
}
function grid(headings) {
  const table=node('table',undefined,'evidence-table'), line=table.createTHead().insertRow();
  headings.forEach(name=>line.append(node('th',name)));
  table.createTBody();
  return table;
}
function addLine(table,values) {
  const line=table.tBodies[0].insertRow();
  for(const value of values) {
    const cell=line.insertCell();
    if(value instanceof Node) cell.append(value);
    else cell.textContent=value;
  }
  return line;
}
async function loadPerformance() {
  resetPerformance();
  if(!fresh || !target()) return;
  const version=reportVersion, id=target().id;
  for(const n of [7,30]) $('period-'+n).setAttribute('aria-pressed',String(period===n));
  $('report-scope').textContent='讀取本機快照…';
  try {
    const data=await api('/api/report?'+new URLSearchParams({target:id,days:period}));
    if(version!==reportVersion || id!==target()?.id) return;
    const table=grid(['技能','確認讀取','對話數','文字模擬']);
    const state={untested:'未測試',failed:'未通過',passed:'通過',stale:'版本已變',error:'報告錯誤',unsupported:'不支援',unavailable:'無快照'};
    const notes=new Set();
    for(const r of data.skills) {
      const u=r.usage,q=r.quality,ready=u.status==='ready';
      if(u.stale) notes.add('快照已超過 24 小時');
      if(u.partial) notes.add('部分紀錄缺失，讀取數為下限');
      if(u.is_fixture) notes.add('使用示範資料');
      if(ready) notes.add('快照截至 '+usageDate(u.window_end));
      const link=node('button',r.name,'skill-link');
      link.onclick=()=>{
        const row=target().skills.find(x=>x.name===r.name&&x.adoptable);
        if(!row || busy) return;
        $('show-library').click(); usageDays=period; activeFilter='all'; $('query').value='';
        task(()=>selectSkill(row));
      };
      const status=node('span',(state[q.status]||'未知')+(q.total?' '+q.passed+'/'+q.total:''),'badge');
      status.dataset.status=q.status;
      addLine(table,[link,ready?u.reads:state[u.status]||'未知',ready?u.conversations:'—',status]);
    }
    if(data.excluded) notes.add('略過 '+data.excluded+' 個連結、巢狀或無效項目');
    $('report-scope').textContent=[target().label+' · 最近 '+period+' 天',...notes].join(' ｜ ');
    $('performance').replaceChildren(data.skills.length?table:node('p','此位置尚無可評估的有效技能。'),
      node('p','讀取依 Codex 技能名稱彙總，無法歸屬單一副本。文字模擬依目前檔案核對版本。兩者都無法證明真實任務成功。','caption'));
    if(!inventory.demo && data.skills.some(r=>r.usage.status==='unavailable'||r.quality.status==='untested'))
      $('performance').append(node('p','若缺少資料，請設定 usage_report 或 quality_report，再重新掃描。此頁不會掃描對話或呼叫模型。','caption'));
  } catch(error) {
    if(version===reportVersion) $('report-scope').textContent='報表無法載入。'+error.message;
  }
}
for(const n of [7,30]) $('period-'+n).onclick=()=>{period=n;loadPerformance();};

// No upload. Keep only the fields needed for the selected measurement.
function compareRows(rows, before, after) {
  if(!before || !after || before===after) throw Error('請選擇兩個不同的方案。');
  const ids=new Set(), pairs=new Map();
  let binding;
  for(const r of rows) {
    if(r.variant!==before && r.variant!==after) continue;
    validateOutcome(r);
    const key=JSON.stringify([r.batch_id,r.task,r.fixedVariant??r.harness,r.model,r.effort,r.benchmark_sha256,r.synthetic,r.plan_id,r.skills]);
    if(binding && key!==binding) throw Error('Harness、模型、思考強度、測試版本、計畫或技能版本不一致。');
    binding=key;
    if(ids.has(r.run_id)) throw Error('執行識別碼重複。');
    ids.add(r.run_id);
    const pair=pairs.get(r.repeat)||{};
    const side=r.variant===before?'a':'b';
    if(pair[side]) throw Error('同一方案的重複次序出現兩次。');
    pair[side]=r;
    pairs.set(r.repeat,pair);
  }
  const result={base:0,candidate:0,measured:0,regressed:0,items:[]};
  for(const [repeat,{a,b}] of [...pairs].sort(([a],[b])=>a-b)) {
    if(!a || !b) throw Error('第 '+repeat+' 次缺少配對，無法比較。');
    if(a.fixedVariant && a.prompt_sha256!==b.prompt_sha256) throw Error('同一組的提示雜湊不一致。');
    const x=a.usage?.input_tokens,y=b.usage?.input_tokens;
    const valid=a.correct&&b.correct&&x!=null&&y!=null;
    const label=a.correct&&!b.correct?'退步':!a.correct&&b.correct?'改善':!a.correct?'兩者未通過':valid?'皆通過':'缺少用量';
    if(a.correct&&!b.correct) result.regressed++;
    if(valid) { result.measured++; result.base+=x; result.candidate+=y; }
    result.items.push([repeat,x,y,valid?y-x:null,label]);
  }
  if(!Number.isSafeInteger(result.base)||!Number.isSafeInteger(result.candidate)) throw Error('合計超出可安全比較的範圍。');
  return result;
}
function labGroups(rows) {
  if(!Array.isArray(rows)||!rows.length||rows.length>10000) throw Error('請選擇含 1 到 10,000 筆結果的 JSON 陣列。');
  const groups=new Map(),identifier=s=>typeof s==='string'&&s.trim()&&s.length<=256;
  const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s);
  for(const r of rows) {
    if(r?.schema!=='codex-token-lab.result.v1'||!hex(r.batch_id,32)||!hex(r.benchmark_sha256,64)||
       (r.harness!==undefined && (typeof r.harness!=='string'||!/^[a-z0-9][a-z0-9_-]{0,79}$/.test(r.harness)))||
       (r.prompt_sha256!==undefined && !hex(r.prompt_sha256,64))||
       ![r.model,r.effort,r.task,r.variant,r.run_id].every(identifier)||typeof r.synthetic!=='boolean'||
       !(r.plan_id===null||hex(r.plan_id,32))||!Array.isArray(r.skills)||(r.skills.length&&!r.plan_id)||
       r.skills.some(s=>!identifier(s?.name)||!hex(s.sha256,64))||new Set(r.skills.map(s=>s.name)).size!==r.skills.length||
       !Number.isSafeInteger(r.repeat)||r.repeat<1) throw Error('格式或版本不符，請選擇 Token Lab v1 資料。');
    const k=JSON.stringify([r.batch_id,r.task]);
    if(!groups.has(k)) groups.set(k,[]);
    const {schema,batch_id,task,model,effort,variant,repeat,synthetic,benchmark_sha256,
           run_id,plan_id,skills,correct,exit_code,usage}=r;
    groups.get(k).push({schema,batch_id,task,harness:r.harness,prompt_sha256:r.prompt_sha256,model,effort,variant,repeat,synthetic,benchmark_sha256,
                        run_id,plan_id,skills,correct,exit_code,usage});
  }
  // A paired harness batch has one independent comparison per fixed fixture variant.
  return [...groups.values()].flatMap(batch=>{
    if(!batch.every(r=>r.harness)||new Set(batch.map(r=>r.harness)).size<2) return [batch];
    const fixed=new Map();
    for(const row of batch) {
      if(!fixed.has(row.variant)) fixed.set(row.variant,[]);
      fixed.get(row.variant).push({...row,fixedVariant:row.variant,variant:row.harness});
    }
    return [...fixed.values()];
  });
}
function validateOutcome(r) {
  const value=r.usage?.input_tokens;
  if(r.exit_code!==0||typeof r.correct!=='boolean') throw Error('包含失敗或未確認的執行，無法計算。');
  if((r.usage!==undefined && (!r.usage||typeof r.usage!=='object'||Array.isArray(r.usage)))||
    (value!=null&&(!Number.isSafeInteger(value)||value<0))) throw Error('輸入 Token 數值無效。');
}
let groups=[],labVersion=0,example=false;
const numberText=n=>n==null?'—':n.toLocaleString('en-US');
function showComparison() {
  const panel=$('lab-result'); panel.replaceChildren();
  $('save-comparison').hidden=true;
  $('save-comparison').onclick=null;
  try {
    const rows=groups[Number($('batch').value)];
    const a=$('before').value,b=$('after').value;
    const sample=rows.find(r=>r.variant===a);
    const result=compareRows(rows,a,b);
    const {base,candidate,measured,regressed,items}=result;
    const summary=node('div',undefined,'comparison-header');
    const delta=candidate-base;
    summary.append(node('strong',base?(delta>0?'增加 ':delta<0?'減少 ':'持平 ')+(Math.abs(delta/base)*100).toFixed(2)+'%':'無法計算比例'),
      node('span',measured+' / '+items.length+' 組可計量 · '+regressed+' 組正確性退步'));
    if(delta>0||regressed) summary.classList.add('regression');
    const source=example?'公開實測 · 非本機使用量':sample.synthetic?'合成示範 · 不代表實際用量':'匯入紀錄 · 依檔案自述';
    panel.append(node('p',source+' ｜ '+(sample.fixedVariant?'Harness · '+sample.fixedVariant+' · ':sample.harness?sample.harness+' · ':'')+sample.model+' · '+sample.effort,'provenance'),summary);
    if(example==='pi') {
      const outcomes=[a,b].map(name=>{
        const runs=rows.filter(r=>r.variant===name);
        const total=runs.reduce((n,r)=>n+r.usage.input_tokens+r.usage.output_tokens,0);
        return name+' 通過 '+runs.filter(r=>r.correct).length+'/'+runs.length+' · 總計 '+numberText(total)+' Token';
      });
      panel.append(node('p',outcomes.join(' ｜ '),'caption'),
        node('p','上方百分比只比較輸入，總計含輸出。Pi 關閉工具與自動探索。兩邊的啟動內容不同，這次只測同一份文字審查。','caption'));
    }
    if(measured) {
      for(const [label,value] of [[a,base],[b,candidate]]) {
        const bar=node('div',undefined,'bar-line'),gauge=node('meter');
        gauge.max=Math.max(base,candidate,1); gauge.value=value; gauge.setAttribute('aria-label',label+' 輸入 Token');
        bar.append(node('span',label),gauge,node('b',numberText(value)));
        panel.append(bar);
      }
    }
    const table=grid(['次序','基準','候選','差額','正確性']);
    for(const [repeat,x,y,change,label] of items) {
      const line=addLine(table,[repeat,numberText(x),numberText(y),(change>0?'+':'')+numberText(change),label]);
      if(change>0 || label==='退步') line.className='regression';
    }
    panel.append(table,node('p','總量只計入兩邊皆通過且用量完整的配對。差額為候選減基準；輸入含快取，不等同費用。','caption'));
    $('save-comparison').hidden=false;
    $('save-comparison').onclick=()=>{
      const summary={
        schema:'skillctl.comparison.v1', source:example?'published-example':'local-file',
        synthetic:sample.synthetic, batch_id:sample.batch_id, task:sample.task,
        harness:sample.fixedVariant?undefined:sample.harness, harness_variant:sample.fixedVariant,
        model:sample.model, effort:sample.effort, benchmark_sha256:sample.benchmark_sha256,
        baseline:a,candidate:b,comparable_pairs:measured,regressions:regressed,
        input_change_percent:base?Number((delta/base*100).toFixed(2)):null,
        repeats:items.map(([repeat,baseline_input,candidate_input,input_delta,outcome])=>
          ({repeat,baseline_input:baseline_input??null,candidate_input:candidate_input??null,input_delta,outcome}))
      };
      const url=URL.createObjectURL(new Blob([JSON.stringify(summary,null,2)],{type:'application/json'}));
      const download=node('a'); download.href=url; download.download='skillctl-comparison.json';
      download.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    if(example) {
      const link=node('a','檢視公開案例與限制 ↗');
      link.href=example==='pi'
        ? 'https://github.com/anan1999/codex-token-lab/tree/main/cases/pi-codex-review'
        : 'https://github.com/anan1999/codex-token-lab/blob/06df5006b1663e9007fac53acf43c403cf757a70/cases/skillctl-review/README.md';
      link.target='_blank';link.rel='noreferrer noopener';panel.append(link);
    }
  } catch(error) { panel.append(node('p',error.message,'conflict')); }
}
function chooseVariants() {
  const names=[...new Set(groups[Number($('batch').value)].map(r=>r.variant))];
  if(example==='pi') names.sort();
  for(const key of ['before','after']) $(key).replaceChildren(...names.map(name=>new Option(name,name)));
  $('after').selectedIndex=names.length>1?1:0;
  showComparison();
}
function resetLab() {
  labVersion++; groups=[]; example=false;
  $('save-comparison').hidden=true; $('save-comparison').onclick=null;
  $('lab-result').replaceChildren();
  for(const k of ['before','after','batch']) $(k).replaceChildren();
  $('lab-selects').hidden=$('forget-lab').hidden=true;
  $('lab-status').textContent='尚未選取實驗資料。';
  $('lab-file').value='';
}
function loadRows(rows,isExample) {
  groups=labGroups(rows);
  example=isExample;
  $('lab-status').textContent=(example?'公開案例 · skillctl 更新審查':'本機檔案')+' · '+rows.length+' 筆紀錄';
  $('batch').replaceChildren(...groups.map(([r],i)=>new Option(r.task+' · '+(r.fixedVariant?'Harness / '+r.fixedVariant+' · ':'')+r.batch_id.slice(0,10),String(i))));
  $('lab-selects').hidden=$('forget-lab').hidden=false;
  chooseVariants();
}
$('lab-file').onchange=async event=>{
  const file=event.target.files[0];
  if(!file) return;
  resetLab();const version=labVersion;
  try {
    if(file.size>4*1024*1024) throw Error('檔案超過 4 MiB。');
    const rows=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));
    if(version===labVersion) loadRows(rows,false);
  } catch(error) {
    if(version===labVersion) $('lab-status').textContent=error instanceof SyntaxError?'無效的 JSON 檔案。':error.message;
  }
};
$('batch').onchange=chooseVariants;
$('before').onchange=$('after').onchange=showComparison;
$('forget-lab').onclick=resetLab;
$('load-pi').onclick=async()=>{
  resetLab();
  const version=labVersion;
  $('lab-status').textContent='正在讀取內附案例…';
  try {
    const response=await fetch('/pi-review.json');
    if(!response.ok) throw Error();
    const rows=await response.json();
    if(version===labVersion) loadRows(rows,'pi');
  } catch {
    if(version===labVersion) $('lab-status').textContent='無法載入內附案例，請檢查安裝版本。';
  }
};
$('load-example').onclick=()=>{
  resetLab();
  // Public skillctl review, Token Lab commit 06df500. Input counts only.
  const counts={snapshots:[29196,29194,29194],inspect:[18385,18383,18383],'git-diff':[18399,18395,18399]};
  loadRows(Object.entries(counts).flatMap(([variant,values])=>values.map((input_tokens,i)=>({
    schema:'codex-token-lab.result.v1',batch_id:'c3e89b133e9042b2bece48faa14be7cd',
    benchmark_sha256:'0ed3bf61f191aec2c19b245c7abfa327e3d2fa7fa8e91efd6ed9132a40005ab7',
    task:'skillctl-review',variant,repeat:i+1,model:'gpt-6-luna',effort:'low',
    run_id:variant+'-'+i,plan_id:null,skills:[],exit_code:0,correct:true,synthetic:false,usage:{input_tokens}
  }))),true);
};
