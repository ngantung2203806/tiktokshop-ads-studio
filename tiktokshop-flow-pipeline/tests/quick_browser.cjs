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
  await ui.bringToFront();
  await ui.goto(url+'/#script');
  await ui.click('#detail a[href="#images"]');
  await ui.waitForSelector('#photoFiles',{state:'attached'});
  const photos=join(base,'..','tiktokshop-google-flow','S05','01_images');
  const first=join(photos,'S05-SP01-Chinh-dien.png'), second=join(photos,'S05-SP02-Dang-mac.png');
  const noOverflow=async()=>assert.ok(await ui.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const screenshot=async name=>{
    await ui.waitForFunction(()=>[...document.images].every(i=>i.complete));
    assert.deepEqual(await ui.evaluate(()=>[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)),[]);
    if(process.env.QA_SHOTS)await ui.screenshot({path:join(process.env.QA_SHOTS,name+'.png'),fullPage:true,timeout:45000});
  };
  await ui.setViewportSize({width:1366,height:870});
  await screenshot('images-empty');
  await ui.selectOption('#imageSku','S02');
  await ui.getByText(/Mã này chưa có kịch bản/).waitFor();
  await ui.locator('#dropPhotos').evaluate(async el=>{
    const image=await (await fetch('/api/photo/S05')).blob();
    const dataTransfer=new DataTransfer();
    dataTransfer.items.add(new File([image],'Mẫu <thử>.png',{type:'image/png'}));
    el.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer}));
  });
  await ui.getByText('Mẫu <thử>.png').waitFor();
  ui.once('dialog',d=>d.accept());
  await ui.click('[data-remove]');
  await ui.getByText(/Đã xóa ảnh khỏi kho/).waitFor();
  await ui.selectOption('#imageSku','S05');
  await ui.waitForSelector('[data-slot="1"]');
  await ui.setInputFiles('#photoFiles',[first,second,first]);
  await ui.getByText(/1 ảnh đã có trong kho/).waitFor();
  assert.equal(await ui.locator('.photoItem').count(),2);
  assert.equal(await ui.locator('[data-slot="0"]').count(),0);
  const one=await ui.inputValue('[data-slot="1"]'), two=await ui.inputValue('[data-slot="2"]');
  assert.ok(one&&two&&one!==two);
  ui.once('dialog',d=>d.dismiss());
  await ui.click('nav a[href="#quick"]');
  await ui.waitForURL('**/#images');
  assert.equal(await ui.inputValue('[data-slot="1"]'),one);
  await ui.selectOption('[data-slot="2"]',one);
  assert.equal(await ui.inputValue('[data-slot="1"]'),two);
  await ui.selectOption('[data-slot="1"]',one);
  await ui.locator('h1').click();
  await noOverflow();
  await screenshot('images-ready');
  await ui.click('.photoItem [data-preview]');await ui.waitForSelector('.bigPhoto');
  await ui.keyboard.press('Escape');
  for(const width of [320,390,824,1050]){
    await ui.setViewportSize({width,height:900});await noOverflow();
    if(width===390)await screenshot('images-mobile');
  }
  await ui.setViewportSize({width:1366,height:940});
  await ui.click('#savePhotos');await ui.waitForSelector('text=Đã lưu bộ ảnh');
  await ui.reload();
  await ui.waitForSelector('#resetPhotos');
  assert.equal(await ui.inputValue('[data-slot="1"]'),one);
  await ui.click('#resetPhotos');await ui.click('#savePhotos');
  await ui.waitForSelector('text=Đang dùng ảnh gốc');
  await ui.selectOption('[data-slot="1"]',one);
  await ui.selectOption('[data-slot="2"]',two);
  await ui.click('#photosQuick');
  await ui.waitForSelector('#quickForm button:enabled');
  assert.equal(await ui.locator('.quickPhotos img').nth(1).getAttribute('alt'),one);
  await ui.click('#qPlan a[href="#images"]');
  await ui.click('.photoOrder a[href="#script"]');
  await ui.locator('article').filter({hasText:one}).waitFor();
  console.log('PASS photo upload, deduplication, swap, reset, persistence and preview');
  await ui.click('[data-action=quick]');
  await ui.waitForSelector('#quickForm button:enabled');
  let expected=['01-MODEL_NAM.png','02-'+one,'03-'+two];
  if(process.env.TEST_PRODUCT){
    await ui.click('nav a[href="#new"]');
    await ui.waitForSelector('#toast',{state:'hidden'});
    await ui.fill('#newName','Áo khoác đen ánh kim');
    await ui.click('#newProductForm button[type=submit]');
    await ui.getByText(/Chọn ít nhất một ảnh/).waitFor();
    await ui.setInputFiles('#newFiles',[first,second,first]);
    await ui.click('#newProductForm button[type=submit]');
    await ui.getByText(/Ảnh trùng nội dung/).waitFor();
    await ui.click('[data-delete="2"]');
    await ui.click('[data-left="1"]');
    assert.match(await ui.locator('.newPhoto img').first().getAttribute('alt'),/SP02/);
    await ui.click('[data-right="0"]');
    await ui.locator('h1').click();
    for(const width of [320,390,820,1060,1366]){
      await ui.setViewportSize({width,height:900});
      await noOverflow();
      if([390,1366].includes(width))await screenshot('new-product-'+width);
    }
    await ui.click('#newProductForm button[type=submit]');
    await ui.waitForSelector('[data-action=runVariant][data-id=E]');
    assert.equal(await ui.inputValue('#sku'),'P001');
    assert.equal(await ui.inputValue('#variant'),'ALL');
    assert.equal(await ui.locator('#detail article').count(),5);
    assert.equal(await ui.locator('[data-action=saved]').count(),1);
    await noOverflow();
    await screenshot('product-scripts');
    const edit=letter=>ui.click(`[data-action=writer][data-id=${letter}]`);
    await edit('D');
    await ui.getByText('Không đọc lời',{exact:true}).waitFor();
    assert.equal(await ui.locator('#writerGenerate').count(),0);
    await ui.click('[data-action=close]');
    await edit('A');
    await ui.waitForSelector('#writerLine0');
    const hook=await ui.inputValue('#writerLine0');
    await ui.click('[data-hook="1"]');
    assert.notEqual(await ui.inputValue('#writerLine0'),hook);
    for(const width of [320,390,820,1366]){
      await ui.setViewportSize({width,height:900});
      await noOverflow();
      assert.ok(await ui.locator('dialog').evaluate(el=>el.scrollWidth<=el.clientWidth));
      if(process.env.QA_SHOTS&&[390,1366].includes(width))
        await ui.screenshot({path:join(process.env.QA_SHOTS,'writer-'+width+'.png')});
    }
    if(process.env.FLOW_TEST_WRITER){
      const before=await ui.inputValue('#writerLine1');
      await ui.click('#writerGenerate');
      await ui.waitForSelector('#writerResult button, #modalMessage:not([hidden])',{timeout:100000});
      assert.equal(await ui.locator('#modalMessage').isVisible(),false,await ui.locator('#modalMessage').innerText());
      assert.equal(await ui.inputValue('#writerLine1'),before);
      if(process.env.QA_SHOTS)await ui.screenshot({path:join(process.env.QA_SHOTS,'writer-ai.png')});
      await ui.locator('#writerResult button').first().click();
      assert.ok(await ui.inputValue('#writerLine1'));
      console.log('PASS local model, review before accepting');
    }
    const applyCopy=()=>ui.click('#writerForm [type=submit]');
    await ui.fill('#writerLine0','Chỉ 99k');
    await applyCopy();
    await ui.locator('#modalMessage').getByText(/Bỏ giá/).waitFor();
    await ui.fill('#writerLine0','Bạn để ý phần nào trước?');
    await applyCopy();
    await ui.getByText(/Đã áp dụng cho P001-A/).waitFor();
    await ui.reload();
    await ui.click('nav a[href="#home"]');
    await ui.click('.productCard[data-id=P001]');
    await ui.locator('#detail .scene').filter({hasText:'Bạn để ý phần nào trước?'}).waitFor();
    const download=ui.waitForEvent('download');
    await ui.click('a[href^="/api/writer.txt"]');
    assert.match(fs.readFileSync(await (await download).path(),'utf8'),/Bạn để ý phần nào trước/);
    await edit('A');
    await ui.click('#writerRestore');
    assert.equal(await ui.inputValue('#writerLine0'),hook);
    await applyCopy();
    await ui.getByText(/Đã khôi phục bản gốc P001-A/).waitFor();
    console.log('PASS hook choices, ASMR, copy review, persistence, TXT and restore');
    if(process.env.FLOW_TEST_VISION){
      const panel=ui.locator('.visionPanel');
      assert.match(await panel.innerText(),/CLIP ViT-B\/32/);
      assert.match(await panel.innerText(),/Màu đen/);
      assert.equal(await panel.locator('img').count(),2);
      await ui.waitForSelector('#toast',{state:'hidden'});
      if(process.env.QA_SHOTS)await ui.screenshot({path:join(process.env.QA_SHOTS,'vision-result.png')});
      await ui.setViewportSize({width:390,height:915});await noOverflow();
      await ui.setViewportSize({width:1366,height:940});
      await ui.click('#visionSettings summary');
      await ui.uncheck('#visionSettings input[name=color]');
      await ui.click('[data-action=applyVision]');
      await ui.waitForSelector('#visionSettings:not([open])');
      assert.doesNotMatch(await panel.innerText(),/Màu đen/);
      await ui.click('#visionSettings summary');
      await ui.check('#visionSettings input[name=color]');
      await ui.click('[data-action=applyVision]');
      await panel.getByText('Màu đen').waitFor();
      console.log('PASS real CLIP, evidence, removing and restoring color in all scripts');
    }
    await ui.click('nav a[href="#home"]');await ui.reload();
    await ui.click('.productCard[data-id=P001]');
    await ui.waitForSelector('[data-action=runVariant][data-id=E]');
    await ui.click('#detail a[href="#images"]');
    await ui.waitForSelector('[data-slot="0"]');
    const keys=await ui.locator('.refThumb[data-preview]').evaluateAll(nodes=>nodes.slice(-2).map(b=>b.dataset.preview));
    assert.ok(keys.every(k=>k.startsWith('P001-')));
    await ui.selectOption('[data-slot="0"]',keys[1]);
    await ui.click('#savePhotos');
    await ui.getByText('Đã lưu bộ ảnh').waitFor();
    await ui.click('nav a[href="#home"]');
    await ui.click('.productCard[data-id=P001]');
    await ui.click('[data-action=runVariant][data-id=C]');
    await ui.waitForSelector('#quickForm button:enabled');
    assert.equal(await ui.inputValue('#quickForm select[name=code]'),'P001');
    assert.equal(await ui.inputValue('#quickForm select[name=variant]'),'C');
    if(process.env.FLOW_TEST_VISION)assert.match(await ui.locator('.visionQuick').innerText(),/Màu đen/);
    expected=['01-'+keys[0],'02-'+keys[1]];
    console.log('PASS local product, five scripts saved, reordering, restart, quick variant C');
  }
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
  assert.deepEqual(job.names,expected);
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
    const full=await ui.getAttribute('[data-action=voiceQuick]','data-id');
    await ui.click('[data-action=voiceQuick]');
    await ui.waitForSelector('#voiceScript .voiceScene');
    assert.equal(await ui.inputValue('#voiceVideo'),full);
    assert.equal(await ui.inputValue('#voiceVariant'),job.variant);
    assert.equal(await ui.inputValue('#voiceSku'),job.code);
    console.log('PASS Quick Flow to narration with matching video, product and variant');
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
