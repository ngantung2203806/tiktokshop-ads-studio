'use strict';

const qualityButton=id=>id?action('checkVideo',icon('quality')+' Kiểm tra AI',id):'';
const qualityStages={waiting:'Đang chờ',decode:'Đọc khung hình',motion:'Đo chuyển động và độ nét',
  face:'Kiểm tra khuôn mặt',product:'Đối chiếu ảnh sản phẩm'};
const reviewLabels={approved:'Đã duyệt',fix:'Cần sửa','':'Chờ bạn duyệt'};
const checkLabels={ok:'Chưa thấy lỗi',review:'Xem lại',partial:'Chưa đủ dữ liệu',na:'Không áp dụng'};
const formatTime=t=>Number(t).toLocaleString('vi-VN',{minimumFractionDigits:2,maximumFractionDigits:2})+'s';
let qualitySelection='',qualityVariant='',qualitySession;

function openQuality(id,variant=''){
  if(modal.open)modal.close();
  qualitySelection=id;
  qualityVariant=variant;
  go('quality');
}

function stopQualityView(){
  clearTimeout(qualitySession?.timer);
  $('#qualityPlayer')?.pause();
  qualitySession=null;
}

async function inspectBeforeSchedule(fields){
  const box=$('#eventQuality'),video=fields.video.value,variant=fields.variant.value;
  box.hidden=true;
  if(!items('video').some(v=>v.id===video&&v.available))return;
  let message='Chưa đọc được báo cáo trên máy.',ok=false;
  try{
    const q=await api('quality?'+new URLSearchParams({video,variant})),r=q.report;
    ok=r?.decision==='approved';
    message=q.stage?'Đang kiểm tra video.':q.stale?'Báo cáo chưa khớp với bộ ảnh hoặc kịch bản này.':
      !r?'Video chưa được kiểm tra.':reviewLabels[r.decision]+' · '+(r.flags?r.flags+' cảnh báo':checkLabels[r.verdict]);
  }catch{}
  if(!box.isConnected||video!==fields.video.value||variant!==fields.variant.value)return;
  box.hidden=false;
  box.className=ok?'row qualityApproved':'row warning';
  box.innerHTML=`<b>${esc(message)}</b>`+action('qualityFromEvent','Xem kiểm tra',video,'plain');
}

async function qualityPage(){
  const session=qualitySession={request:0};
  const rows=items('video').filter(v=>v.available);
  const video=rows.find(v=>v.id===qualitySelection)||rows[0],variant=qualityVariant;
  qualityVariant='';
  const add=action('importQuality',icon('plus')+' Thêm MP4','','primary');
  page.innerHTML=`<section class="qualitySetup">
    <div class="row"><div class="actions"><span class="symbol">${icon('quality')}</span>
      <h2>Kiểm tra trước khi đăng</h2>${tag('0 credit')}</div>
      <label class="tick"><input type="checkbox" id="autoQuality" disabled> Tự quét bản 15 giây sau khi xuất</label>
    </div>
    ${video?`<div class="qualityPick">
      <label>Video trên máy<select id="qualityVideo">${choose(Object.fromEntries(rows.map(v=>[v.id,
        v.code+' · '+v.title+' · '+v.duration_sec+'s'])),video.id)}</select></label>
      <label>Kịch bản<select id="qualityVariant" disabled>${choose(Object.fromEntries(variantNames.map(v=>[v,v])),variant)}</select></label>
      <label class="tick" id="qualityCard" hidden><input type="checkbox" id="qualityEnding"> Bỏ qua 5 giây ảnh kết</label>
      ${action('importQuality',icon('plus')+' Thêm MP4')}
    </div>`:`<div class="qualityEmpty"><h3>Chọn video đầu tiên để đối chiếu với ảnh sản phẩm</h3>
      ${sub('Thêm MP4 dọc 9:16 từ máy hoặc xuất video từ Hàng đợi. Studio sẽ đánh dấu những đoạn cần xem lại.')}
      <div class="actions">${add}${link('#queue','Hàng đợi')}</div></div>`}
    <div id="qualityInstall"></div></section>
    <div class="qualityGrid" id="qualityBody"></div>`;
  const auto=$('#autoQuality');
  auto.onchange=async()=>{
    auto.disabled=true;
    try{
      const data=await api('quality',{op:'auto',enabled:auto.checked});
      auto.checked=data.auto;
      say(data.auto?'Sẽ quét các bản 15 giây mới trên máy.':'Đã tắt tự quét.');
    }catch(e){auto.checked=!auto.checked;say(e.message);}
    finally{auto.disabled=false;}
  };
  try{
    const options=await api('quality');
    if(session!==qualitySession)return;
    auto.checked=options.auto;
    auto.disabled=false;
    if(!options.models.clip||!options.models.face){
      $('#qualityInstall').innerHTML=`<p class="warning">Thiếu ${[!options.models.clip?'CLIP':'',!options.models.face?'YuNet':''].filter(Boolean).join(' và ')}.
        Chạy <b>SetupVideoQuality.cmd</b> rồi mở lại Studio để dùng đủ các kiểm tra AI. Các phép đo còn lại vẫn dùng được.</p>`;
    }
    if(!video)return;
    const select=$('#qualityVideo');
    select.onchange=()=>chooseQuality(session,rows.find(v=>v.id===select.value));
    chooseQuality(session,rows.find(v=>v.id===select.value),select.value===video.id?variant:'');
  }catch(e){if(session===qualitySession)say(e.message);}
}

