// Optional Chromium integration run. Uses a temporary store and rejects non-local requests.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const {resolve,join}=require('node:path');
const fs=require('node:fs');
const os=require('node:os');

const root=resolve(__dirname,'..'),input=process.env.QUICK_TEST_MP4;
if(!input||!fs.existsSync(input))throw Error('Set QUICK_TEST_MP4 to a local 360 × 640, 10s MP4.');
const dir=fs.mkdtempSync(join(os.tmpdir(),'studio-queue-'));
const server=spawn(process.env.PYTHON||'python',['-u',join(root,'scripts','dashboard.py'),
  '--no-open','--queue','--data',join(dir,'data'),'--downloads',dir],{windowsHide:true});
server.stderr.pipe(process.stderr);
let browser;
(async()=>{
  const url=await Promise.race([once(server.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(server,'exit').then(()=>{throw Error('Server exited');})]);
  assert.ok(url.endsWith('#queue'));
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined});
  const page=await browser.newPage({viewport:{width:1440,height:960}});
  const errors=[],external=[];
  page.on('pageerror',e=>{errors.push(String(e));console.error(e.message);});
  page.on('dialog',d=>d.accept());
  await page.route('**/*',r=>{
    if(new URL(r.request().url()).origin===new URL(url).origin)return r.continue();
    external.push(r.request().url());
    return r.abort();
  });
  const shot=async name=>{
    if(process.env.QA_SHOTS)await page.screenshot({path:join(process.env.QA_SHOTS,name+'.png'),fullPage:true});
  };
  const click=op=>page.click('[data-action='+op+']');
  const rows=page.locator('.queueRow');
  const count=async n=>page.waitForFunction(n=>document.querySelectorAll('.queueRow').length===n,n);
  const data=()=>page.evaluate(()=>fetch('/api/queue').then(r=>r.json()));
  await page.goto(url);
  await page.waitForSelector('#queueForm');
  assert.match(await page.innerText('#queueCost'),/5 video mới · ~50 credit/);
  await page.check('#queueAll');
  assert.match(await page.innerText('#queueCost'),/15 video mới · ~150 credit/);
  await page.uncheck('#queueAll');
  await page.check('[name=codes][value=S05]');
  if(process.env.FLOW_TEST_VOICE)await page.selectOption('[name=speaker]','0');
  await page.click('#queueForm [type=submit]');
  await count(5);
  assert.ok(await page.isDisabled('#queueForm [type=submit]'));
  await click('queueStart');
  await page.waitForSelector('#quickSession');
  await click('cancelQuick');
  await page.getByText('Đã dừng theo dõi',{exact:true}).waitFor();
  await page.click('#quickSession a[href="#queue"]');
  await page.waitForSelector('.queueRow[data-state=review]');
  await rows.first().locator('[data-action=queueInfo]').click();
  await click('queueRetry');
  await page.waitForSelector('dialog',{state:'hidden'});
  await page.waitForSelector('.queueRow[data-state=ready]');
  await page.reload();
  await count(5);
  await click('queueUpload');
  const file=(name,buffer)=>({name,mimeType:'video/mp4',buffer});
  await page.setInputFiles('#queueInput',[file('S05-A.mp4',fs.readFileSync(input)),
    file('clip.mp4',Buffer.from('unknown'))]);
  assert.equal(await page.locator('#queuePreview :checked').count(),1);
  assert.equal(await page.locator('#queuePreview :disabled').count(),1);
  await page.click('#queueIntake [type=submit]');
  await page.waitForSelector('[data-action=queueRun]');
  assert.equal((await data()).estimated,40);
  console.log('PASS selections, draft handoff, cancel, restart protection and exact MP4 pairing');
  await click('queueRun');
  await page.waitForFunction(()=>document.querySelector('.queueRow:is([data-state=failed],[data-state=done])'),
    null,{timeout:240000});
  const item=(await data()).rows[0];
  assert.equal(item.state,'done',item.error);
  const id=process.env.FLOW_TEST_VOICE?item.outputs.voice:item.outputs.ending;
  assert.ok(id&&item.outputs.full&&item.outputs.original);
  assert.ok(!fs.existsSync(join(dir,'data','queue-'+item.id+'.mp4')));
  const filePath=join(dir,'data','media',id+'.mp4');
  if(process.env.QA_SHOTS)fs.copyFileSync(filePath,join(process.env.QA_SHOTS,'queue-export.mp4'));
  const meta=await page.evaluate(id=>fetch('/api/state').then(r=>r.json()).then(s=>s.records.find(v=>v.id===id)),id);
  assert.equal(meta.width,1080);
  assert.equal(meta.height,1920);
  assert.ok(Math.abs(meta.duration_sec-15)<.15);
  await page.waitForTimeout(500);
  for(const width of [1440,1192,1060,860,820,390,320]){
    await page.setViewportSize({width,height:960});
    if([1440,390].includes(width))await shot('queue-'+width);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
  }
  await page.setViewportSize({width:1440,height:960});
  await page.selectOption('#queueFilter','done');
  await count(1);
  const dl=page.waitForEvent('download');
  await page.click('.queueRow a[href^="/api/video/"]');
  assert.equal(fs.statSync(await(await dl).path()).size,fs.statSync(filePath).size);
  await page.selectOption('#queueFilter','');
  await count(5);
  console.log('PASS local MP4 to 1080p 15s, library download, filters and seven viewport widths');
  const albums=join(dir,'products');
  for(let i=1;i<=10;i++){
    const album=join(albums,'Áo khoác mẫu '+i);
    fs.mkdirSync(album,{recursive:true});
    fs.copyFileSync(join(root,'..','tiktokshop-google-flow','S05','01_images','S05-SP01-Chinh-dien.png'),
      join(album,'01.png'));
  }
  await click('queueFolder');
  await page.setInputFiles('#queueInput',albums);
  await page.waitForFunction(()=>document.querySelectorAll('#queuePreview :checked').length===10);
  await page.click('#queueIntake [type=submit]');
  await page.waitForSelector('dialog',{state:'hidden',timeout:180000});
  assert.match(await page.innerText('#queueCost'),/50 video mới · ~500 credit/);
  await page.click('#queueForm [type=submit]');
  await count(55);
  const list=await data();
  assert.equal(list.estimated,540);
  assert.equal(new Set(list.rows.map(r=>r.code+'-'+r.variant)).size,55);
  await page.fill('#queueSearch','P001');
  await count(5);
  await rows.first().locator('[data-action=queueInfo]').click();
  await click('queueFirst');
  await page.waitForFunction(()=>document.querySelector('[data-action=queueStart]').innerText.includes('P001-A'));
  await page.click('nav a[href="#script"]');
  await click('queueScript');
  await page.waitForSelector('#queueForm');
  assert.equal(await page.locator('[name=variants]:checked').count(),1);
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log('PASS 10 product folders → 50 unique scripts, 500 estimated credits, priority and script shortcut');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server.exitCode===null){server.kill();await once(server,'exit');}
  if(resolve(dir).startsWith(join(resolve(os.tmpdir()),'studio-queue-')))
    fs.rmSync(dir,{recursive:true,force:true});
});
