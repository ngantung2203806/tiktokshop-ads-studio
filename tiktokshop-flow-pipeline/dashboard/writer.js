'use strict';

function writerTools(task,letter,editable) {
  const silent=letter==='D';
  const label=silent?'Ghi chú ASMR':task.edited_vi?'Chỉnh lời bán hàng':'Viết lời bán hàng';
  return `<div class="writerTools">
    ${editable?action('writer',icon('editor')+' '+label,letter):''}
    ${editable&&!silent?action('voiceScript',icon('voice')+' Lồng tiếng',letter):''}
    ${task.edited_vi?tag('Đã chỉnh'):''}
    ${sub(silent?'ASMR · Giữ âm thanh gốc, bỏ lời đọc.':'Lời Việt để thu âm khi hậu kỳ.')}
  </div>`;
}

async function openWriter(variant) {
  const code=sel.code;
  const draft=await api('writer?'+new URLSearchParams({code,variant}));
  if(current!=='script'||sel.code!==code||modal.open)return;
  const {lines,original,facts,times,limits,hooks,tones,revision:previous}=draft;
  const silent=variant==='D';
  const labels=silent?['Mở cảnh','Chuyển nét','Kết cảnh']:['Câu mở đầu','Giới thiệu sản phẩm','Mời xem giỏ hàng'];
  const ai=silent?'':draft.available?`<div class="writerAI">
    <label>Giọng viết<select id="writerTone">${choose(tones,'friendly')}</select></label>
    <button type="button" id="writerGenerate" class="primary">${icon('editor')} AI viết bản mới</button>
    <p>Qwen3 trên máy · 0 credit Flow</p>
  </div>`:sub('Chạy SetupScriptwriter.cmd để dùng AI. Bạn vẫn có thể chọn câu gợi ý và tự viết lời.');
  popup(`${silent?'Ghi chú ASMR':'Viết lời bán hàng'} · ${esc(code)}-${esc(variant)}`,`
    <form id="writerForm">
      <div class="writerProduct">
        <b>${esc(draft.name)}</b>
        ${facts.color?tag('Màu '+facts.color):''}${facts.detail?tag(facts.detail):''}
        ${silent?tag('Không đọc lời'):''}
      </div>
      ${draft.stale?'<p class="warning">Ảnh hoặc phân tích đã thay đổi. Kiểm tra lại trước khi áp dụng lời mới.</p>':''}
      <div class="writerGrid">
        <div class="writerFields">
        ${times.map(([a,b],i)=>`<label>
          <span><em>${a}–${b}s</em> ${labels[i]} <small></small></span>
          <textarea rows="2" id="writerLine${i}" spellcheck="false" maxlength="180" required>${esc(lines[i])}</textarea>
        </label>`).join('')}
        <button type="button" class="plain" id="writerRestore">Khôi phục bản gốc</button>
        </div>
        <div class="writerOptions">
          ${ai}
          <div id="writerResult" role="status" hidden></div>
          <div id="writerHooks">
            <b>${silent?'Gợi ý mở cảnh':'Thử câu mở đầu khác'}</b>
            ${hooks.map((text,i)=>`<button type="button" data-hook="${i}">${esc(text)}</button>`).join('')}
          </div>
        </div>
      </div>
      <div class="writerFooter">
        <p>Áp dụng cho bản ${esc(variant)} ở mọi chế độ video. Giữ nguyên prompt Flow và chữ trên ảnh kết.</p>
        <button class="primary" type="submit">${icon('check')} Lưu và áp dụng</button>
      </div>
    </form>`);

  const form=$('#writerForm'), result=$('#writerResult'), choices=$('#writerHooks');
  const fields=Array.from(form.querySelectorAll('textarea'));
  const values=()=>fields.map(el=>el.value.trim());
  const isOriginal=()=>values().every((t,i)=>t===original[i]);
  function update() {
    for(const [i,field] of fields.entries()){
      const count=field.value.trim().split(/\s+/).filter(Boolean).length;
      const tooLong=count>limits[i]&&!isOriginal();
      const error=tooLong?'Rút gọn để vừa thời gian cảnh.':/[\r\n]/.test(field.value)?'Viết trên một dòng.':'';
      field.setCustomValidity(error);
      const meter=field.parentElement.querySelector('small');
      meter.textContent=count+'/'+limits[i]+' tiếng';
      meter.classList.toggle('danger',!!error);
    }
    choices.querySelectorAll('button').forEach((btn,i)=>btn.setAttribute('aria-pressed',hooks[i]===fields[0].value));
  }
  const fill=copy=>{fields.forEach((el,i)=>el.value=copy[i]);update();};
  fields.forEach(field=>field.oninput=update);
  choices.querySelectorAll('button').forEach((btn,i)=>btn.onclick=()=>{
    fields[0].value=hooks[i];
    update();
    fields[0].focus();
  });
  $('#writerRestore').onclick=()=>fill(original);
  update();

  const generate=$('#writerGenerate');
  if(generate)generate.onclick=()=>busy(generate,async()=>{
    const tone=$('#writerTone').value;
    const message=$('#modalMessage');
    message.hidden=true;
    result.hidden=false;
    choices.hidden=true;
    result.textContent='AI đang viết trên máy. Bạn vẫn có thể chỉnh lời…';
    try {
      const answer=await api('writer/suggest',{code,variant,previous,tone});
      if(!form.isConnected||!modal.open)return;
      result.innerHTML=`<b>Bản nháp · ${esc(tones[tone])}</b>
        ${answer.lines.map(text=>`<p>${esc(text)}</p>`).join('')}
        ${answer.fallback.length?`<small>Dùng câu có sẵn cho ${answer.fallback.map(i=>labels[i].toLowerCase()).join(' và ')}.</small>`:''}
        <small>Đối chiếu với ảnh trước khi lưu.</small>
        <div class="actions"><button type="button">Dùng bản này</button>
        <button type="button" class="plain">Bỏ qua</button></div>`;
      const [accept,skip]=result.querySelectorAll('button');
      const hide=()=>{result.hidden=true;choices.hidden=false;};
      accept.onclick=()=>{fill(answer.lines);hide();fields[0].focus();};
      skip.onclick=hide;
    }catch(error){
      result.hidden=true;
      choices.hidden=false;
      if(form.isConnected&&modal.open)say(error.message);
    }
  });
  form.onsubmit=e=>{
    e.preventDefault();
    const reset=isOriginal();
    busy(e.submitter||form.querySelector('button[type="submit"]'),async()=>{
      await api('writer/apply',{code,variant,previous,lines:reset?null:values()});
      if(form.isConnected)modal.close();
      if(current==='script'&&sel.code===code){
        await renderPlan();
        const target=document.querySelector(`[data-action="writer"][data-id="${variant}"]`);
        target?.scrollIntoView({block:'nearest'});
      }
      say((reset?'Đã khôi phục bản gốc ':'Đã áp dụng cho ')+code+'-'+variant+'.');
    });
  };
}