function chooseQuality(session,video,variant){
  clearTimeout(session.timer);
  qualitySelection=video.id;
  session.video=video;
  const picker=$('#qualityVariant'),card=$('#qualityEnding');
  $('#qualityCard').hidden=Math.abs(video.duration_sec-15)>.5;
  picker.disabled=card.disabled=true;
  $('#qualityBody').innerHTML=`<section class="qualityPreview">
    <div class="row"><b>${esc(video.code)} · ${video.width} × ${video.height}</b>
      <select id="qualitySpeed" aria-label="Tốc độ phát"><option value="1">1×</option><option value=".5">0,5×</option>
        <option value=".25">0,25×</option></select></div>
    <video id="qualityPlayer" controls playsinline preload="metadata" aria-label="${esc(video.title)}"
      src="/api/video/${video.id}?play=1"></video>
    <div id="qualityRefs"></div></section>
    <section id="qualityReport" class="stack">${sub('Đang mở báo cáo…')}</section>`;
  $('#qualitySpeed').onchange=e=>$('#qualityPlayer').playbackRate=Number(e.target.value);
  picker.onchange=card.onchange=()=>loadQuality(session,{variant:picker.value,ending:Number(card.checked)});
  loadQuality(session,variant?{variant}:{});
}

async function loadQuality(session,params={},command=null){
  const request=++session.request,video=session.video.id;
  clearTimeout(session.timer);
  const live=()=>session===qualitySession&&request===session.request;
  const picker=$('#qualityVariant'),card=$('#qualityEnding');
  session.data=null;
  picker.disabled=card.disabled=true;
  try{
    const q=command?await api('quality',command):await api('quality?'+new URLSearchParams({video,...params}));
    if(!live())return;
    session.data=q;
    picker.disabled=card.disabled=!!q.stage;
    picker.value=q.variant;
    card.checked=q.ending;
    if(session.refs!==q.photos.join()||session.refVideo!==video||!$('#qualityRefs').childElementCount){
      session.refs=q.photos.join();
      session.refVideo=video;
      $('#qualityRefs').innerHTML=`<b>Ảnh đối chiếu · ${q.photos.length}</b><div class="qualityPhotos">${q.photos.map((name,i)=>
        `<button type="button" data-action="qualityPhoto" data-id="${i}" aria-label="Xem ảnh ${i+1}"><img
        src="${esc(imageURL(session.video.code,name))}" alt=""></button>`).join('')}</div>`;
    }
    $('#qualityReport').innerHTML=qualityReport(q);
    if(q.stage)session.timer=setTimeout(()=>loadQuality(session),900);
  }catch(e){
    if(live())$('#qualityReport').innerHTML=`<p class="warning">${esc(e.message)}</p>${action('reloadQuality','Tải lại báo cáo')}`;
  }
}

