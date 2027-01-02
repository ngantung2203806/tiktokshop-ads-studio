'use strict';

let postSession,postChoice='',postEvent='';
function openPostKit(video,event=''){
  postChoice=video;
  postEvent=event;
  go('post');
}
function leavePostKit(){
  if(postSession?.dirty&&!confirm('Bỏ các thay đổi chưa lưu trong bộ đăng?'))return false;
  clearTimeout(postSession?.timer);
  postSession=null;
  return true;
}
window.addEventListener('beforeunload',e=>{
  if(postSession?.dirty){e.preventDefault();e.returnValue=true;}
});

async function postKitPage(){
  const s=postSession={};
  const selected=postChoice,event=postEvent;
  postEvent='';
  page.innerHTML=sub('Đang mở video đã duyệt…');
  try{
    await refresh();
    if(postSession!==s)return;
    const clips=items('video').filter(v=>v.available);
    if(!clips.length){
      page.innerHTML=`<section class="stack">${title('Chuẩn bị bài đăng đầu tiên',tag('0 credit'))}
        <p>Thêm video vào thư viện, mở Kiểm tra AI rồi duyệt bản bạn muốn đăng.</p>
        <div class="actions">${link('#quality',icon('quality')+' Kiểm tra AI','primary')}${link('#library','Thư viện video')}</div></section>`;
      return;
    }
    const q=await api(selected?'post-kit?'+new URLSearchParams({video:selected}):'post-kit');
    if(postSession!==s)return;
    const video=clips.find(v=>v.id===q.video)||clips[0];
    s.video=video;
    postChoice=video.id;
    page.innerHTML=`<section class="kitPick">
      <label>Video trên máy<select id="kitVideo">${choose(Object.fromEntries(clips.map(v=>[v.id,
        v.code+' · '+v.title+' · '+v.duration_sec+'s'])),video.id)}</select></label>
      <div class="actions">${qualityButton(video.id)}${tag('0 credit')}</div></section>
      <div id="kitContent"></div>`;
    $('#kitVideo').onchange=e=>{
      const id=e.target.value;
      if(!leavePostKit()){e.target.value=video.id;return;}
      postChoice=id;
      postKitPage();
    };
    s.q=q.video?q:await api('post-kit?'+new URLSearchParams({video:video.id}));
    if(postSession!==s)return;
    if(!s.q.ready){
      $('#kitContent').innerHTML=`<section class="stack">${title('Chờ duyệt video',tag(s.q.code+'-'+s.q.variant))}
        <p>${esc(s.q.reason)}</p><div class="actions">${action('checkVideo',icon('quality')+' Mở kiểm tra',video.id,'primary')}</div></section>`;
      return;
    }
    renderPostKit(s,event);
  }catch(e){
    if(postSession===s)page.innerHTML=`<section class="stack"><p class="warning">${esc(e.message)}</p>
      ${action('openPostKit','Chọn video khác')}</section>`;
  }
}

function kitEvents(s,selected){
  const options={'':'Chưa gắn lịch'};
  for(const event of s.q.events)options[event.id]=dateHour(event.at)+' · '+event.title;
  $('#kitEvent').innerHTML=choose(options,selected);
}

