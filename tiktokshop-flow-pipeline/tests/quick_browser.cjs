// Optional Playwright smoke test. The provider is a local fixture, never a live request.
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const assert=require('node:assert/strict');
const {resolve,join}=require('node:path');
const fs=require('node:fs');
const os=require('node:os');
const base=resolve(__dirname,'..');
const root=fs.mkdtempSync(join(os.tmpdir(),'studio-test-'));
const app=spawn(process.env.PYTHON||'python',['-u',join(base,'scripts','dashboard.py'),
  '--no-open','--data',join(root,'data'),'--downloads',root],{windowsHide:true});
app.stderr.pipe(process.stderr);

const fixture=`<!doctype html><html lang="vi"><meta charset="utf-8"><body>
<div id="refs"></div>
<textarea placeholder="Bạn muốn tạo những gì?"></textarea>
<button aria-label="Điều kiện kích hoạt cài đặt" onclick="config.hidden=!config.hidden">Video</button>
<button aria-label="Thêm thành phần vào ô nhập câu lệnh" onclick="picker.hidden=!picker.hidden">+</button>
<button id="submit" onclick="window.spent=true">Bắt đầu tạo</button>
<div id="config" hidden>
  <button role="radio" aria-checked="false">Video</button>
  <button role="radio" aria-checked="false">Thành phần</button>
  <button role="radio" aria-checked="false">9:16</button>
  <button aria-label="Chọn nhóm mô hình">Omni 1.2 Flash</button>
  <button role="radio" aria-checked="true">360p</button>
  <button role="radio" aria-checked="false">x1</button>
  <input type="range" min="0" max="12" value="12" aria-label="Độ dài">
  <span id="duration">15 giây</span>
  <a id="quote" href="#">20 tín dụng</a>
</div>
<div role="dialog" hidden id="picker">
  <button>Tải nội dung nghe nhìn lên</button>
  <input type="file" accept="image/png" hidden>
  <img id="preview">
  <button id="attach" disabled>Thêm vào câu lệnh</button>
</div>
<script>
const refs=document.querySelector('#refs'), input=document.querySelector('[type=file]');
const attach=document.querySelector('#attach'), preview=document.querySelector('#preview');
for (const b of document.querySelectorAll('[role=radio]')) b.onclick=()=>b.setAttribute('aria-checked','true');
document.querySelector('input[type=range]').oninput=e=>{
  document.querySelector('#duration').textContent=(+e.target.value+3)+' giây';
  if(!window.expensive)document.querySelector('#quote').textContent='10 tín dụng';
};
input.onchange=()=>{
  preview.alt='Bản xem trước của '+input.files[0].name;
  preview.src=URL.createObjectURL(input.files[0]);
  attach.disabled=false;
};
attach.onclick=()=>{
  const chip=document.createElement('button');
  chip.setAttribute('aria-label','Thành phần');
  chip.textContent=input.files[0].name;
  refs.append(chip);
  document.querySelector('#picker').hidden=true;
  attach.disabled=true;
};
</script></body></html>`;

