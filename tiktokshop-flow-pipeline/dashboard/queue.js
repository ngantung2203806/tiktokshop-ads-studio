'use strict';
let board, queueSeed;
const queueLabels={ready:'Chờ tạo',waiting:'Chờ MP4',attached:'Chờ hậu kỳ',processing:'Đang dựng',
  review:'Cần kiểm tra',failed:'Lỗi hậu kỳ',done:'Hoàn tất'};
const clipName=r=>r.code+'-'+r.variant;
const canAttach=r=>['ready','review','failed'].includes(r.state)&&!r.attached&&!r.outputs.full;
const queueItem=id=>board.data.rows.find(r=>r.id===id);
function stopQueueView(){
  clearTimeout(board?.timer);
  board=null;
}
async function queuePage(){
  const seed=queueSeed;
  queueSeed=null;
  const session=board={version:0};
  page.innerHTML=sub('Đang mở hàng đợi…');
  try{
    const data=await api('queue');
    const known=new Set(items('video').map(v=>v.id));
    if(data.rows.some(r=>Object.values(r.outputs).some(id=>!known.has(id))))await refresh();
    if(board!==session)return;
    queueLayout(seed,data);
    showQueue(data);
  }catch(e){if(board===session)page.textContent=e.message;}
}

function queueLayout(seed,data){
  const catalog=state.products.filter(p=>p.ready);
  const chosen=seed?.codes||[sel.code];
  const speakers=state.voice.speakers.map((v,i)=>`<option value="${i}">${esc(v)}</option>`).join('');
  page.innerHTML=`<section id="queueOverview" aria-label="Tiến độ sản xuất"></section>
    <div class="queueGrid"><section class="queueSetup">
      <details ${seed||!data.rows.length||innerWidth>840?'open':''}>
        <summary>Lập lô video</summary>
        <form id="queueForm" class="stack">
          <div class="row"><b>Sản phẩm</b>${action('queueFolder',icon('upload')+' Nhập thư mục','','plain')}</div>
          ${catalog.length>4?'<input type="search" id="queueSkuSearch" placeholder="Tìm sản phẩm…" aria-label="Tìm sản phẩm">':''}
          <label class="tick"><input type="checkbox" id="queueAll"> Chọn tất cả <small id="queueCount"></small></label>
          <div class="queueCatalog">${catalog.map(p=>`<label class="tick" title="${esc(p.name)}">
            <input type="checkbox" name="codes" value="${p.code}" ${chosen.includes(p.code)?'checked':''}>
            <img alt="" loading="lazy" src="/api/photo/${p.code}">
            <span><strong>${p.code}</strong><small>${esc(p.name)}</small></span>
          </label>`).join('')}</div>
          <div class="row"><b>Kịch bản</b><button class="plain" type="button" id="queueFive">Cả 5 bản</button></div>
          <div class="queueLetters">${variantNames.map(v=>`<label><input type="checkbox" name="variants" value="${v}"
            ${!seed?.variant||seed.variant==='ALL'||seed.variant===v?'checked':''}><span>${v}</span></label>`).join('')}</div>
          <label>Giọng đọc và phụ đề<select name="speaker" ${state.voice.available?'':'disabled'}>
            <option value="">Giữ âm thanh gốc</option>${speakers}</select></label>
          ${sub(state.voice.available?'Chọn giọng để lồng tiếng và chèn phụ đề. Bản D luôn giữ ASMR.':'Chạy SetupVoiceVI.cmd để thêm giọng đọc.')}
          <details class="queueOptions"><summary>Tuỳ chọn khi nhận video</summary>
            <label class="tick"><input type="checkbox" name="repair" checked> Xử lý dấu sao khi nhận diện chắc chắn</label>
            <label class="tick"><input type="checkbox" name="auto"> Tự nhận một MP4 mới từ Downloads</label>
            ${sub('Chỉ bật khi tải một tệp theo mẫu tên Flow. Studio không xác minh được nội dung qua tên tệp.')}
          </details>
          <div class="hint" id="queueCost"></div>
          <button class="primary" type="submit">${icon('plus')} Thêm vào hàng đợi</button>
        </form>
      </details>
    </section>
    <section class="queueList">
      <div class="row"><h2>Danh sách video</h2><div class="actions" id="queueControls"></div></div>
      <div class="filters"><input type="search" id="queueSearch" placeholder="Tìm mã hoặc kịch bản…" aria-label="Tìm video trong hàng đợi">
        <select id="queueFilter" aria-label="Lọc trạng thái">${choose({'':'Mọi trạng thái',...queueLabels},'')}</select>
      </div>
      <div class="row queueFiles">${action('queueUpload',icon('upload')+' Gắn nhiều MP4','','plain')}
        <small>MP4 gốc · 360 × 640 · 10 giây</small></div>
      <div id="queueRows"></div>
      <div class="queueFoot">${sub('Studio chỉ chuẩn bị bản nháp. Bạn kiểm tra giá và bấm Tạo trên Google Flow.')}
        ${sub('Giữ máy chủ mở khi hậu kỳ. Xem lại video và bật “Nội dung do AI tạo” khi đăng.')}</div>
    </section></div>`;
  const form=$('#queueForm'),all=$('#queueAll'),boxes=[...form.querySelectorAll('[name=codes]')];
  const visible=()=>boxes.filter(b=>!b.closest('label').hidden);
  const values=()=>{
    const fields=new FormData(form);
    return {codes:fields.getAll('codes'),variants:fields.getAll('variants'),speaker:fields.get('speaker')?Number(fields.get('speaker')):null,
      repair:fields.has('repair'),auto:fields.has('auto')};
  };
  board.cost=()=>{
    const {codes,variants}=values();
    const keys=new Set(board.data.rows.map(clipName));
    const count=total(codes,c=>variants.filter(v=>!keys.has(c+'-'+v)).length);
    const skipped=codes.length*variants.length-count;
    const list=visible();
    all.checked=!!list.length&&list.every(b=>b.checked);
    all.indeterminate=!all.checked&&list.some(b=>b.checked);
    $('#queueCount').textContent='· Đã chọn '+codes.length;
    $('#queueCost').innerHTML=`<b>${count} video mới · ~${count*state.prices.photo} credit</b>
      ${sub(skipped?'Bỏ qua '+skipped+' lượt đã có trong hàng đợi.':'10 giây 360p trên Flow + 5 giây ảnh kết trên máy.') }`;
    form.querySelector('[type=submit]').disabled=!count;
  };
  form.onchange=board.cost;
  all.onchange=()=>visible().forEach(b=>b.checked=all.checked);
  $('#queueFive').onclick=()=>{form.querySelectorAll('[name=variants]').forEach(b=>b.checked=true);board.cost();};
  if($('#queueSkuSearch'))$('#queueSkuSearch').oninput=e=>{
    for(const b of boxes){
      const label=b.closest('label');
      label.hidden=!label.textContent.toLowerCase().includes(e.target.value.toLowerCase().trim());
    }
    board.cost();
  };
  form.onsubmit=async e=>{
    await submit(e,async()=>{
      form.inert=true;
      const result=await queueCommand('add',values());
      say('Đã thêm '+result.added+' video · Bỏ qua '+result.skipped+' lượt trùng.');
      if(form.isConnected){
        $('#queueFilter').value=$('#queueSearch').value='';
        drawQueue();
        if(innerWidth<=840)form.closest('details').open=false;
      }
    });
    form.inert=false;
    if(form.isConnected)board.cost();
  };
  $('#queueFilter').onchange=$('#queueSearch').oninput=drawQueue;
}