function renderPostKit(s,requested){
  const q=s.q;
  const strip='/api/quality/strip?'+new URLSearchParams({video:q.video,token:q.token});
  $('#kitContent').innerHTML=`<div class="kitGrid">
    <section class="kitCover">
      ${title('Ảnh bìa',tag(q.code+'-'+q.variant))}
      <div class="kitPicture"><img id="kitImage" alt="Ảnh bìa lấy từ video đã duyệt"></div>
      <div class="row"><label for="kitPosition">Chọn khung hình</label><output id="kitTime" for="kitPosition"></output></div>
      <input id="kitPosition" type="range" min="0" max="${q.maxMs}" step="1" value="${q.coverMs}">
      <div class="qualityTimeline kitFrames"><img src="${esc(strip)}" alt="Khung hình gợi ý">
        <div>${q.times.map(t=>action('kitFrame',`<span class="sr">Chọn ảnh tại ${formatTime(t/1000)}</span>`,t)).join('')}</div></div>
      ${sub('Bấm vào một hình hoặc kéo thanh trượt để chọn ảnh bìa.')}
      <div id="kitCoverError" class="warning" hidden></div>
    </section>
    <div class="stack kitEditor">
      <section class="stack">
        <div class="row"><div><h2>${esc(q.name)}</h2>${sub('Đã duyệt · '+s.video.width+' × '+s.video.height+' · '+s.video.duration_sec+' giây')}</div>
          <span class="tag" id="kitStatus"></span></div>
        ${q.flags?`<p class="warning">Bạn đã duyệt video có ${q.flags} cảnh báo. Xem kỹ lại trước khi đăng.</p>`:''}
        ${q.stale?'<p class="warning" id="kitStale">Kết quả duyệt hoặc lịch đã thay đổi. Hãy xem lại nội dung và lưu bản nháp mới.</p>':''}
        <div><div class="actions kitIdeas">${q.ideas.map((idea,i)=>action('kitIdea',esc(idea.label),i)).join('')}</div>
          <label><span class="row">Caption <small id="kitLength"></small></span>
            <textarea id="kitCaption" maxlength="1200" rows="5">${esc(q.caption)}</textarea></label></div>
        <div><div class="row"><label for="kitTags">Hashtag</label>${action('kitSuggestTags','Dùng gợi ý','','plain')}</div>
          <input type="text" id="kitTags" maxlength="600" value="${esc(q.tags)}" placeholder="#TikTokShop">
          ${sub('Cách nhau bằng dấu cách. Studio thêm dấu # và bỏ thẻ trùng khi lưu.')}</div>
        <div class="actions">${action('kitCopy',icon('copy')+' Sao chép caption và hashtag')}
          ${action('kitSave','Lưu bản nháp')}</div>
      </section>
      <section class="stack">
        <div class="row kitSchedule"><label>Lịch đăng · Giờ Việt Nam<select id="kitEvent"></select></label>
          ${action('kitPlan',icon('plus')+' Tạo lịch')}</div>
        <div class="kitDownload"><div><h3>Gói tải về</h3><p id="kitFiles" class="muted"></p></div>
          ${action('kitExport',icon('download')+' Tải bộ đăng ZIP','','primary')}</div>
        <p class="muted">Studio chỉ chuẩn bị tệp trên máy. Khi đăng, gắn đúng sản phẩm và bật <b>“Nội dung do AI tạo”</b>.</p>
      </section>
      <p class="warning" id="kitError" role="alert" hidden></p>
    </div></div>`;
  kitEvents(s,q.event);
  $('#kitCaption').oninput=$('#kitTags').oninput=$('#kitEvent').onchange=()=>updateKit(s,true);
  $('#kitPosition').oninput=()=>updateCover(s,true);
  updateKit(s);
  updateCover(s,false);
  if(requested){
    if(q.events.some(e=>e.id===requested)){
      $('#kitEvent').value=requested;
      updateKit(s,requested!==q.event);
    }else{
      $('#kitEvent').value='';
      updateKit(s,!!q.event);
      kitError('Lịch này không khớp video và kịch bản đã duyệt. Hãy chọn lại lịch.');
    }
  }
}

