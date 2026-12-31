'use strict';

function visionEvidence(v){
  const chips=[];
  if(v.label)chips.push(tag(v.label));
  if(v.color_vi&&!v.disabled.includes('color'))chips.push(tag('Màu '+v.color_vi));
  if(v.detail_vi&&!v.disabled.includes('detail'))chips.push(tag(v.detail_vi+' · Ảnh '+(v.source+1)));
  return `<div class="actions visionTags">${chips.join('')}</div>`+
    v.notes.map(note=>`<p class="${['off','missing'].includes(v.status)?'muted':'warning'}">${esc(note)}</p>`).join('');
}

function visionPanel(tasks){
  const groups=new Map();
  for(const task of tasks){
    if(!task.vision)continue;
    const key=JSON.stringify(task.inputs);
    if(!groups.has(key))groups.set(key,{task,letters:[]});
    groups.get(key).letters.push(task.id.slice(-1));
  }
  if(!groups.size)return '';
  const rows=[...groups.values()], v=rows[0].task.vision;
  const content=rows.map(({task,letters})=>{
    const report=task.vision;
    return `<div class="visionEvidence">
      ${groups.size>1?`<b>Kịch bản ${esc(letters.join(', '))}</b>`:''}
      ${visionEvidence(report)}
      ${report.photos?`<div class="visionRefs">${report.photos.map((p,i)=>`<span>
        <img src="${esc(imageURL(sel.code,task.inputs[i]))}" alt="">
        ${i+1} · ${esc(p.view)}${p.used?'':' · Bỏ qua khi phân tích'}</span>`).join('')}</div>`:''}
    </div>`;
  }).join('');
  const editable=!['missing','error'].includes(v.status);
  const check=(key,label)=>`<label class="tick"><input type="checkbox" name="${key}"
    ${v.disabled.includes(key)?'':'checked'}> ${label}</label>`;
  return `<div class="visionPanel stack">
    <div class="row"><h3>${icon('images')} Phân tích ảnh sản phẩm</h3>
    ${tag(v.model|| (v.status==='off'?'Đã tắt AI':'Mẫu theo tên'))}</div>
    ${content}
    ${editable?`<details id="visionSettings" ${v.status==='off'?'open':''}>
      <summary>Điều chỉnh gợi ý AI</summary>
      <div class="actions">
        ${check('all','Dùng AI')+check('color','Màu chính')+check('detail','Chi tiết')}
        ${action('applyVision','Cập nhật kịch bản',sel.code)}
      </div>
      ${sub('Áp dụng cho A–E của sản phẩm này. Bản đã lưu trước đó được giữ nguyên.')}
    </details>`:sub('Chạy SetupProductVision.cmd trong thư mục dự án rồi mở lại Studio.')}
  </div>`;
}

const visionActions={
  applyVision:async code=>{
    const root=$('#visionSettings');
    const previous=plan.tasks[0].vision.disabled;
    const disabled=[...root.querySelectorAll('input:not(:checked)')].map(el=>el.name);
    await api('products/vision',{code,previous,disabled});
    if(root.isConnected&&code===sel.code){
      await renderPlan();
      say('Đã cập nhật lựa chọn cho '+code+'.');
    }
  }
};