async function queueCommand(op,fields={}){
  const session=board,version=++session.version;
  clearTimeout(session.timer);
  try{
    const data=op==='start'?await prepareOnce('queue',{op,...fields}):await api('queue',op?{op,...fields}:undefined);
    if(session===board&&version===session.version){
      if(data.rows.some(r=>r.state==='done'&&queueItem(r.id)?.state!=='done'))await refresh();
      if(session===board&&version===session.version)showQueue(data);
    }
    return data;
  }catch(e){
    if(session===board&&version===session.version)pollQueue(1800);
    throw e;
  }
}
function pollQueue(delay){
  clearTimeout(board.timer);
  board.timer=setTimeout(()=>queueCommand().catch(e=>say(e.message)),delay);
}
function showQueue(data){
  const {rows,running,pausing,quick,estimated}=data;
  const signature=JSON.stringify(data);
  pollQueue(quick||running?1500:6000);
  if(board.signature===signature)return;
  board.signature=signature;
  board.data=data;
  creditBar(data.budget);
  const count=s=>rows.filter(r=>r.state===s).length;
  const next=rows.find(r=>r.state==='ready');
  const pending=count('attached'),done=count('done'),review=count('review')+count('failed');
  const blocked=outOfBudget(data.budget);
  $('#queueOverview').innerHTML=`<div><div class="row"><strong>${done} / ${rows.length} video</strong><small>Hoàn tất</small></div>
    <progress class="photo" max="${rows.length||1}" value="${done}" aria-label="Video hoàn tất"></progress>
    <small>${new Set(rows.map(r=>r.code)).size} sản phẩm · ${review} cần kiểm tra</small></div>
    <div><span>Chờ tạo</span><strong>${count('ready')}</strong></div>
    <div><span>Chờ hậu kỳ</span><strong>${pending}</strong></div>
    <div><span>Credit dự kiến</span><strong>${estimated}</strong><small>Cho lượt chưa có MP4</small></div>`;
  $('#queueControls').innerHTML=data.budget.paused?tag('Đã tạm dừng'):
    running?(pausing?tag('Sẽ dừng sau video này'):action('queuePause','Dừng sau video này')):
    quick?link('#quick',icon('quick')+' Về Tạo nhanh','primary'):
    (pending?action('queueRun','Hậu kỳ '+pending+' MP4','','primary'):'')+
    (next?(blocked?link('#budget','Kiểm tra giới hạn'):action('queueStart',icon('quick')+' Chuẩn bị '+clipName(next),next.id,pending?'':'primary')):'');
  board.cost();
  drawQueue();
}
function drawQueue(){
  const {rows}=board.data,names=products(true);
  const term=$('#queueSearch').value.toLowerCase().trim(),filter=$('#queueFilter').value;
  const result=rows.filter(r=>(!filter||filter===r.state)&&
    [clipName(r),r.title,names[r.code]].join(' ').toLowerCase().includes(term));
  const list=$('#queueRows');
  if(!result.length){
    list.innerHTML=`<div class="empty">${icon('queue')}<div><b>${rows.length?'Không có lượt phù hợp':'Chưa có video trong hàng đợi'}</b>
      ${sub(rows.length?'Thử đổi bộ lọc hoặc từ khoá.':'Chọn sản phẩm và kịch bản, sau đó bấm Thêm vào hàng đợi.')}</div></div>`;
    return;
  }
  // Keep thumbnails and keyboard focus in unchanged rows while the active job advances.
  while(list.children.length>result.length)list.lastElementChild.remove();
  result.forEach((r,i)=>{
    const signature=JSON.stringify(r);
    if(list.children[i]?.queueSignature===signature)return;
    const file=r.outputs.voice||r.outputs.ending;
    const button=file?link('/api/video/'+file,icon('download')+' 15s'):
      canAttach(r)?action('queueUpload','Gắn MP4',r.id):
      r.state==='waiting'?link('#quick','Mở lượt'):'';
    const subtitle=r.state==='processing'?quickStages[r.stage]:r.error||
      (r.variant==='D'?'ASMR':r.speaker===null?'Âm gốc':'Giọng '+state.voice.speakers[r.speaker].split(' · ')[0]+' + phụ đề');
    const html=`<div class="entry queueRow" data-state="${r.state}">
      <img alt="" loading="lazy" src="/api/photo/${r.code}">
      <div class="grow"><b>${clipName(r)}</b> <span class="badge ${r.state}">${queueLabels[r.state]}</span>
        <div>${esc(r.title)}</div>
        ${r.code.startsWith('P')?`<small>${esc(names[r.code])}</small><br>`:''}
        <small>${esc(subtitle)}${r.retries?' · Đã thử phục hồi':''}${r.warnings.length?' · Xem cảnh báo':''}</small></div>
      <div class="actions">${button}${action('queueInfo','Chi tiết',r.id,'plain')}</div>
    </div>`;
    if(list.children[i])list.children[i].outerHTML=html;
    else list.insertAdjacentHTML('beforeend',html);
    list.children[i].queueSignature=signature;
  });
}

