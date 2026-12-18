// Real UI tests with disposable skills. No external navigation, API keys or model calls.
const { chromium } = require(process.env.SKILLCTL_PLAYWRIGHT || 'playwright');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');

const setup = String.raw`
from pathlib import Path
import json, tempfile, sys, threading
from dashboard_demo import build_demo
from quality_demo import create_fixture
from skill_dashboard import make_server
from skill_overview import ProjectView
with tempfile.TemporaryDirectory(prefix='skillctl-ui-') as directory:
    root = Path(directory)
    for parent, text in [('skills', 'old'), ('.agents/skills', 'new')]:
        folder = root/'project'/parent/'review'
        folder.mkdir(parents=True)
        (folder/'SKILL.md').write_text(text+'\n<script>bad()</script>')
    apps = [ProjectView(root/'project', None), create_fixture(root/'quality'), build_demo(root/'demo')]
    servers = [make_server(app) for app in apps]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print(json.dumps(['http://127.0.0.1:'+str(s.server_port) for s in servers]), flush=True)
    sys.stdin.readline()
    for server in servers:
        server.shutdown()
        server.server_close()
`;

(async()=>{
  const server=spawn(process.env.SKILLCTL_PYTHON||'python',['-B','-X','utf8','-u','-c',setup],{windowsHide:true,stdio:['pipe','pipe','inherit']});
  let browser;
  try {
    const [project,quality,demo]=await new Promise((resolve,reject)=>{
      let buf='';
      const timer=setTimeout(()=>reject(Error('Server startup timed out')),25000);
      server.stdout.on('data',chunk=>{
        buf+=chunk;
        if(buf.includes('\n')) {clearTimeout(timer);resolve(JSON.parse(buf));}
      });
      server.on('exit',code=>{clearTimeout(timer);reject(Error('Server exited '+code));});
    });
    browser=await chromium.launch({channel:'chrome',headless:true});
    const page=await browser.newPage({viewport:{width:1360,height:960}});
    const errors=[],posts=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('request',r=>{if(r.method()!=='GET')posts.push(r.url());});
    const ready=()=>page.waitForFunction(()=>!document.querySelector('#refresh').disabled);
    const visit=async url=>{await page.goto(url);await ready();};
    const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const artifacts=path.resolve('.demo/dashboard-ui');
    fs.mkdirSync(artifacts,{recursive:true});
    const shot=name=>page.screenshot({path:path.join(artifacts,name+'.png'),fullPage:true});
    await visit(project);
    const feedback=page.locator('#feedback-dialog');
    const outbound=[];
    page.on('request',request=>{if(!request.url().startsWith('http://127.0.0.1:'))outbound.push(request.url());});
    await page.click('#feedback-open');
    assert(await feedback.isVisible());
    const env=await page.inputValue('#feedback-info');
    assert.match(env,/^skillctl: \d+\.\d+\.\d+ \| OS: (Windows|macOS|Linux) \| Python: \d+\.\d+ \| Git: on PATH$/);
    const urls=await feedback.locator('a[rel~="noreferrer"]').evaluateAll(links=>links.map(a=>a.href));
    assert.deepEqual(urls,['01-trial','02-bug','03-idea'].map(name=>'https://github.com/anan1999/skillctl/issues/new?template='+name+'.yml'));
    await page.setViewportSize({width:375,height:812});
    assert(await feedback.evaluate(d=>d.scrollWidth<=d.clientWidth));
    await page.click('#feedback-copy');
    await page.waitForFunction(()=>document.querySelector('#feedback-status').textContent);
    await page.keyboard.press('Escape');
    assert(await feedback.isHidden());
    assert.deepEqual(outbound,[]);
    await page.setViewportSize({width:1360,height:960});
    assert.equal(await page.locator('#project-rows>details').count(),2);
    await page.selectOption('#project-filter','different');
    assert.equal(await page.locator('#project-rows>details').count(),1);
    await page.locator('#project-rows>details>summary').first().click();
    assert.match(await page.innerText('#project-rows'),/SKILL.md/);
    assert.equal(await page.locator('#project-rows script').count(),0);
    assert(await page.locator('#apply').isHidden());
    await page.setViewportSize({width:375,height:812});await fit();
    await page.setViewportSize({width:1360,height:960});
    await visit(quality+'/#reports');
    const row=page.locator('#performance tr').filter({hasText:'failure-triage'});
    await row.waitFor();
    assert.equal(await row.locator('td').nth(1).innerText(),'3');
    await page.click('#period-30');
    await page.waitForFunction(()=>document.querySelector('#report-scope').textContent.includes('30 天'));
    assert.equal(await row.locator('td').nth(1).innerText(),'8');
    assert.match(await page.innerText('#report-scope'),/示範/);
    await page.click('#load-example');
    assert.match(await page.innerText('#lab-result'),/37.03%/);
    const download=page.waitForEvent('download');
    await page.click('#save-comparison');
    const summary=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
    assert.equal(summary.input_change_percent,-37.03);
    assert.equal(summary.source,'published-example');
    assert.equal(summary.repeats.length,3);
    await page.setViewportSize({width:1260,height:1300});
    await page.locator('#reports').evaluate(el=>{el.scrollTop=0;});
    await shot('workspace-report');
    await page.selectOption('#before','git-diff');
    assert.match(await page.innerText('#lab-result'),/0.08%/);
    await page.setViewportSize({width:390,height:844});await fit();await shot('workspace-mobile');
    await page.click('#load-pi');
    await page.waitForFunction(()=>document.querySelector('#lab-result').textContent.includes('91.63%'));
    await fit();
    assert.match(await page.innerText('#lab-result'),/pi 通過 2\/2 · 總計 2,935/);
    await page.selectOption('#batch','1');
    assert.equal(await page.inputValue('#before'),'codex');
    assert.match(await page.innerText('#lab-result'),/91.57%/);
    await page.selectOption('#batch','2');
    assert.match(await page.innerText('#lab-result'),/55.80%/);
    assert.match(await page.innerText('#lab-result'),/關閉工具/);
    const fixture=['base','new'].flatMap(variant=>[1,2].map(repeat=>({
      schema:'codex-token-lab.result.v1',task:'<img src=x>',variant,repeat,
      model:'fixture',effort:'low',batch_id:'a'.repeat(32),plan_id:null,skills:[],
      benchmark_sha256:'b'.repeat(64),synthetic:true,run_id:variant+repeat,
      correct:true,exit_code:0,usage:{input_tokens:variant==='new'?80:100}
    })));
    const upload=async rows=>{
      await page.setInputFiles('#lab-file',{name:'run.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(rows))});
      await page.waitForFunction(()=>document.querySelector('#lab-result').textContent.length>0);
      return page.innerText('#lab-result');
    };
    assert.match(await upload(fixture),/20.00%/);
    assert.match(await page.innerText('#lab-result'),/合成示範/);
    assert.equal(await page.locator('#reports img').count(),0);
    const edit=fields=>fixture.map((r,i)=>i===3?{...r,...fields}:r);
    assert.match(await upload(edit({model:'different'})),/不一致/);
    assert.match(await upload(edit({harness:'unbound'})),/不一致/);
    const paired=fixture.map(r=>({...r,harness:r.variant,variant:'fixed'}));
    assert.match(await upload(paired),/20.00%/);
    assert.match(await page.innerText('#lab-result'),/Harness · fixed/);
    assert.equal(await page.inputValue('#before'),'base');
    assert.equal(await page.inputValue('#after'),'new');
    assert.match(await upload(paired.map((r,i)=>i? r:{...r,prompt_sha256:'c'.repeat(64)})),/提示雜湊不一致/);
    assert.match(await upload(edit({exit_code:124,correct:null})),/未確認/);
    assert(await page.locator('#save-comparison').isHidden());
    assert.match(await upload(edit({usage:{input_tokens:-1}})),/無效/);
    assert.match(await upload(edit({correct:false})),/1 組正確性退步/);
    assert.match(await upload(edit({usage:{}})),/1 \/ 2 組可計量/);
    assert.match(await upload(fixture.slice(0,3)),/缺少配對/);
    assert.match(await upload([...fixture,fixture[0]]),/重複/);
    await page.click('#forget-lab');
    assert.equal(await page.innerText('#lab-result'),'');
    assert.deepEqual(posts,[]);
    await page.setViewportSize({width:1280,height:864});
    await visit(demo+'/#library');
    await page.click('#feedback-open');
    await page.click('#feedback-close');
    assert(await feedback.isHidden());
    await shot('workspace-library');
    await page.locator('#metrics button').first().click();
    assert.equal(await page.locator('#rows tr').count(),4);
    await page.locator('#metrics button').first().click();
    await page.click('#guide-action');await ready();
    assert.equal(await page.innerText('#skill-name'),'merge-demo');
    await page.click('#merge');await ready();
    assert.equal(await page.locator('#selected').getAttribute('data-step'),'2');
    await page.click('#apply');await ready();
    assert.match(await page.innerText('#completion'),/已套用/);
    await page.click('#rollback');await ready();
    await page.click('#apply');await ready();
    assert.match(await page.innerText('#completion'),/已復原/);
    assert.deepEqual(errors,[]);
    console.log('PASS: read-only project, scope, import, pairing, mobile, merge and restore');
  } finally {
    if(browser) await browser.close();
    if(server.exitCode===null) {
      const stopped=once(server,'exit');
      server.stdin.end('\n');
      await stopped;
    }
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
