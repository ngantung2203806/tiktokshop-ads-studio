// Optional integration test. No live Flow or external requests. Requires local Piper and a 10s MP4.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const {resolve,join}=require('node:path');
const fs=require('node:fs');
const os=require('node:os');

const base=resolve(__dirname,'..'),input=process.env.TEST_VOICE_MP4;
if(!input||!fs.existsSync(input))throw Error('Set TEST_VOICE_MP4 to a local portrait 10s MP4.');
const temp=fs.mkdtempSync(join(os.tmpdir(),'studio-voice-'));
const server=spawn(process.env.PYTHON||'python',['-u',join(base,'scripts','dashboard.py'),
  '--no-open','--voice','--data',join(temp,'data'),'--downloads',temp],{windowsHide:true});
server.stderr.pipe(process.stderr);
let browser;
(async()=>{
  const url=await Promise.race([once(server.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(server,'exit').then(()=>{throw Error('Server exited');})]);
  assert.ok(url.endsWith('#voice'));
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined});
  const page=await browser.newPage({viewport:{width:1440,height:960}});
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',r=>new URL(r.request().url()).origin===new URL(url).origin?r.continue():r.abort());
  const shot=async name=>{
    if(process.env.QA_SHOTS)await page.screenshot({path:join(process.env.QA_SHOTS,name+'.png'),fullPage:true});
  };
  const noOverflow=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.goto(url);
  await page.waitForSelector('#voicePreview:enabled');
  if(process.env.FLOW_TEST_AUTO_REVIEW){
    await page.click('nav a[href="#quality"]');
    await page.check('#autoQuality');
    await page.waitForSelector('#autoQuality:enabled');
    await page.click('nav a[href="#voice"]');
    await page.waitForSelector('#voicePreview:enabled');
  }
  assert.equal(await page.locator('#voiceSpeaker option').count(),5);
  await page.selectOption('#voiceVariant','D');
  await page.getByText(/Bản D giữ tiếng ASMR/).waitFor();
  assert.ok(await page.isDisabled('#voicePreview'));
  await page.click('nav a[href="#script"]');
  await page.selectOption('#variant','A');
  await page.click('[data-action=writer][data-id=A]');
  const hook='Bạn thấy ánh kim trên vai áo chưa?';
  await page.fill('#writerLine0',hook);
  await page.click('#writerForm [type=submit]');
  await page.locator('#detail .scene').filter({hasText:hook}).waitFor();
  await page.click('[data-action=voiceScript]');
  await page.locator('.voiceScene').filter({hasText:hook}).waitFor();
  assert.ok(await page.isDisabled('#voiceExport'));
  await page.selectOption('#voiceSpeaker','2');
  await page.selectOption('#voiceSpeed','normal');
  const call=async (action,btn)=>{
    const waiting=page.waitForResponse(r=>r.url().endsWith('/api/voice/'+action),{timeout:250000});
    await page.click(btn);
    const response=await waiting, result=await response.json();
    assert.equal(response.status(),200,result.error);
    return result;
  };
  const first=await call('preview','#voicePreview');
  assert.equal(first.cues[0].text,hook);
  await page.waitForFunction(()=>Number.isFinite(document.querySelector('audio').duration));
  assert.equal(await page.evaluate(()=>document.querySelector('audio').duration),15);
  await page.evaluate(()=>document.querySelector('audio').pause());
  await page.waitForSelector('#voiceUpload:enabled');
  await page.setInputFiles('#voiceFile',input);
  await page.waitForSelector('#voiceExport:enabled');
  assert.match(await page.innerText('#voiceNote'),/5 giây/);
  console.log('PASS script handoff, ASMR, local player, MP4 import');
  const result=await call('render','#voiceExport');
  assert.equal(first.key,result.key);
  await page.waitForSelector('#voiceOutput a');
  assert.equal(await page.getAttribute('#voiceOutput [data-action=checkVideo]','data-id'),result.video);
  if(process.env.FLOW_TEST_AUTO_REVIEW){
    await page.waitForFunction(async id=>{
      const q=await (await fetch('/api/quality?video='+id)).json();
      return q.report?.samples===80&&q.report.decision===''&&q.ending&&q.variant==='A';
    },result.video,{timeout:90000,polling:900});
    console.log('PASS automatic local review of 15s voice export without auto-approval');
  }
  if(process.env.QA_SHOTS)fs.copyFileSync(join(temp,'data','media',result.video+'.mp4'),
    join(process.env.QA_SHOTS,'voice-export.mp4'));
  await page.waitForFunction(()=>document.querySelector('video').readyState>=1);
  await page.evaluate(async()=>{
    const video=document.querySelector('video');
    video.pause();
    await new Promise(ok=>{video.onseeked=ok;video.currentTime=4.7;});
  });
  await page.waitForSelector('.voiceScene.reading');
  await page.waitForFunction(()=>document.querySelector('video').readyState>=3);
  for(const width of [1440,1024,820,390,320]){
    await page.setViewportSize({width,height:960});
    await noOverflow();
    if([1440,390].includes(width))await shot('voice-'+width);
  }
  const download=page.waitForEvent('download');
  await page.click('#voiceFiles a[href*="ext=srt"]');
  assert.ok(fs.readFileSync(await(await download).path(),'utf8').includes(hook));
  await page.setViewportSize({width:1440,height:960});
  await page.selectOption('#voiceSpeed','brisk');
  assert.equal(await page.locator('#voiceFiles a').count(),0);
  await page.click('nav a[href="#library"]');
  await page.waitForSelector('[data-action=voiceVideo]');
  assert.equal(await page.locator('#results a[href*="ext=wav"]').count(),1);
  assert.equal(await page.locator('#results [data-action=voiceVideo]').count(),1);
  await page.click('[data-action=voiceVideo]');
  await page.waitForSelector('#voiceExport:enabled');
  assert.deepEqual(errors,[]);
  console.log('PASS exact take, render, seeking, SRT, local library and responsive layout');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server.exitCode===null){server.kill();await once(server,'exit');}
  if(resolve(temp).startsWith(join(resolve(os.tmpdir()),'studio-voice-')))
    fs.rmSync(temp,{recursive:true,force:true});
});
