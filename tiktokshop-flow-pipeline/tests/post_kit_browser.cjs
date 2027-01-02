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
const dir=fs.mkdtempSync(join(os.tmpdir(),'studio-kit-'));
const server=spawn(process.env.PYTHON||'python',['-u',join(root,'scripts','dashboard.py'),
  '--no-open','--post-kit','--data',join(dir,'data'),'--downloads',dir],{windowsHide:true});
server.stderr.pipe(process.stderr);
let browser;
(async()=>{
  const url=await Promise.race([once(server.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(server,'exit').then(()=>{throw Error('Server exited');})]);
  assert.ok(url.endsWith('#post'));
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
  await page.click('#page a[href="#quality"]');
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
  await page.click('nav a[href="#post"]');
  await page.getByText('Chờ duyệt video',{exact:true}).waitFor();
  await page.click('#kitContent [data-action=checkVideo]');
  await page.click('[data-action=decideQuality][data-id=approved]');
  await click('openPostKit');
  const cover=()=>page.waitForFunction(()=>document.querySelector('#kitImage')?.naturalWidth>0&&
    !document.querySelector('#kitImage').classList.contains('loading'));
  await cover();
  assert.match(await page.inputValue('#kitTags'),/#TikTokShop/);
  const caption=await page.inputValue('#kitCaption');
  await page.locator('[data-action=kitIdea]').nth(1).click();
  assert.notEqual(await page.inputValue('#kitCaption'),caption);
  await page.fill('#kitCaption','Giá 199.000đ');
  await click('kitSave');
  await page.waitForSelector('#kitError:not([hidden])');
  assert.match(await page.innerText('#kitError'),/giá/);
  await page.locator('[data-action=kitIdea]').first().click();
  assert.equal(await page.inputValue('#kitCaption'),caption);
  await page.fill('#kitTags','TikTokShop #PhoiDo #AoKhoacTweed #phOido');
  await page.locator('[data-action=kitFrame]').nth(6).click();
  await cover();
  await page.focus('#kitPosition');
  await page.keyboard.press('ArrowRight');
  const position=await page.inputValue('#kitPosition');
  await cover();
  await click('kitPlan');
  const next=await page.evaluate(()=>new Date(Date.now()+86400000).toISOString().slice(0,10)+'T20:00');
  await page.fill('#event [name=at]',next);
  await page.fill('#event [name=note]','Private planning notes');
  await page.click('#event button.primary');
  await page.waitForSelector('dialog',{state:'hidden'});
  await page.waitForFunction(()=>document.querySelector('#kitFiles')?.innerText.includes('ICS'));
  await click('kitSave');
  await page.getByText('Đã lưu trên máy',{exact:true}).waitFor();
  await page.reload();
  await cover();
  assert.equal(await page.inputValue('#kitPosition'),position);
  assert.equal(await page.inputValue('#kitTags'),'#TikTokShop #PhoiDo #AoKhoacTweed');
  assert.notEqual(await page.inputValue('#kitEvent'),'');
  // Isolate the test from the system clipboard.
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.testCopy=text}}));
  await click('kitCopy');
  await page.getByText('Đã sao chép caption và hashtag.',{exact:true}).waitFor();
  assert.equal(await page.evaluate(()=>window.testCopy),caption+'\n\n#TikTokShop #PhoiDo #AoKhoacTweed');
  const dl=page.waitForEvent('download');
  await click('kitExport');
  const zip=await dl;
  assert.equal(zip.suggestedFilename(),'S05-A-Bo-dang.zip');
  assert.ok(fs.statSync(await zip.path()).size>fs.statSync(input).size);
  if(process.env.QA_SHOTS)fs.copyFileSync(await zip.path(),join(process.env.QA_SHOTS,'post-kit.zip'));
  await page.waitForSelector('#toast',{state:'hidden'});
  await page.mouse.move(1,1);
  for(const width of [1440,1180,1024,820,760,540,390,320]){
    await page.setViewportSize({width,height:960});
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    if([1440,390].includes(width)||overflow>1)await shot('post-kit-'+width);
    assert.ok(overflow<=1,'Overflow at '+width+'px by '+overflow+'px');
  }
  await page.click('nav a[href="#calendar"]');
  await click('kitFromEvent');
  await cover();
  assert.notEqual(await page.inputValue('#kitEvent'),'');
  const api=async(path)=>page.evaluate(url=>fetch('/api/'+url).then(r=>r.json()),path);
  const prior=await api('post-kit');
  await click('checkVideo');
  await page.click('[data-action=decideQuality][data-id=fix]');
  await page.locator('.qualityDecision .tag').filter({hasText:'Cần sửa'}).waitFor();
  const downloadUrl='/api/post-kit.zip?'+new URLSearchParams({video:prior.video,version:prior.version});
  assert.equal(await page.evaluate(u=>fetch(u).then(r=>r.status),downloadUrl),400);
  await page.click('nav a[href="#library"]');
  await click('openPostKit');
  await page.getByText('Chờ duyệt video',{exact:true}).waitFor();
  assert.deepEqual(errors,[]);
  assert.deepEqual(external,[]);
  console.log('PASS approval, copy, edits, cover, schedule, ZIP, revoked approval, 8 widths and no outside requests');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server.exitCode===null){server.kill();await once(server,'exit');}
  if(resolve(dir).startsWith(join(resolve(os.tmpdir()),'studio-kit-')))
    fs.rmSync(dir,{recursive:true,force:true});
});