function queueInfo(id){
  const r=queueItem(id),active=['waiting','processing'].includes(r.state);
  const {quick,running}=board.data;
  const downloads={original:'Gốc 360p',full:'1080p · 10s',ending:'1080p · 15s',voice:'15s có giọng'};
  popup(clipName(r)+' · '+queueLabels[r.state],`<div class="stack"><h3>${esc(r.title)}</h3>
    ${sub(esc(products(true)[r.code])+' · '+r.estimate+' credit dự kiến nếu cần tạo mới')}
    ${sub((r.auto?'Tự nhận MP4':'Chọn MP4 thủ công')+' · '+(r.repair?'Kiểm tra dấu sao':'Giữ nguyên góc'))}
    ${r.error?`<p class="warning">${esc(r.error)}</p>`:''}${warnings(r)}
    <div class="actions">${Object.entries(r.outputs).map(([kind,file])=>link('/api/video/'+file,icon('download')+downloads[kind])).join('')}
      ${qualityButton(r.outputs.voice||r.outputs.ending||r.outputs.full)}</div>
    <div class="actions">
      ${r.state==='ready'&&!running&&!quick&&!outOfBudget(board.data.budget)?action('queueStart','Chuẩn bị lượt này',id,'primary'):''}
      ${r.run&&!active?action('creditSettle','Đối soát credit',r.run):''}
      ${['failed','review'].includes(r.state)?action('queueRetry',r.outputs.full?'Thử lại từ bản 1080p':'Cập nhật lượt',id,'primary'):''}
      ${action('queuePlan','Xem kịch bản',id)}
      ${!active&&!running&&r.state!=='done'?action('queueFirst','Ưu tiên',id):''}
      ${r.attached&&!active&&!r.outputs.full?action('queueDetach','Gỡ MP4',id):''}
      ${!active?action('queueRemove','Xoá khỏi hàng đợi',id,'plain danger'):''}
    </div></div>`);
}
async function editQueue(op,id,ask){
  if(ask&&!confirm(ask))return;
  await queueCommand(op,{id});
  modal.close();
}
const queueActions={
  queueScript:()=>{queueSeed={codes:[sel.code],variant:sel.variant};go('queue');},
  queuePlan:id=>{const {code,variant}=queueItem(id);modal.close();sel={code,variant,mode:'photo'};go('script');},
  queueInfo,queueFolder:()=>queueFolder(),queueUpload:id=>queueUpload(id),
  queueStart:async id=>{
    const {code,variant}=queueItem(id);
    await editQueue('start',id);
    sel={code,variant,mode:'photo'};
    go('quick');
  },
  queueRun:()=>queueCommand('run'),
  queuePause:()=>queueCommand('pause'),
  queueFirst:id=>editQueue('first',id),
  queueRetry:id=>editQueue('refresh',id,'Đã kiểm tra Flow và MP4 đã có? Dùng ảnh và lời hiện tại cho lượt này?'),
  queueDetach:id=>editQueue('detach',id,'Gỡ bản sao MP4 đang chờ? Tệp gốc trên máy được giữ lại.'),
  queueRemove:id=>editQueue('remove',id,'Xoá lượt và bản sao MP4 đang chờ? Video đã xuất trong thư viện được giữ lại.')
};

