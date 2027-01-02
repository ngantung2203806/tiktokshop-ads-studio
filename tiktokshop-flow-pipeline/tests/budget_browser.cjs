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
const dir=fs.mkdtempSync(join(os.tmpdir(),'studio-budget-'));
const server=spawn(process.env.PYTHON||'python',['-u',join(root,'scripts','dashboard.py'),
  '--no-open','--budget','--data',join(dir,'data'),'--downloads',dir],{windowsHide:true});
server.stderr.pipe(process.stderr);
let browser;
(async()=>{
  const url=await Promise.race([once(server.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(server,'exit').then(()=>{throw Error('Server exited');})]);
  assert.ok(url.endsWith('#budget'));
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined});
  const page=await browser.newPage({viewport:{width:1440,height:960}});
  const errors=[],external=[];
  page.on('pageerror',e=>{errors.push(String(e));console.error(e.message);});
  page.on('dialog',d=>d.accept());
  page.setDefaultTimeout(12000);
  await page.route('**/*',r=>{
    if(new URL(r.request().url()).origin===new URL(url).origin)return r.continue();
    external.push(r.request().url());
    return r.abort();
  });
  const shot=async name=>{
    if(process.env.QA_SHOTS)await page.screenshot({path:join(process.env.QA_SHOTS,name+'.png'),fullPage:true});
  };
  const click=op=>page.click('[data-action='+op+']');
  const data=()=>page.evaluate(()=>fetch('/api/budget').then(r=>r.json()));
  const closed=()=>page.waitForSelector('dialog',{state:'hidden'});
  const limits=async (day,month)=>{
    await click('creditLimits');
    await page.fill('#limitsForm [name=daily]',day);
    await page.fill('#limitsForm [name=monthly]',month);
    await page.click('#limitsForm button');
    await closed();
  };
  const settle=async value=>{
    await click('creditSettle');
    await page.fill('#entryForm [name=actual]',value);
    await page.click('#entryForm [type=submit]');
    await closed();
  };
  await page.goto(url);
  await limits('25','100');
  await click('creditManual');
  await page.fill('#entryForm [name=actual]','10');
  await page.click('#entryForm [type=submit]');
  await closed();
  assert.equal((await data()).daily.left,15);
  await page.click('nav a[href="#quick"]');
  await page.click('#quickForm button:enabled');
  await page.waitForSelector('#quickSession');
  const bridge=op=>page.evaluate(op=>fetch('/api/quick/bridge',{
    method:'POST',headers:{'X-Flow':'studio'},body:JSON.stringify({op,quote:8,id:document.querySelector('#quickSession').dataset.job})
  }).then(r=>r.json()),op);
  await bridge('claim');
  assert.ok((await bridge('filled')).ok);
  let book=await data();
  assert.equal(book.daily.held,10);
  assert.equal(book.daily.alert,'near');
  assert.equal(book.entries[0].quote,8);
  assert.equal(book.entries[0].actual,null);
  await click('quickUpload');
  await page.setInputFiles('#quickUpload input[type=file]',input);
  await page.click('#quickUpload button');
  await page.waitForSelector('.qResults',{timeout:180000});
  if(process.env.QA_SHOTS){
    const result=(await data()).entries[0].video;
    fs.copyFileSync(join(dir,'data','media',result+'.mp4'),join(process.env.QA_SHOTS,'budget-export.mp4'));
  }
  await settle('8');
  book=await data();
  assert.equal(book.daily.spent,18);
  assert.equal(book.average,8);
  assert.equal(book.daily.held,0);
  await click('nextQuick');
  await page.waitForSelector('#qPlan .qSummary');
  assert.ok(await page.isDisabled('#quickForm button'));
  console.log('PASS limits, handoff, quote, local export, settlement and cost per confirmed video');
  await page.click('nav a[href="#budget"]');
  await limits('35','100');
  await page.click('nav a[href="#queue"]');
  await page.click('#queueForm [type=submit]');
  await click('queueStart');
  await page.waitForSelector('#quickSession');
  assert.equal((await data()).entries.length,3);
  await page.locator('#creditBar [data-action=productionToggle]').click();
  await page.waitForSelector('[data-action=nextQuick]');
  assert.equal((await data()).paused,true);
  await page.reload();
  await page.waitForSelector('[data-action=productionToggle][data-id=resume]');
  await page.click('nav a[href="#budget"]');
  await page.waitForSelector('.creditPrompt');
  await page.click('.creditHead [data-action=productionToggle]');
  await page.waitForSelector('[data-action=productionToggle][data-id=pause]');
  await page.waitForSelector('#toast',{state:'hidden'});
  for(const width of [1440,1180,1024,820,540,390,320]){
    await page.setViewportSize({width,height:980});
    if(width===1440||width===390)await shot('budget-'+width);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
  }
  await page.setViewportSize({width:1440,height:960});
  await click('creditPending');
  assert.equal(await page.locator('.creditRow').count(),1);
  await click('creditSettle');
  await click('creditZero');
  await closed();
  assert.equal((await data()).monthly.held,0);
  assert.equal((await data()).monthly.spent,18);
  await limits('0','');
  await page.click('nav a[href="#queue"]');
  await page.waitForSelector('#queueControls a[href="#budget"]');
  assert.equal(await page.locator('[data-action=queueStart]').count(),0);
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log('PASS duplicate confirmation, pause, reopen, zero charge, no external calls and 7 viewport widths');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server.exitCode===null){server.kill();await once(server,'exit');}
  if(resolve(dir).startsWith(join(resolve(os.tmpdir()),'studio-budget-')))
    fs.rmSync(dir,{recursive:true,force:true});
});