function qualityReport(q){
  const r=q.report;
  if(q.stage)return `<h2>${q.paused&&q.stage==='waiting'?'Đã tạm dừng':qualityStages[q.stage]}…</h2>
    <progress aria-label="Đang phân tích"></progress>
    ${sub('Xử lý trên máy. Bạn có thể dùng mục khác trong lúc chờ. Giữ máy chủ Studio chạy.')}
    ${q.paused?link('#budget','Mở Ngân sách'):''}`;
  const scan=action('scanQuality',icon('quality')+(r?' Quét lại':' Quét video'),'',r?'':'primary');
  if(!r)return `<div class="stack">
    ${q.error||q.stale?`<p class="warning">${esc(q.error||'Báo cáo cũ không khớp với lựa chọn này. Kiểm tra lại ảnh và kịch bản trước khi quét.')}</p>`:''}
    ${title('Đối chiếu video với ảnh gốc')}
    ${sub('Chọn đúng kịch bản A–E. Nếu Studio đã ghép ảnh tĩnh ở cuối, hãy bỏ qua 5 giây đó để tránh cảnh báo đứng hình.')}
    <ul class="qualityHelp">
      <li>So kiểu dáng và màu với ${q.photos.length} ảnh sản phẩm.</li>
      <li>Kiểm tra tỷ lệ trên mặt và những thay đổi bất thường.</li>
      <li>Tìm đoạn đứng hình, giật, chớp sáng hoặc thiếu chi tiết.</li>
      <li>Đọc độ phân giải, tốc độ khung hình và rãnh âm thanh.</li>
    </ul>
    <div class="actions">${scan}${tag('Trên máy · 0 credit')}</div>
    ${sub('Chỉ quét các khung hình mẫu. Bạn là người quyết định duyệt video.')}
  </div>`;
  const flags=r.checks.flatMap(c=>c.issues.map(i=>({...i,title:c.title}))).sort((a,b)=>a.at-b.at);
  const headline=r.flags?r.flags+' cảnh báo cần xem lại':r.verdict==='ok'?'Chưa thấy lỗi trên mẫu':'Cần kiểm tra thêm bằng mắt';
  const timeline=`<div class="qualityTimeline">
    <img alt="Các khung hình theo thứ tự thời gian" src="/api/quality/strip?${new URLSearchParams({video:q.video,token:r.token})}">
    <div>${r.times.map(t=>action('qualitySeek',`<span class="sr">Đến ${formatTime(t)}</span>`,t)).join('')}</div>
    </div><div class="row"><small>0s</small><small>Chọn hình để xem</small><small>${formatTime(r.times.at(-1))}</small></div>`;
  return `<div class="row"><div><h2>${headline}</h2>
      ${sub(`${r.samples} khung · ${r.seconds}s đã quét${q.ending?' · Bỏ qua ảnh kết':''} · ${new Date(r.created).toLocaleString('vi-VN')}`)}
    </div>${scan}</div>
    <div>${timeline}</div>
    ${flags.length?`<div class="qualityFlags">${flags.map(i=>action('qualitySeek',
      `<strong>${formatTime(i.at)}${i.until!==null?' – '+formatTime(i.until):''}</strong>
      <span>${esc(i.title)} · ${esc(i.message)}</span>`,i.at)).join('')}</div>`:''}
    <div class="qualityChecks">${r.checks.map(c=>`<div class="qualityCheck ${c.state}">
      <div class="row"><b>${esc(c.title)}</b>${tag(checkLabels[c.state])}</div>${sub(esc(c.summary))}</div>`).join('')}</div>
    <div class="qualityDecision">
      ${title('Duyệt video',tag(reviewLabels[r.decision]))}
      ${sub('Xem toàn bộ video trước khi duyệt. AI có thể bỏ sót lỗi hoặc nhầm khi góc quay và ánh sáng thay đổi.')}
      <label><span class="sr">Ghi chú khi duyệt</span><textarea id="qualityNote" rows="2" maxlength="500"
        placeholder="Ghi chú khi duyệt…">${esc(r.note)}</textarea></label>
      <div class="actions">${action('decideQuality',icon('check')+' Duyệt video','approved','primary')}
        ${action('decideQuality','Cần sửa','fix')}
        ${r.decision?action('decideQuality','Huỷ quyết định','','plain'):''}
        ${r.decision==='approved'?action('openPostKit',icon('post')+' Chuẩn bị đăng',q.video)+
          action('qualitySchedule',icon('calendar')+' Lên lịch'):''}</div>
    </div>`;
}

function sendReview(op,extra={}){
  const s=qualitySession,q=s?.data;
  if(!q||q.stage)return;
  if(op==='scan'&&q.previous&&!confirm('Quét lại sẽ thay thế báo cáo, ghi chú và kết quả duyệt trước. Tiếp tục?'))return;
  return loadQuality(s,{}, {op,video:q.video,revision:q.revision,variant:q.variant,ending:q.ending,previous:q.previous,...extra});
}

const qualityActions={
  importQuality:()=>upload(false,true),
  checkVideo:async id=>{await refresh();openQuality(id);},
  qualityFromEvent:id=>{
    if(confirm('Đóng biểu mẫu và mở báo cáo? Những thay đổi chưa lưu trong lịch sẽ mất.'))
      openQuality(id,$('#event').elements.variant.value);
  },
  reloadQuality:()=>loadQuality(qualitySession),
  scanQuality:()=>sendReview('scan'),
  decideQuality:decision=>sendReview('decide',{decision,token:qualitySession.data.report.token,note:$('#qualityNote').value}),
  qualitySchedule:()=>{
    const {video:v,data:q}=qualitySession;
    schedule({title:v.title,code:v.code,variant:q.variant,video:v.id});
  },
  qualityPhoto:i=>{
    const {video:v,data:q}=qualitySession;
    popup('Ảnh đối chiếu · '+esc(v.code),`<img class="bigPhoto" alt="Ảnh sản phẩm" src="${esc(imageURL(v.code,q.photos[i]))}">`);
  },
  qualitySeek:at=>{
    const player=$('#qualityPlayer');
    player.pause();
    player.currentTime=Number(at);
    if(player.getBoundingClientRect().top<0)player.scrollIntoView({block:'center'});
  },
};