// Preview associations before copying any bytes. Submit sequentially so only one
// album or MP4 is in flight and a bad item cannot roll back completed imports.
function queueIntake(title,help,attrs,prepare,submitLabel,send,after){
  popup(title,`<form class="stack queueIntake" id="queueIntake">
    ${sub(help)}<input type="file" required id="queueInput" ${attrs}>
    <div id="queuePreview"></div><p id="queueReport" role="status"></p>
    <button type="submit" class="primary" disabled>${submitLabel}</button></form>`);
  const form=$('#queueIntake'),input=$('#queueInput'),preview=$('#queuePreview'),report=$('#queueReport');
  const button=form.querySelector('button');
  let list=[];
  input.onchange=()=>{
    list=prepare([...input.files]);
    preview.innerHTML=list.map((item,i)=>`<label class="tick">
      <input type="checkbox" value="${i}" ${item.problem?'disabled':'checked'}>
      <span>${esc(item.name)}<small>${esc(item.problem||item.note)}</small></span></label>`).join('');
    const count=list.filter(x=>!x.problem).length;
    report.textContent=list.length?count+' mục sẵn sàng · '+(list.length-count)+' mục bỏ qua':
      'Chưa tìm thấy tệp phù hợp. Mỗi sản phẩm cần một thư mục con chứa ảnh.';
    button.disabled=!count;
  };
  form.onsubmit=e=>submit(e,async()=>{
    const selected=[...preview.querySelectorAll(':checked')].map(box=>list[+box.value]);
    if(!selected.length)throw new Error('Chọn ít nhất một mục hợp lệ.');
    const results=[],errors=[];
    modal.inert=true;
    const stay=e=>e.preventDefault();
    modal.addEventListener('cancel',stay);
    try{
      for(const [i,item] of selected.entries()){
        report.textContent=`Đang xử lý ${i+1} / ${selected.length} · ${item.name}`;
        try{results.push(await send(item));}
        catch(err){errors.push(item.name+' · '+err.message);}
      }
      await after(results);
      const text=`Đã xử lý ${results.length} / ${selected.length} mục.`;
      if(errors.length){
        preview.innerHTML=errors.map(s=>`<p class="warning">${esc(s)}</p>`).join('');
        input.hidden=button.hidden=true;
        report.textContent=text;
      }else{modal.close();say(text);}
    }finally{
      modal.inert=false;
      modal.removeEventListener('cancel',stay);
    }
  });
}

