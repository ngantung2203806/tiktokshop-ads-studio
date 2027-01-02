'use strict';
const $ = s => document.querySelector(s);
const page = $('#page'), modal = $('dialog');
const paths = {
  post:'M4 7 12 3l8 4v10l-8 4-8-4z M4 7l8 4 8-4 M12 11v10 M8 5l8 4v4',
  quality:'M3 9V5a2 2 0 0 1 2-2h4m6 0h4a2 2 0 0 1 2 2v4m0 6v4a2 2 0 0 1-2 2h-4m-6 0H5a2 2 0 0 1-2-2v-4 M7 12l3 3 7-7',
  budget:'M20 8V5H5a2 2 0 0 1 0-4h13v4 M3 3v15a2 2 0 0 0 2 2h15v-5 M21 9h-6a3 3 0 0 0 0 6h6z M15 12h1',
  pause:'M7 4h3v16H7z M15 4h3v16h-3z',
  play:'M6 4l13 8-13 8z',
  queue:'M3 5h1 M3 12h1 M3 19h1 M8 5h13 M8 12h6 M8 19h6 M17 11l5 4-5 4z',
  voice:'M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3 M5 10v2a7 7 0 0 0 14 0v-2 M12 19v3 M8 22h8',
  new:'M4 7h16l1 14H3z M9 7V5a3 3 0 0 1 6 0v2 M9 14h6 M12 11v6',
  images:'M3 4h18v16H3z M3 17l5-5 4 4 4-6 5 6 M10 8a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0',
  upload:'M12 16V3m-5 5 5-5 5 5 M4 15v6h16v-6',
  quick:'M14 2L4 14h7l-1 8 10-12h-7z',
  home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  analytics:'M3 3v18h18 M7 16v-4 M12 16V7 M17 16V4',
  script:'M14 3H5v18h14V8z M14 3v5h5 M9 12h6 M9 16h4',
  library:'M3 7h18v13H3z M6 3h12 M10 10l5 3.5-5 3.5z',
  calendar:'M3 6h18v15H3z M3 11h18 M8 3v5 M16 3v5 M8 15h2 M14 15h2',
  drive:'M6 19a5 5 0 0 1-1-10 7 7 0 0 1 13 .8A4.7 4.7 0 0 1 18 19z',
  editor:'M4 19L16 7l3 3L7 22z M14 9l3 3 M6 3v6 M3 6h6 M19 15v6 M16 18h6',
  product:'M5 7h14l2 14H3z M9 10V6a3 3 0 0 1 6 0v4',
  credit:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M12 7l4 5-4 5-4-5z',
  plus:'M4 12h16M12 4v16', arrow:'M4 12h16 M14 6l6 6-6 6',
  prev:'M15 5l-7 7 7 7', next:'M9 5l7 7-7 7',
  download:'M12 3v12m-5-5 5 5 5-5 M4 16v5h16v-5',
  copy:'M9 8h12v13H9z M15 4V3H3v12h2',
  close:'M6 6l12 12M6 18L18 6', external:'M13 4h7v7 M20 4L9 15M10 5H4v15h15v-6',
  check:'M4 13l5 5L20 6', clock:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M12 7v6l3 2',
};
const icon = name => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;')
  .replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const labels = {home:'Tổng quan',new:'Tạo sản phẩm',images:'Ảnh sản phẩm',script:'Kịch bản',queue:'Hàng đợi',budget:'Ngân sách',quick:'Tạo nhanh',voice:'Giọng và phụ đề',library:'Thư viện video',quality:'Kiểm tra AI',post:'Bộ đăng TikTok',calendar:'Lịch đăng',analytics:'Hiệu quả 48 giờ',drive:'Google Drive'};
const names = {photo:'10s + 5s ảnh thật',extend:'10s + 5s Extend',full:'15s Flow · 360p',hd:'15s Flow · 720p'};
const stats = {draft:'Bản nháp',planned:'Đã lên lịch',posted:'Đã đăng'};
const variantNames = ['A','B','C','D','E'];
const choose = (items,selected) => Object.entries(items).map(([k,v]) =>
  `<option value="${esc(k)}" ${selected===k?'selected':''}>${esc(v)}</option>`).join('');
const action = (a,name,value='',style='') =>
  `<button type="button" class="${style}" data-action="${a}" data-id="${esc(value)}">${name}</button>`;
