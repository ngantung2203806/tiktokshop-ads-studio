'use strict';
let quickTimer, quickEpoch=0, quickJob;
const quickStages={plan:'Lập kịch bản',open:'Chờ mở Flow',fill:'Điền bản nháp',wait:'Chờ tệp',
  inspect:'Kiểm tra MP4',restore:'Dấu sao',render:'Xuất 1080p',ending:'Ghép ảnh',voice:'Lồng tiếng và phụ đề',save:'Lưu thư viện',retry:'Đang thử lại trên máy'};
function stopQuickView() {
  clearTimeout(quickTimer);
  quickEpoch++;
}
function quickSetup(){
  return `<section class="qHelp"><details><summary>Cài tiện ích Chrome lần đầu</summary>
    <p>1. Tải gói ZIP và giải nén vào một thư mục cố định.</p>
    <p>2. Mở <b>chrome://extensions</b>, bật Chế độ dành cho nhà phát triển và bấm Tải tiện ích đã giải nén. Chọn thư mục có manifest.json.</p>
    <p>3. Ghim Flow Studio và mở bảng điều khiển trong cùng hồ sơ Chrome với Google Flow.</p>
    <p>Tiện ích dùng thẻ Studio trên 127.0.0.1 và thẻ bạn chọn. Khi bạn đồng ý, prompt và ảnh được gửi vào dự án Flow đang mở.</p>
    <div class="actions">${link('/api/quick/extension.zip',icon('download')+' Tải tiện ích ZIP')}</div>
  </details></section>`;
}
function quickForm(){
  const code=sel.code, variant=sel.variant==='ALL'?'A':sel.variant;
  page.innerHTML=`<div class="two quickGrid"><section class="stack">
    ${title('Chọn một video',tag('360p · 9:16 · x1'))}
    <form id="quickForm" class="stack">
    <label>Sản phẩm<select name="code">${choose(products(true),code)}</select></label>
    <label>Kịch bản<select name="variant"></select></label>
    <div id="qPlan"></div>
    <label class="qOpt"><input type="checkbox" name="repair" checked> Xử lý dấu sao khi nhận diện chắc chắn</label>
    <label class="qOpt"><input type="checkbox" name="ending" checked> Thêm bản 15 giây với ảnh sản phẩm ở cuối</label>
    <label class="qOpt"><input type="checkbox" name="auto"> Tự nhận một tệp mới theo mẫu tên Flow</label>
    ${sub('Nếu bật, tệp mới duy nhất có dạng Ten_video_1234abcd.mp4 sẽ được xử lý tự động. Tên tệp không xác minh được nguồn. Tránh tải clip khác cùng lúc.')}
    <button class="primary">${icon('quick')} Chuẩn bị và theo dõi Downloads</button>
    </form>
    </section><div class="qAside">
    <section class="stack"><h2>Quy trình một video</h2>
      <p><b>01 &nbsp; Chuẩn bị</b><br>Chọn kịch bản và giữ thẻ này mở.</p>
      <p><b>02 &nbsp; Tạo trên Google Flow</b><br>Dùng tiện ích trong dự án trống, xem lại giá rồi bấm Tạo.</p>
      <p><b>03 &nbsp; Tải bản gốc</b><br>Chọn 360p. Studio sẽ phát hiện tệp mới và xuất 1080p trên máy.</p>
      ${sub('Theo dõi tối đa 30 phút. Không tự tạo video hoặc mua credit. Chỉ xử lý video bạn có quyền chỉnh sửa.')}
    </section>${quickSetup()}</div></div>`;
  const form=$('#quickForm'), fields=form.elements;
  let revision=0, inputs, prompt;
  async function describe(){
    const tick=++revision, target=$('#qPlan');
    const choice={code:fields.code.value,variant:fields.variant.value,mode:'photo'};
    sel=choice;
    inputs=null;
    target.innerHTML=sub('Đang kiểm tra ảnh…');
    const btn=form.querySelector('button');
    btn.disabled=true;
    try{
      const info=await api('plan?'+new URLSearchParams(choice));
      if (tick!==revision||!form.isConnected) return;
      const t=info.tasks[0];
      inputs=t.inputs;
      prompt=t.prompt;
      target.innerHTML=`<div class="qSummary">
        <div><b>${t.duration} giây · ${info.estimated_credits} credit dự kiến</b>
        ${sub(esc(t.model)+' · '+t.inputs.length+' ảnh tham chiếu')}</div>
        ${link('#images',icon('images')+' Đổi ảnh')}</div>
        <div class="quickPhotos">${inputs.map((name,i)=>photoPreview(choice.code,name,
          (i+1)+(i===t.outro.image_index?' · Ảnh kết':''))).join('')}</div>
        ${t.vision?`<div class="visionQuick">${visionEvidence(t.vision)}${link('#script','Kiểm tra phân tích','plain')}</div>`:''}
        <details><summary>Xem tên ảnh và prompt sẽ gửi</summary><p>${t.inputs.map(esc).join(' → ')}</p><p class="prompt">${esc(t.prompt)}</p></details>`;
      btn.disabled=!!creditState&&outOfBudget(creditState);
    }catch(e){if(tick===revision) target.textContent=e.message;}
  }
  fields.code.onchange=()=>{
    fields.variant.innerHTML=choose(Object.fromEntries(state.stories[fields.code.value].map((s,i)=>
      [variantNames[i],variantNames[i]+' · '+s[0]])),variant);
    describe();
  };
  fields.variant.onchange=describe;
  fields.code.onchange();
  form.onsubmit=e=>submit(e,async data=>{
    const choice={code:data.code,variant:data.variant,mode:'photo'};
    if (!inputs) throw new Error('Chờ kiểm tra bộ ảnh.');
    const job=await prepareOnce('quick/start',{...choice,inputs,prompt,auto:!!data.auto,repair:!!data.repair,ending:!!data.ending});
    sel=choice;
    if(form.isConnected) quickPage(job);
  });
}
function quickDisplay(j){
  syncCreditBar();
  const waiting=j.state==='waiting', running=j.state==='processing', done=j.state==='done';
  const message={
    ready:'Mở dự án trống, bấm tiện ích Flow Studio và chọn Gửi ảnh và điền prompt.',
    filling:'Đang điền trên Flow. Nếu bị gián đoạn, kiểm tra ảnh trước khi tiếp tục thủ công.',
    failed:'Tiện ích đã dừng. Kiểm tra các ảnh đã thêm trên Flow. Bạn có thể hoàn tất thủ công.',
    filled:'Đã điền bản nháp · '+j.quote+' credit theo báo giá. Kiểm tra ảnh và giá trước khi bấm Tạo.'
  };
  const head=waiting?'Đang chờ video 360p':running?quickStages[j.stage]:done?'Đã lưu vào thư viện':
    j.state==='expired'?'Hết thời gian theo dõi':j.state==='cancelled'?'Đã dừng theo dõi':'Chưa xuất được video';
  const times=Object.entries(j.times);
  const entries=Object.entries(j.outputs);
  const tips=waiting?`
    <p>${message[j.bridge]}</p>
    <div class="actions"><a class="btn primary" target="_blank" rel="noopener noreferrer" href="https://flow.google.com/">Mở Google Flow ${icon('external')}</a>
      ${link('/api/package?'+new URLSearchParams({code:j.code,variant:j.variant,mode:'photo'}),'Gói ZIP thủ công')}</div>
    ${j.watching?`<p>Tải video <b>360p · Kích thước gốc</b> về <b>${esc(j.folder)}</b>. Đợi tệp ổn định ít nhất 3 giây.</p>`:
      '<p class="warning">Không tìm thấy thư mục Downloads. Chọn MP4 có sẵn hoặc mở lại Studio với --downloads.</p>'}
    ${sub(j.auto?'Tự nhận một tệp có tên theo mẫu Flow hoặc '+esc(j.suggested):'Xác nhận đúng tệp bên dưới. Khi phát hiện nhiều tệp, Studio sẽ tắt tự nhận.')}
    ${j.candidates.map(f=>`<div class="entry"><b class="grow">${esc(f.name)}</b>${action('pickQuick','Dùng tệp này',f.key)}</div>`).join('')}
    <div class="actions">${action('quickUpload','Chọn MP4 có sẵn')}${action('cancelQuick','Dừng theo dõi','','plain')}</div>
    ${sub('Giữ thẻ Tạo nhanh mở trong lúc dùng tiện ích. Dừng theo dõi sẽ không huỷ tác vụ trên Google Flow.')}`:'';
  const result=done?`<div class="qResults">${entries.map(([k,id])=>link('/api/video/'+id,icon('download')+
    ({original:'Gốc 360p',full:'1080p · 10 giây',ending:'1080p · 15 giây',voice:'15 giây · Có giọng và phụ đề'})[k])).join('')}</div>
    ${sub(j.matched?'Đã xử lý dấu sao nhìn thấy trên bản xuất. Bản gốc được giữ riêng.':'Giữ nguyên vùng góc.')}
    ${warnings(j)}<p>Xem lại chuyển động và chi tiết sản phẩm. Khi đăng, hãy khai báo nội dung do AI tạo.</p>
    <div class="actions">${j.variant!=='D'&&!j.outputs.voice?action('voiceQuick',icon('voice')+' Lồng tiếng',j.outputs.full,'primary'):''}
      ${qualityButton(j.outputs.voice||j.outputs.ending||j.outputs.full)}
      ${link('#library','Thư viện video')}${action('nextQuick','Chuẩn bị lượt mới')}</div>`:'';
  page.innerHTML=`<div class="two quickGrid"><section class="stack" id="quickSession" data-job="${esc(j.id)}">
    ${title(head,tag(j.code+'-'+j.variant))}<h3>${esc(j.title)}</h3>
    ${!waiting&&!running?action('creditSettle',icon('budget')+' Đối soát credit',j.id):sub('Tạm giữ '+j.estimated+' credit đến khi bạn xác nhận chi phí.')}
    ${j.queueId?link('#queue',icon('queue')+' Về hàng đợi',done?'primary':''):''}
    ${running?`<progress aria-label="Đang hậu kỳ"></progress><p>Đang xử lý trên máy. Hãy giữ máy chủ Studio chạy.</p>`:''}
    ${tips}${result}
    ${!waiting&&!running&&!done?`<p class="warning">${esc(j.error||'Bạn có thể dùng lại tệp đã tải mà không cần tạo lại trên Google Flow.')}</p>${action('nextQuick','Chuẩn bị lượt mới')}`:''}
    </section><div class="qAside"><section>
    ${title('Thời gian từng bước',icon('clock'))}
    ${times.map(([key,t])=>`<div class="row qTime"><span>${quickStages[key]}</span><b>${t.toLocaleString('vi-VN')} s</b></div>`).join('')}
    <div class="row qTime"><strong>Tổng đã đo</strong><b>${times.reduce((n,[,t])=>n+t,0).toLocaleString('vi-VN')} s</b></div>
    ${sub('Thời gian chờ gồm cả thao tác của bạn. Giá trên Flow là báo giá, không phải số dư đã trừ.')}</section>
    ${waiting?quickSetup():''}</div></div>`;
}
async function quickPage(first,preparing=false){
  stopQuickView();
  const epoch=quickEpoch;
  let prior='';
  async function update(initial){
    try{
      const job=initial||await api('quick');
      if(epoch!==quickEpoch) return;
      const signature=JSON.stringify(job);
      if(signature!==prior){
        prior=signature;
        quickJob=job;
        if(job.state==='idle'||(preparing&&!['waiting','processing'].includes(job.state)))return quickForm();
        preparing=false;
        if(job.state==='done'){
          await refresh();
          if(epoch!==quickEpoch) return;
        }
        quickDisplay(job);
      }
      if(['waiting','processing'].includes(job.state)) quickTimer=setTimeout(update,1300);
    }catch(e){if(epoch===quickEpoch) say(e.message);}
  }
  await update(first);
}
async function quickCommand(op, values={}){
  const id=quickJob.id;
  const result=await api('quick/'+op,{id,...values});
  if(current==='quick'&&id===quickJob.id) quickPage(result);
}
const quickActions={
  quick:()=>go('quick'),
  nextQuick:()=>{stopQuickView();quickForm();},
  cancelQuick:()=>quickCommand('cancel'),
  pickQuick:key=>quickCommand('select',{key}),
  quickUpload:()=>{
    const id=quickJob.id;
    popup('Dùng video có sẵn',`<form class="stack" id="quickUpload"><label>MP4 gốc · 360 × 640 · 10 giây
      <input type="file" accept=".mp4,video/mp4" required name="file"></label>
      <button class="primary">Hậu kỳ trên máy</button></form>`);
    $('#quickUpload').onsubmit=e=>submit(e,async data=>{
      const job=await api('upload?quick='+id,data.file);
      modal.close();
      if(current==='quick') quickPage(job);
    });
  }
};