let browser;
(async()=>{
  const url=await Promise.race([once(app.stdout,'data').then(([x])=>x.toString().trim().split(/\r?\n/)[0]),
    once(app,'exit').then(()=>{throw Error('Server exited')})]);
  const options={headless:true,executablePath:process.env.CHROME_BIN||undefined};
  const ext=join(base,'extension');
  let context;
  if(process.env.TEST_MV3){
    context=browser=await chromium.launchPersistentContext('',{
      ...options,channel:'chromium',args:['--disable-extensions-except='+ext,'--load-extension='+ext]});
  }else{
    browser=await chromium.launch(options);
    context=await browser.newContext({serviceWorkers:'block'});
  }
  const ui=await context.newPage(), flow=await context.newPage();
  const errors=[];
  for(const page of [ui,flow]){
    page.setDefaultTimeout(12000);
    page.on('pageerror',err=>errors.push(String(err)));
  }
  await context.route('**/*',route=>{
    const dest=new URL(route.request().url());
    if(dest.origin===url)return route.continue();
    if(dest.href==='https://flow.google.com/project/offline-test')
      return route.fulfill({status:200,contentType:'text/html',body:fixture});
    return route.abort();
  });
  await ui.goto(url+'/#script');
  await ui.click('[data-action=quick]');
  await ui.waitForSelector('#quickForm button:enabled');
  for(const width of [390,1366]){
    await ui.setViewportSize({width,height:940});
    assert.equal(await ui.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(process.env.QA_SHOTS)await ui.screenshot({path:join(process.env.QA_SHOTS,'quick-'+width+'.png'),fullPage:true,timeout:45000});
  }
  await ui.click('#quickForm button');
  await ui.waitForSelector('#quickSession');
  const adapter=fs.readFileSync(join(base,'extension','bridge.js'),'utf8');
  const exchange=adapter.slice(adapter.indexOf('async function exchange'),adapter.indexOf('async function relay'));
  const call=data=>ui.evaluate('('+exchange+')('+JSON.stringify(data)+')');
  const job=await call({op:'read'});
  assert.equal(job.names.length,3);
  if(process.env.TEST_MV3){
    const worker=context.serviceWorkers()[0]||await context.waitForEvent('serviceworker',{timeout:10000});
    const popup=await context.newPage();
    await popup.goto(new URL('popup.html',worker.url()).href);
    const received=await popup.evaluate(()=>chrome.runtime.sendMessage({op:'read'}));
    assert.deepEqual(received,job);
    await popup.close();
    console.log('PASS unpacked MV3 worker → open Studio tab');
  }
  await flow.exposeFunction('localAPI',call);
  const setup=async()=>{
    await flow.goto('about:blank');
    await flow.goto('https://flow.google.com/project/offline-test');
    assert.equal(await flow.inputValue('textarea'),'');
    assert.equal(await flow.locator('textarea').getAttribute('placeholder'),'Bạn muốn tạo những gì?');
    await flow.evaluate(()=>{
      window.chrome.runtime={sendMessage:window.localAPI};
    });
    await flow.addScriptTag({path:join(base,'extension','composer.js')});
  };
  const fill=()=>flow.evaluate(job=>globalThis.fillStudioDraft(job),job);
  await setup();
  await flow.fill('textarea','Bản nháp cũ');
  assert.match((await fill()).error,/Ô nhập/);
  assert.equal(await flow.inputValue('textarea'),'Bản nháp cũ');
  assert.equal((await call({op:'read'})).state,'ready');
  await setup();
  await flow.evaluate(()=>{window.expensive=true});
  assert.match((await fill()).error,/giá/);
  assert.equal((await call({op:'read'})).state,'ready');
  assert.equal(await flow.evaluate(()=>!!window.spent),false);
  await setup();
  assert.deepEqual(await fill(),{ok:true,quote:10});
  assert.deepEqual(await flow.locator('#refs button').allTextContents(),job.names);
  assert.match(await flow.inputValue('textarea'),/10 seconds/);
  assert.equal(await flow.evaluate(()=>!!window.spent),false);
  assert.equal((await call({op:'read'})).state,'filled');
  await ui.getByText(/Đã điền bản nháp/).waitFor();
  if(process.env.QUICK_TEST_MP4){
    await ui.click('[data-action=quickUpload]');
    await ui.setInputFiles('#quickUpload input[type=file]',process.env.QUICK_TEST_MP4);
    await ui.click('#quickUpload button');
    await ui.waitForSelector('.qResults',{timeout:120000});
    assert.equal(await ui.locator('.qResults a').count(),3);
    if(process.env.QA_SHOTS){
      await ui.bringToFront();
      await ui.screenshot({path:join(process.env.QA_SHOTS,'quick-done.png'),fullPage:true,timeout:45000});
    }
  } else {
    await ui.click('[data-action=cancelQuick]');
    await ui.waitForSelector('[data-action=nextQuick]');
  }
  assert.deepEqual(errors,[]);
  console.log('PASS mobile, desktop, draft protection, price, ordered images, prompt, no submit, handoff');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
  if(browser)await browser.close();
  if(app.exitCode===null){app.kill();await once(app,'exit');}
  if(resolve(root).startsWith(join(resolve(os.tmpdir()),'studio-test-')))
    fs.rmSync(root,{recursive:true,force:true});
});