const link = (url,name,style='') => `<a class="btn ${style}" href="${esc(url)}">${name}</a>`;
const title = (head,tail='') => `<div class="row"><h2>${head}</h2>${tail}</div>`;
const tag = txt => `<span class="tag">${esc(txt)}</span>`;
const items = kind => state.records.filter(r => r.kind===kind);
const videos = () => [...items('video'),...state.catalog];
const products = ready => Object.fromEntries(state.products.filter(p=>!ready||p.ready).map(p=>[p.code,p.code+' · '+p.name]));
const total = (rows,key) => rows.reduce((n,r)=>n+key(r),0);
const forecast = row => row.experiment?0:state.prices[row.mode];
const vnDate = str => str.substring(0,10).split('-').reverse().join('/');
const sub = s => `<p class="muted">${s}</p>`;
let state, current, timer, plan, request=0, week=0, savedPreview, catalogFilter='';
let sel = {code:'S05',variant:'A',mode:'photo'};
let drivePath='', backend='desktop', includeVideos=false;
const say = msg => {
  clearTimeout(timer);
  const box = modal.open ? $('#modalMessage') : $('#toast');
  box.textContent=msg;
  box.hidden=false;
  if (!modal.open) timer=setTimeout(()=>box.hidden=true,4000);
};
async function api(route,data) {
  const res = await fetch('/api/'+route, data===undefined ? {} :
    {method:'POST',headers:{'X-Flow':'studio','Content-Type':data instanceof File?(data.type||'application/octet-stream'):'application/json'},
     body:data instanceof File?data:JSON.stringify(data)});
  const result = await res.json();
  if (!res.ok) throw Object.assign(new Error(result.error),{duplicate:result.duplicate});
  return result;
}
async function refresh() {
  state = await api('state');
  scheduleCheck();
  $('#date').innerHTML=icon('calendar')+new Date(state.today+'T12:00').toLocaleDateString('vi-VN',
    {weekday:'long',day:'numeric',month:'long',year:'numeric'});
}
function popup(name,body) {
  modal.innerHTML=title(`<span id="modalTitle">${name}</span>`,action('close',icon('close')+'<span class="sr">Đóng</span>','','plain'))+
    body+'<p id="modalMessage" role="alert" hidden></p>';
  modal.showModal();
}
function scheduleRows(rows) {
  if (!rows.length) return `<div class="empty">${icon('calendar')}<div><b>Chưa có lịch đăng</b>
    ${sub('Chọn video và giờ đăng để bắt đầu.')}</div>${action('schedule','Lên lịch đầu tiên')}</div>`;
  return rows.map(r=>`<div class="entry">
    <div class="slot"><b>${r.at.slice(11)||'—'}</b><small>${r.at?vnDate(r.at):'Chưa đặt'}</small></div>
    <div class="grow"><b>${esc(r.title)}</b>${sub(esc(r.code)+' · '+esc(r.variant)+' · '+names[r.mode]+
      ' · '+(r.actual===null?'Dự kiến '+forecast(r):'Đã dùng '+r.actual)+' credit')}</div>
    <span class="badge ${r.status}">${stats[r.status]}</span>
    ${r.link?`<a class="btn" href="${esc(r.link)}" target="_blank" rel="noopener">TikTok ${icon('external')}</a>`:''}
    ${r.experiment?tag('Mở '+r.arm):''}
    ${r.status==='posted'?measureButton(r):''}
    ${r.status==='planned'&&findRow(r.video)?.available?action('kitFromEvent',icon('post')+' Bộ đăng',r.id):''}
    ${action('edit','Chi tiết',r.id)}</div>`).join('');
}
const byTime = (a,b) => a.at.localeCompare(b.at);
function home() {
  const events=items('event'), upcoming=events.filter(e=>e.status==='planned').sort(byTime);
  const posted=events.filter(e=>e.status==='posted').length;
  const metrics=[
    ['product','Sản phẩm',state.products.length,Object.keys(state.stories).length+' bộ ảnh có kịch bản'],
    ['library','Video',videos().length,items('video').length+' bản thêm vào thư viện'],
    ['calendar','Chờ đăng',upcoming.length,posted+' bài đã đăng'],
    ['credit','Credit theo lịch',total(events,e=>e.actual??0),'Dự toán '+total(upcoming,forecast)+' cho lịch chờ'],
  ];
  const cards=state.products.filter(p=>p.ready).map(p=>`<button class="productCard" data-action="product" data-id="${p.code}">
    <span class="photo"><img loading="lazy" alt="${esc(p.name)}" src="/api/photo/${p.code}">${tag(p.code)}</span>
    <strong>${esc(p.name)}</strong><span class="row">5 kịch bản ${icon('arrow')}</span></button>`);
  page.innerHTML=`<div class="metrics">${metrics.map(([i,h,v,t])=>`<section><div class="metric"><span class="symbol ${i}">${icon(i)}</span>${h}</div>
    <strong>${v}</strong><small>${t}</small></section>`).join('')}</div>
    <div class="two">
      <section>${title('Bộ sản phẩm','<div class="actions">'+link('#new',icon('plus')+' Sản phẩm mới','plain')+action('products','Xem tất cả '+icon('arrow'),'','plain')+'</div>')}
        <div class="products">${cards.join('')}</div>
      </section>
      <section class="calculator">${title('Dự toán credit',icon('credit'))}
        <div class="row"><label for="quantity">Số video 15 giây</label><input id="quantity" type="number" value="5" min="1" max="999"></div>
        <div id="bars"></div>
      </section>
    </div>
    ${insightReminder()}
    <section>${title('Lịch chờ đăng',link('#calendar','Xem lịch '+icon('arrow'),'plain'))}
      ${scheduleRows(upcoming.slice(0,4))}</section>`;
  $('#quantity').oninput=calculate;
  calculate();
}
function calculate() {
  const n=Number($('#quantity').value), p=state.prices;
  $('#bars').innerHTML=n<1||n>999||!Number.isInteger(n)?sub('Nhập số nguyên từ 1 đến 999.'):
    Object.entries(names).map(([k,t])=>`<div class="row"><span>${t}</span><b>${p[k]*n}</b></div>
      <progress class="${k}" max="${p.hd}" value="${p[k]}"></progress>`).join('')+
    `<div class="saving">${icon('check')} Ghép ảnh giảm ${(p.full-p.photo)*n} credit so với 15s 360p</div>`;
}
function scriptPage() {
  page.innerHTML=`<section class="stack">
    <div class="fields">
      <label>Sản phẩm<select id="sku">${choose(products(true),sel.code)}</select></label>
      <label>Kịch bản<select id="variant"></select></label>
      <label>Cách thực hiện<select id="method">${choose(names,sel.mode)}</select></label>
    </div>
    <div id="detail"></div></section>
    <section>${title('Kịch bản đã lưu',tag(items('script').length))}
      ${items('script').map(r=>`<div class="entry"><div class="grow"><b>${esc(r.code+' · '+r.title)}</b>
        ${sub(names[r.mode]+' · '+new Date(r.modified).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}))}</div>
        ${action('saved','Xem bản lưu',r.id)}${action('reuse','Dùng lại',r.id)}</div>`).join('')||
        sub('Lưu kịch bản để xem lại đúng nội dung và thứ tự ảnh.')}</section>`;
  for (const field of ['sku','variant','method']) $('#'+field).onchange=()=>{
    sel={code:$('#sku').value,variant:$('#variant').value,mode:$('#method').value};
    renderPlan();
  };
  renderPlan();
}
function taskCard(t,i,copy=true) {
  const letter=String(t.id).slice(-1);
  const quick=copy&&sel.variant==='ALL'&&sel.mode==='photo'&&t.outro;
  const ownPhotos=copy&&sel.code.startsWith('P')&&t.inputs.length;
  return `<article><div class="row"><h3>${esc(t.id)} ${t.title?' · '+esc(t.title):''}</h3>
    <div class="actions">${copy?action('copy',icon('copy')+' Sao chép prompt',i):''}
    ${quick?action('runVariant',icon('quick')+' Tạo nhanh '+esc(letter),letter,'primary'):''}</div></div>
    ${sub(esc([t.model,t.mode,t.duration+'s',t.resolution,t.estimated_credits+' credit'].join(' · ')))}
    ${(t.scenes_vi||[]).map(s=>`<div class="scene"><b>${esc(s.start)}–${esc(s.end)}s</b>${esc(s.text)}</div>`).join('')}
    ${t.mode==='Ingredients'?writerTools(t,letter,copy):''}
    ${t.source_id?`<p>Chọn đúng clip 10 giây của ${esc(t.source_id)} trước khi Extend. Lưu bản liền mạch 15 giây.</p>`:''}
    ${ownPhotos?`<div class="quickPhotos scriptPhotos">${t.inputs.map((key,i)=>
      photoPreview(sel.code,key,(i+1)+(i===t.outro?.image_index?' · Ảnh kết':''))).join('')}</div>`:
      t.inputs.length?`<p><b>Thứ tự ảnh</b> · ${t.inputs.map(esc).join(' → ')}</p>`:''}
    ${t.outro&&!ownPhotos?sub('Ảnh kết 5 giây · '+esc(t.inputs[t.outro.image_index])):''}
    <details><summary>Prompt cho Flow</summary><p class="prompt">${esc(t.prompt)}</p></details></article>`;
}
async function renderPlan() {
  const id=++request;
  $('#variant').innerHTML=choose({...Object.fromEntries(state.stories[sel.code].map((s,i)=>
    [variantNames[i],variantNames[i]+' · '+s[0]])),ALL:'Cả 5 kịch bản A–E'},sel.variant);
  const query=new URLSearchParams(sel);
  const detail=$('#detail');
  detail.innerHTML=sub('Đang kiểm tra ảnh và kịch bản…');
  try {
    const info=await api('plan?'+query);
    if (id!==request||!detail.isConnected) return;
    plan=info;
    const all=sel.variant==='ALL';
    detail.innerHTML=`<div class="planHead">
      <div><h2>${all?'5 kịch bản A–E':'1 kịch bản'} · Dự kiến ${info.estimated_credits} credit cho ${all?'5 video':'1 video'}</h2>
      ${sub('Viết kịch bản miễn phí. Kiểm tra giá trên Flow trước khi tạo video.')}</div>
      <div class="actions">${link('#images',icon('images')+' Ảnh sản phẩm')}${action('save','Lưu kịch bản')}
      ${link('/api/writer.txt?'+query,icon('download')+' Lời Việt TXT')}
      ${link('/api/package?'+query,icon('download')+' Gói Flow ZIP')}
      ${sel.mode==='photo'?action('queueScript',icon('queue')+' Xếp hàng'):''}
      ${!all?action('fromScript','Lên lịch','','primary'):''}</div></div>
      ${info.warnings.map(w=>sub(esc(w))).join('')}
      ${visionPanel(info.tasks)}
      ${sel.mode==='photo'&&!all?`<div class="hint row">Có clip dọc 10 giây từ Flow? Ghép ảnh thật để xuất video 15 giây.
       <div class="actions">${action('quick','Tạo nhanh '+icon('quick'),'','primary')}
       ${action('join','Ghép ảnh kết '+icon('arrow'))}</div></div>`:''}
      ${info.tasks.map((t,i)=>taskCard(t,i)).join('')}`;
  } catch(e) {if (id===request) detail.textContent=e.message;}
}
function library() {
  const filter=catalogFilter;
  catalogFilter='';
  page.innerHTML=`<section>${title('Danh sách video',action('import',icon('plus')+' Thêm MP4'))}
    <div class="filters"><input type="search" id="search" placeholder="Tìm theo tên hoặc mã…" aria-label="Tìm video">
    <select id="filter" aria-label="Lọc sản phẩm">${choose({'':'Tất cả sản phẩm',...products(),'Chưa phân loại':'Chưa phân loại'},filter)}</select></div>
    <div id="results"></div></section>`;
  $('#filter').onchange=$('#search').oninput=showVideos;
  showVideos();
}
function showVideos() {
  const filter=$('#filter').value, term=$('#search').value.trim().toLocaleLowerCase('vi');
  const list=videos().filter(v=>(!filter||filter===v.code)&&(v.code+' '+v.title).toLocaleLowerCase('vi').includes(term));
  $('#results').innerHTML=sub(list.length+' mục · Video từ danh mục cũ mở tại nguồn nếu có liên kết.')+
    list.map(v=>`<div class="entry">${tag(v.code)}<div class="grow"><b>${esc(v.title)}</b>
      ${sub(esc(v.info?[v.source,v.info,v.status].join(' · '):
        `${v.duration_sec}s · ${v.width} × ${v.height} · ${v.available?'Trên máy':'Chưa tải về'}`))}
      ${v.note?sub(esc(v.note)):''}${warnings(v)}</div>
      ${v.available?link('/api/video/'+v.id,icon('download')+' MP4'):''}
      ${v.available?voiceVideoActions(v):''}
      ${v.available?qualityButton(v.id):''}
      ${v.available?action('openPostKit',icon('post')+' Bộ đăng',v.id):''}
      ${v.url?`<a class="btn" href="${esc(v.url)}" target="_blank" rel="noopener">Drive ${icon('external')}</a>`:''}
      ${action('fromVideo','Lên lịch',v.id)}</div>`).join('');
}
function warnings(row) {
  return row.warnings?.length ? `<p class="warning">Cần xem lại clip nguồn · ${row.warnings.map(esc).join(' · ')}</p>` : '';
}
function upload(join,review=false) {
  popup(join?'Ghép ảnh kết 5 giây':'Thêm video',`<form id="upload" class="stack">
    <label>Sản phẩm<select name="code" ${join?'disabled':''}>${choose(products(),sel.code)}</select></label>
    <label>Tên video<input name="title" required maxlength="180" value="${join?esc(plan.tasks[0].title):''}"></label>
    <label>MP4 dọc 9:16 · Tối đa 500 MB<input required type="file" name="clip" accept="video/mp4,.mp4"></label>
    ${sub(join?'Chọn clip 10 giây có chuyển động và âm thanh rõ. Bản ghép 1080 × 1920 dài 15 giây, gồm 5 giây ảnh tĩnh cuối clip. Hãy xem lại trước khi đăng.':
      'Lưu bản sao trên máy. Tệp trùng nội dung được giữ một lần.')}
    <button class="primary">${join?'Ghép và thêm vào thư viện':'Thêm vào thư viện'}</button>
  </form>`);
  $('#upload').onsubmit=e=>submit(e,async data=>{
    const params=new URLSearchParams({code:data.code||sel.code,title:data.title,ending:join?sel.variant:''});
    const row=await api('upload?'+params,data.clip);
    modal.close();
    await refresh();
    if(review)return openQuality(row.id);
    go('library');
    popup('Video đã có trong thư viện',`<div class="stack"><b>${esc(row.title)}</b>
      ${sub(`${row.duration_sec}s · ${row.width} × ${row.height}`)}${warnings(row)}
      <div class="actions">${link('/api/video/'+row.id,icon('download')+' Tải MP4')}
      ${qualityButton(row.id)}
      ${action('fromVideo','Lên lịch',row.id,'primary')}</div></div>`);
  });
}
function schedule(r={},afterSave) {
  const code=r.code in products()?r.code:sel.code;
  popup(r.id?'Chi tiết lịch đăng':'Lên lịch đăng',`<form id="event" class="stack">
    <label>Tên bài đăng<input required maxlength="180" name="title" value="${esc(r.title)}" placeholder="Ví dụ, Phối áo đen đi tiệc"></label>
    <label>Sản phẩm<select name="code">${choose(products(),code)}</select></label>
    <label>Video<select name="video"></select></label>
    <div id="eventQuality" hidden></div>
    <div class="pair">
      <label>Giờ Việt Nam (UTC+7)<input type="datetime-local" name="at" value="${esc(r.at??state.today+'T20:00')}"></label>
      <label>Trạng thái<select name="status">${choose(stats,r.status||'planned')}</select></label>
      <label>Phương án<select name="mode">${choose(names,r.mode||sel.mode)}</select></label>
      <label>Kịch bản<select name="variant">${choose(Object.fromEntries(variantNames.map(i=>[i,i])),r.variant||'A')}</select></label>
    </div>
    <label>Credit thực tế<input type="number" min="0" max="100000" name="actual" value="${esc(r.actual)}" placeholder="Để trống nếu chưa biết"></label>
    <label>Liên kết TikTok sau khi đăng<input type="url" name="link" value="${esc(r.link)}" placeholder="https://www.tiktok.com/…"></label>
    <label>Ghi chú<textarea maxlength="1000" rows="2" name="note">${esc(r.note)}</textarea></label>
    ${sub('Lịch chỉ để theo dõi. Khi đăng video AI, hãy bật “Nội dung do AI tạo” trên TikTok.')}
    <div class="actions">${r.id?action('remove','Xóa lịch',r.id,'danger'):''}<button class="primary">Lưu lịch</button></div>
    </form>`);
  const form=$('#event'), fields=form.elements;
  if (r.experiment||r.result48) {
    form.insertAdjacentHTML('afterbegin', r.experiment?`<div class="hint">Mở ${esc(r.arm)} · ${esc(findRow(r.experiment).hooks[r.arm])}</div>`:
      sub('Đã có số liệu 48 giờ. Xóa số liệu nếu cần thay đổi thời gian, sản phẩm hoặc kịch bản.'));
  }
  function update() {
    const available=videos().filter(v=>v.code===fields.code.value||v.code==='Chưa phân loại');
    fields.video.innerHTML=choose({'':'Chọn sau',...Object.fromEntries(available.map(v=>[v.id,v.title]))},r.video);
    inspectBeforeSchedule(fields);
  }
  fields.video.onchange=fields.variant.onchange=()=>inspectBeforeSchedule(fields);
  fields.code.onchange=update;
  update();
  fields.status.onchange=()=>fields.at.required=fields.status.value!=='draft';
  fields.status.onchange();
  const locked = r.result48?['code','variant','mode','video','at','status']:r.experiment?['code','variant','mode','video']:[];
  locked.forEach(k=>fields[k].disabled=true);
  form.onsubmit=e=>submit(e,async data=>{
    locked.forEach(k=>data[k]=r[k]);
    if (r.experiment) Object.assign(data,{experiment:r.experiment,arm:r.arm});
    data.actual=data.actual===''?null:Number(data.actual);
    await saveEvent({...data,id:r.id,modified:r.modified},afterSave);
  });
}
async function saveEvent(data,afterSave) {
  const saved=await api('event',data);
  modal.close();
  await refresh();
  if(afterSave)return afterSave(saved);
  week=0;
  go('calendar');
  say(data.deleted?'Đã xóa lịch.':'Đã lưu lịch đăng.');
}
function calendar() {
  const events=items('event').sort(byTime);
  const monday=new Date(state.today+'T00:00:00Z');
  monday.setUTCDate(monday.getUTCDate()-(monday.getUTCDay()+6)%7+week*7);
  const days=Array.from({length:7},(_,i)=>new Date(monday.getTime()+i*86400000).toISOString().slice(0,10));
  const cards=days.map((day,i)=>`<div class="day ${state.today===day?'today':''}">
    <button data-action="day" data-id="${day}">${['Thứ 2','Thứ 3','Thứ 4','Thứ 5','Thứ 6','Thứ 7','CN'][i]}
      <strong>${vnDate(day).slice(0,5)}</strong></button>
    ${events.filter(e=>e.at.startsWith(day)&&e.status!=='draft').map(e=>
      action('edit',e.at.slice(11)+' · '+esc(e.code),e.id,e.status)).join('')}</div>`);
  const count=status=>events.filter(e=>e.status===status).length;
  page.innerHTML=`<section>
    <div class="row"><div><h2>${vnDate(days[0])} – ${vnDate(days[6])}</h2>${sub('Giờ Việt Nam · Bấm vào ngày để thêm lịch')}</div>
      <div class="actions">${action('prev',icon('prev')+'<span class="sr">Tuần trước</span>')}
      ${action('today','Tuần này')}${action('next',icon('next')+'<span class="sr">Tuần sau</span>')}
      ${link('/api/calendar.ics',icon('download')+' Xuất lịch ICS')}</div></div>
    <div class="week">${cards.join('')}</div></section>
    <section>${title('Tiến độ đăng',tag(count('posted')+' / '+events.length+' bài'))}
    <progress class="photo" max="${events.length||1}" value="${count('posted')}"></progress>
    <div class="row">${sub(`${count('draft')} bản nháp · ${count('planned')} chờ đăng · ${count('posted')} đã đăng`)}
      <select id="status" aria-label="Lọc trạng thái">${choose({'':'Mọi trạng thái',...stats},'')}</select></div>
    <div id="agenda">${scheduleRows(events)}</div></section>`;
  $('#status').onchange=e=>{
    const rows=events.filter(r=>!e.target.value||r.status===e.target.value);
    $('#agenda').innerHTML=rows.length?scheduleRows(rows):sub('Chưa có bài ở trạng thái này.');
  };
}
function drive() {
  savedPreview=null;
  page.innerHTML=`<div class="two drive"><section class="stack">
    ${title('Đồng bộ hai chiều',icon('drive'))}
    ${sub('Sản phẩm tự tạo có mã P, ảnh, kịch bản, lịch và video của các mã này chỉ lưu trên máy.')}
    <label>Kết nối<select id="backend">${choose({desktop:'Thư mục Drive trên máy',google:'Google Drive API'},backend)}</select></label>
    ${backend==='desktop'?`<label>Đường dẫn thư mục đã đồng bộ<input id="folder" placeholder="G:\My Drive" value="${esc(drivePath)}"></label>
      ${sub('Chọn thư mục gốc trong Google Drive cho máy tính. Ứng dụng sẽ tạo thư mục con “TikTok Shop - Flow Studio”.')}`:
      (state.google?tag('Đã kết nối Google cho phiên này'):
        sub('Cần tệp OAuth Desktop drive-client.json trong thư mục dữ liệu .flow-dashboard. Chỉ yêu cầu quyền drive.file. Mã truy cập chỉ tồn tại trong phiên này.')+
        action('login','Kết nối Google'))}
    <label class="tick"><input type="checkbox" id="videos" ${includeVideos?'checked':''}> Đồng bộ cả tệp MP4 đã thêm</label>
    ${action('preview','Xem trước đồng bộ','','primary')}
    <div id="report"></div>
  </section>
  <section class="stack"><h2>Dữ liệu chia sẻ</h2>
    <p>${items('script').length} kịch bản · ${items('event').length} lịch đăng · ${items('video').length} thông tin video</p>
    ${sub(`Gồm ${state.insights.totals.count} kết quả 48 giờ, doanh thu nếu đã nhập và ${items('ab').length} thử nghiệm A/B. Chỉ chia sẻ với người được phép xem số liệu bán hàng.`)}
    ${sub('Gồm prompt đã lưu, thời gian, ghi chú, liên kết TikTok, credit và các bản ghi đã xóa. Chỉ chọn thư mục riêng hoặc nhóm tin cậy.')}
    ${sub('Bản sửa mới nhất của từng mục được giữ lại. Nếu trùng giờ, hãy sửa lịch trước khi đồng bộ lại. Các phiên bản cũ trên Drive được giữ nguyên.')}
    ${sub('Danh mục cũ và tệp gốc bên ngoài thư viện không được tải lên. Với Drive trên máy, kiểm tra trạng thái đám mây trong ứng dụng Google Drive.')}</section></div>`;
  $('#backend').onchange=e=>{backend=e.target.value;drive();};
  if ($('#folder')) $('#folder').oninput=e=>{drivePath=e.target.value;savedPreview=null;$('#report').replaceChildren();};
  $('#videos').onchange=e=>{includeVideos=e.target.checked;savedPreview=null;$('#report').replaceChildren();};
}
async function sync(preview) {
  const options={backend,path:drivePath.trim(),videos:includeVideos,preview,revision:savedPreview};
  const target=$('#report');
  target.textContent=preview?'Đang đối chiếu…':'Đang đồng bộ…';
  const result=await api('sync',options);
  savedPreview=preview?result.revision:null;
  if (!preview) await refresh();
  if (!target.isConnected||backend!==options.backend||options.path!==drivePath.trim()||includeVideos!==options.videos) return;
  target.innerHTML=`<div class="hint stack"><h3>${preview?'Thay đổi dự kiến':'Đã đồng bộ'}</h3>
    <div>${result.local_changes} mục cập nhật trên máy · ${result.snapshot?1:0} bản dữ liệu gửi đi</div>
    <div>MP4 · ${result.upload} tải lên · ${result.download} tải về</div>
    ${preview?action('confirm','Xác nhận đồng bộ','','primary'):''}</div>`;
}
async function submit(e,fn) {
  e.preventDefault();
  const btn=e.submitter||e.target.querySelector('button.primary');
  const data=Object.fromEntries(new FormData(e.target));
  await busy(btn,()=>fn(data));
}
async function busy(btn,fn) {
  if (btn.disabled) return;
  const label=btn.innerHTML;
  btn.disabled=true;
  btn.textContent='Đang xử lý…';
  try {await fn();}
  catch(e) {say(e.message);}
  finally {btn.disabled=false;btn.innerHTML=label;}
}
function go(key) {
  if (location.hash!=='#'+key) location.hash=key;
  else render();
}
function render() {
  const hash=location.hash.slice(1);
  if(current==='post'&&!leavePostKit()){
    history.replaceState(null,'','#post');
    return;
  }
  if(current==='new'&&newProductDraft&&!newProductDraft.leave()){
    history.replaceState(null,'','#new');
    return;
  }
  newProductDraft=null;
  if(current==='images'&&imageDraft?.()&&!discardPhotos()){
    history.replaceState(null,'','#images');
    return;
  }
  imageDraft=null;
  if(current==='voice')page.querySelectorAll('audio,video').forEach(el=>el.pause());
  stopQuickView();
  stopQueueView();
  stopBudgetView();
  stopQualityView();
  const preparing=current==='images'||current==='script';
  current=Object.hasOwn(labels,hash)?hash:'home';
  $('h1').textContent=current==='new'?'Tạo sản phẩm mới':labels[current];
  document.title=labels[current]+' · Flow Studio';
  $('nav').innerHTML=Object.entries(labels).map(([k,v])=>
    `<a href="#${k}" ${current===k?'aria-current="page"':''}>${icon(k)}${v}</a>`).join('')+
    action('editor',icon('editor')+' Hậu kỳ AI '+icon('external'));
  ({home,new:newProductPage,images:imagesPage,script:scriptPage,queue:queuePage,budget:budgetPage,voice:voicePage,quick:()=>quickPage(null,preparing),library,quality:qualityPage,post:postKitPage,calendar,analytics,drive})[current]();
  if(!['queue','budget'].includes(current))syncCreditBar();
  window.scrollTo(0,0);
}
const actions = {
  ...postKitActions,
  ...qualityActions,
  ...budgetActions,
  ...queueActions,
  ...voiceActions,
  writer:openWriter,
  ...visionActions,
  ...imageActions,
  ...quickActions,
  ...analyticsActions,
  close:()=>modal.close(),
  editor:async()=>{await api('editor',{});say('Đang mở cửa sổ hậu kỳ AI…');},
  products:()=>popup('Danh mục sản phẩm',state.products.map(p=>
    `<div class="entry">${tag(p.code)}<b class="grow">${esc(p.name)}</b>
      ${action('viewImages','Ảnh',p.code)}
      ${p.ready?action('product','Kịch bản',p.code):action('catalog','Video',p.code)}</div>`).join('')),
  catalog:code=>{modal.close();catalogFilter=code;go('library');},
  product:code=>{modal.close();sel={code,variant:code.startsWith('P')?'ALL':'A',mode:'photo'};go('script');},
  runVariant:variant=>{sel={...sel,variant};go('quick');},
  save:async()=>{await api('save',sel);await refresh();render();say('Đã lưu kịch bản trên máy.');},
  saved:id=>{
    const saved=items('script').find(r=>r.id===id);
    popup(esc(saved.title),saved.tasks.map((t,i)=>taskCard(t,i,false)).join(''));
  },
  reuse:id=>{
    const {code,mode,variant}=items('script').find(r=>r.id===id);
    sel={code,mode,variant};render();
  },
  copy:async id=>{await navigator.clipboard.writeText(plan.tasks[id].prompt);say('Đã sao chép prompt.');},
  schedule:()=>current==='post'&&postSession?.q?.ready?planForKit():schedule(),
  fromScript:()=>schedule({...sel,title:plan.tasks[0].title||sel.code+' · '+sel.variant}),
  fromVideo:id=>{
    const v=videos().find(v=>v.id===id);
    modal.close();
    schedule({title:v.title,code:v.code,video:id,variant:v.flowVariant||v.voiceVariant||clipVariant(v)});
  },
  edit:id=>schedule(items('event').find(r=>r.id===id)),
  remove:id=>{
    const r=items('event').find(r=>r.id===id);
    if (confirm('Xóa lịch “'+r.title+'”?')) return saveEvent({id,modified:r.modified,deleted:true});
  },
  day:d=>schedule({at:d+'T20:00'}),
  prev:()=>{week--;calendar();},next:()=>{week++;calendar();},today:()=>{week=0;calendar();},
  join:()=>upload(true),import:()=>upload(false),
  login:async()=>{await api('login',{});await refresh();render();},
  preview:()=>sync(true),confirm:()=>sync(false),
};
document.addEventListener('click',e=>{
  const btn=e.target.closest('button[data-action]');
  if (btn) busy(btn,()=>actions[btn.dataset.action](btn.dataset.id));
});
refresh().then(()=>{
  $('header button').innerHTML=icon('plus')+' Lên lịch';
  window.addEventListener('hashchange',render);
  render();
}).catch(e=>page.textContent='Không thể tải dữ liệu. '+e.message);