function kitError(message){
  const box=$('#kitError');
  box.hidden=!message;
  box.textContent=message;
}
function updateKit(s,dirty=false){
  if(dirty){s.dirty=true;kitError('');}
  $('#kitStatus').textContent=s.dirty?'Chưa lưu':s.q.saved?'Đã lưu trên máy':'Bản nháp';
  const text=$('#kitCaption').value;
  $('#kitLength').textContent=text.length+' / 1.200';
  document.querySelectorAll('[data-action=kitIdea]').forEach(b=>
    b.setAttribute('aria-pressed',String(text===s.q.ideas[Number(b.dataset.id)].caption)));
  $('#kitFiles').textContent='MP4 · Ảnh bìa JPG · Caption và hashtag · Hướng dẫn'+
    ($('#kitEvent').value?' · Lịch ICS':'');
}
function updateCover(s,changed){
  const t=Number($('#kitPosition').value);
  if(changed)updateKit(s,true);
  $('#kitTime').textContent=formatTime(t/1000);
  document.querySelectorAll('[data-action=kitFrame]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.id===t)));
  clearTimeout(s.timer);
  const image=$('#kitImage'),error=$('#kitCoverError');
  image.classList.add('loading');
  error.hidden=true;
  s.timer=setTimeout(()=>{
    const src='/api/post-kit/cover?'+new URLSearchParams({video:s.q.video,token:s.q.token,at:t});
    image.onload=()=>image.classList.remove('loading');
    image.onerror=()=>{
      error.hidden=false;
      error.textContent='Chưa lấy được ảnh bìa. Thử mốc khác hoặc kiểm tra lại kết quả duyệt.';
    };
    image.src=src;
  },changed?200:0);
}

function kitPayload(s,op){
  const q=s.q,event=$('#kitEvent').value;
  return {op,video:q.video,version:q.version,token:q.token,caption:$('#kitCaption').value,tags:$('#kitTags').value,
    coverMs:Number($('#kitPosition').value),event,eventVersion:q.events.find(e=>e.id===event)?.modified||''};
}
async function kitSubmit(op){
  const s=postSession;
  if(s.busy)return;
  s.busy=true;
  kitError('');
  const fields=page.querySelectorAll('#kitContent input,#kitContent textarea,#kitContent select,#kitContent button,#kitVideo');
  fields.forEach(el=>el.disabled=true);
  try{
    if(op==='copy'){
      const {text}=await api('post-kit',kitPayload(s,'copy'));
      if(s!==postSession)return;
      await navigator.clipboard.writeText(text);
      say('Đã sao chép caption và hashtag.');
      return;
    }
    if(!s.q.saved||s.dirty||op==='save'){
      const payload=kitPayload(s,'save');
      const saved=await api('post-kit',payload);
      if(s!==postSession)return;
      Object.assign(s.q,saved,{saved:true,event:payload.event});
      $('#kitCaption').value=saved.caption;
      $('#kitTags').value=saved.tags;
      $('#kitStale')?.remove();
      s.dirty=false;
      updateKit(s);
    }
    if(op==='save'){say('Đã lưu bản nháp trên máy.');return;}
    const response=await fetch('/api/post-kit.zip?'+new URLSearchParams({video:s.q.video,version:s.q.version}));
    if(!response.ok)throw Error((await response.json()).error);
    const url=URL.createObjectURL(await response.blob());
    const a=document.createElement('a');
    a.href=url;
    a.download=s.q.code+'-'+s.q.variant+'-Bo-dang.zip';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
    say('Đã chuẩn bị bộ đăng. Video chưa được đăng lên TikTok.');
  }catch(e){
    if(s===postSession)kitError(e.message);
  }finally{
    s.busy=false;
    fields.forEach(el=>el.disabled=false);
  }
}
function planForKit(){
  const s=postSession,q=s.q;
  schedule({video:q.video,code:q.code,title:s.video.title,variant:q.variant,
    mode:q.ending||s.video.duration_sec<=10.5?'photo':s.video.height<=640?'full':'hd'},saved=>{
    if(postSession!==s)return;
    if(saved.status!=='planned'||saved.video!==q.video||saved.variant!==q.variant){
      say('Đã lưu lịch riêng. Bộ đăng chỉ nhận lịch chờ đăng đúng video và kịch bản.');
      return;
    }
    q.events.push(saved);
    kitEvents(s,saved.id);
    updateKit(s,true);
    say('Đã lưu lịch. Lịch này được chọn cho bộ đăng.');
  });
}
const postKitActions={
  openPostKit:id=>openPostKit(id),
  kitFromEvent:id=>openPostKit(findRow(id).video,id),
  kitFrame:t=>{$('#kitPosition').value=t;updateCover(postSession,true);},
  kitIdea:i=>{$('#kitCaption').value=postSession.q.ideas[i].caption;updateKit(postSession,true);},
  kitSuggestTags:()=>{$('#kitTags').value=postSession.q.suggestedTags;updateKit(postSession,true);},
  kitSave:()=>kitSubmit('save'),kitCopy:()=>kitSubmit('copy'),kitExport:()=>kitSubmit('export'),
  kitPlan:planForKit,
};