function queueFolder(){
  queueIntake('Nhập nhiều sản phẩm',
    'Chọn thư mục cha. Mỗi thư mục con trực tiếp là tên một sản phẩm, chứa 1–6 ảnh JPG, PNG hoặc WebP. Ảnh đầu theo tên làm ảnh chính. Mỗi sản phẩm được lưu cùng 5 kịch bản A–E.',
    'webkitdirectory multiple',files=>{
      const groups=new Map();
      for(const file of files){
        const parts=file.webkitRelativePath.split('/');
        if(parts.length!==3||!/\.(png|jpe?g|webp)$/i.test(file.name))continue;
        if(!groups.has(parts[1]))groups.set(parts[1],[]);
        groups.get(parts[1]).push(file);
      }
      const taken=new Set(state.products.map(p=>p.name.toLowerCase()));
      return [...groups].map(([name,files])=>{
        files.sort((a,b)=>a.name.localeCompare(b.name,'vi',{numeric:true}));
        const problem=taken.has(name.toLowerCase())?'Tên đã có trong danh mục':
          files.length>6?'Quá 6 ảnh':files.some(f=>!f.size||f.size>12*1024**2)?'Mỗi ảnh tối đa 12 MB':'';
        return {name,files,problem,note:files.length+' ảnh · Ảnh chính '+files[0].name};
      });
    },'Tạo sản phẩm và kịch bản',item=>createProduct(item.name,item.files),async results=>{
      if(!results.length)return;
      await refresh();
      if(!board)return;
      const data=board.data,fields=$('#queueForm').elements;
      const options={speaker:fields.speaker.value,auto:fields.auto.checked,repair:fields.repair.checked};
      queueLayout({codes:results.map(r=>r.code),variant:'ALL'},data);
      const next=$('#queueForm').elements;
      next.speaker.value=options.speaker;
      next.auto.checked=options.auto;
      next.repair.checked=options.repair;
      board.signature=null;
      showQueue(data);
    });
}

function queueUpload(id){
  const target=id&&queueItem(id);
  queueIntake(target?'Gắn MP4 cho '+clipName(target):'Gắn nhiều MP4',
    (target?'Kiểm tra đúng video cho lượt này.':'Đặt tên theo mã và kịch bản, ví dụ S05-A.mp4 hoặc P001-B.mp4. Kiểm tra từng cặp bên dưới.')+
    ' Dùng video gốc 360 × 640 dài 10 giây, tối đa 500 MB. Sau khi gắn, bấm Hậu kỳ để chạy trên máy.',
    'accept=".mp4,video/mp4" '+(target?'':'multiple'),files=>{
      const counts=new Map();
      for(const f of files)counts.set(f.name.toLowerCase(),(counts.get(f.name.toLowerCase())||0)+1);
      return files.map(file=>{
        const name=file.name.toLowerCase();
        const row=target||board.data.rows.find(r=>clipName(r).toLowerCase()+'.mp4'===name);
        const problem=!row?'Không khớp với hàng đợi':!canAttach(row)?'Đang chạy hoặc đã có tệp':
          counts.get(name)>1?'Trùng tên tệp':!file.size||file.size>500*1024**2?'Kiểm tra dung lượng MP4':'';
        return {name:file.name,file,row,problem,note:row&&products(true)[row.code]+' · '+row.variant+' · '+row.title};
      });
    },'Gắn vào hàng đợi',item=>api('upload?queue='+item.row.id,item.file),()=>queueCommand());
}
