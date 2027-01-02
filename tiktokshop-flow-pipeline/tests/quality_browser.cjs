// Optional Chromium integration run. Uses a temporary store and rejects non-local requests.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const {resolve,join}=require('node:path');
const fs=require('node:fs');
const os=require('node:os');

const root=resolve(__dirname,'..'),input=process.env.TEST_QUALITY_MP4;
if(!input||!fs.existsSync(input))throw Error('Set TEST_QUALITY_MP4 to a local S05-A portrait 15s MP4 with a 5s photo ending.');
const dir=fs.mkdtempSync(join(os.tmpdir(),'studio-quality-'));
const server=spawn(process.env.PYTHON||'python',['-u',join(root,'scripts','dashboard.py'),
  '--no-open','--quality','--data',join(dir,'data'),'--downloads',dir],{windowsHide:true});
server.stderr.pipe(process.stderr);
let browser;
(async()=>{
  const url=await Promise.race([once(server.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(server,'exit').then(()=>{throw Error('Server exited');})]);
  assert.ok(url.endsWith('#quality'));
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
  await page.goto(url);
  await page.waitForSelector('#autoQuality:enabled');
  assert.equal(await page.isChecked('#autoQuality'),false);
  await page.check('#autoQuality');
  await page.waitForSelector('#autoQuality:enabled');
  await click('importQuality');
  await page.selectOption('#upload [name=code]','S05');
  await page.fill('#upload [name=title]','S05-A · Áo đen · Giọng và phụ đề');
  await page.setInputFiles('#upload [name=clip]',input);
  await page.click('#upload button.primary');
  await page.waitForSelector('#qualityEnding:enabled');
  assert.equal(await page.inputValue('#qualityVariant'),'A');
  assert.equal(await page.isChecked('#qualityEnding'),false);
  await page.check('#qualityEnding');
  await page.waitForSelector('#qualityEnding:enabled');
  await click('scanQuality');
  await page.waitForSelector('.qualityDecision',{timeout:90000});
  assert.equal(await page.locator('.qualityCheck').count(),6);
  assert.equal(await page.locator('.qualityTimeline button').count(),10);
  assert.equal(await page.locator('.qualityPhotos img').count(),2);
  await page.waitForFunction(()=>[...document.querySelectorAll('#qualityBody img')].every(img=>img.naturalWidth>0));
  assert.match(await page.innerText('#qualityReport'),/80 khung/);
  assert.match(await page.innerText('#qualityReport'),/CLIP ·/);
  assert.match(await page.innerText('#qualityReport'),/YuNet ·/);
  await page.selectOption('#qualitySpeed','.5');
  await page.locator('.qualityTimeline button').nth(5).click();
  await page.waitForFunction(()=>document.querySelector('video').currentTime>5&&!document.querySelector('video').seeking);
  assert.equal(await page.evaluate(()=>document.querySelector('video').playbackRate),.5);
  await click('qualityPhoto');
  await page.waitForSelector('dialog img');
  await page.click('dialog [data-action=close]');
  const decide=async (value,label)=>{
    await page.click('[data-action=decideQuality][data-id="'+value+'"]');
    await page.waitForFunction(l=>document.querySelector('.qualityDecision .tag')?.textContent===l,label);
  };
  await page.fill('#qualityNote','Đã xem chi tiết ở tay áo.');
  await decide('fix','Cần sửa');
  await page.reload();
  await page.waitForSelector('#qualityNote');
  assert.equal(await page.isChecked('#autoQuality'),true);
  assert.equal(await page.inputValue('#qualityNote'),'Đã xem chi tiết ở tay áo.');
  assert.equal(await page.isChecked('#qualityEnding'),true);
  await decide('approved','Đã duyệt');
  await click('qualitySchedule');
  await page.waitForSelector('#eventQuality.qualityApproved');
  await page.selectOption('#event [name=variant]','B');
  await page.waitForSelector('#eventQuality.warning');
  await page.click('dialog [data-action=close]');
  await page.click('nav a[href="#library"]');
  await click('checkVideo');
  await page.waitForSelector('#qualityNote');
  await page.locator('.qualityTimeline button').nth(6).click();
  await page.waitForFunction(()=>document.querySelector('video').currentTime>6&&!document.querySelector('video').seeking);
  await page.mouse.move(1,1);
  await page.waitForFunction(()=>document.querySelector('video').readyState>=3);
  for(const width of [1440,1180,1024,820,540,390,320]){
    await page.setViewportSize({width,height:960});
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    assert.ok(overflow<=1,'Overflow at '+width+'px by '+overflow+'px');
    if(width===1440||width===390)await shot('quality-'+width);
  }
  await page.selectOption('#qualityVariant','B');
  await page.waitForSelector('#qualityReport .warning');
  assert.equal(await page.locator('.qualityDecision').count(),0);
  await page.selectOption('#qualityVariant','A');
  await page.waitForSelector('.qualityDecision');
  await page.uncheck('#qualityEnding');
  await page.waitForSelector('#qualityReport .warning');
  await click('scanQuality');
  await page.waitForSelector('.qualityFlags button',{timeout:90000});
  await page.locator('.qualityFlags button').last().click();
  assert.equal(await page.locator('.qualityDecision .tag').innerText(),'Chờ bạn duyệt');
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log('PASS S05-A, references, seek, playback, review, stale settings, calendar, 7 widths, no external calls.');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server.exitCode===null){server.kill();await once(server,'exit');}
  if(resolve(dir).startsWith(join(resolve(os.tmpdir()),'studio-quality-')))
    fs.rmSync(dir,{recursive:true,force:true});
});
