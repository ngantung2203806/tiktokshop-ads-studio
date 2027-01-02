'use strict';

let voiceSource='';
const trackURL=(key,ext,play=false)=>'/api/voice/file?'+new URLSearchParams({key,ext,play:play?'1':'0'});
const trackLinks=key=>['wav','srt'].map(ext=>link(trackURL(key,ext),icon('download')+' '+ext.toUpperCase())).join('');
const voiceEligible=v=>!v.voiceTrack&&v.available&&state.stories[v.code]&&
  [10,15].some(s=>Math.abs(v.duration_sec-s)<=.5);
const clipVariant=v=>v.title.match(/^[SP]\d+-([A-E])\b/)?.[1];

function voiceVideoActions(v){
  if(v.voiceAvailable)return trackLinks(v.voiceTrack);
  return voiceEligible(v)&&clipVariant(v)!=='D'?action('voiceVideo',icon('voice')+' Lồng tiếng',v.id):'';
}

const voiceActions={
  voiceScript:variant=>{sel={...sel,variant};voiceSource='';go('voice');},
  voiceQuick:id=>{
    sel={code:quickJob.code,variant:quickJob.variant,mode:'photo'};
    voiceSource=id;
    go('voice');
  },
  voiceVideo:id=>{
    const row=items('video').find(v=>v.id===id);
    sel={code:row.code,variant:clipVariant(row)||'A',mode:'photo'};
    voiceSource=id;
    go('voice');
  }
};

function voicePage(){
  if(!state.stories[sel.code])sel={code:'S05',variant:'A',mode:'photo'};
  if(sel.variant==='ALL')sel.variant='A';
  const speakers=Object.fromEntries(state.voice.speakers.map((s,i)=>[i,s]));
  page.innerHTML=`<div class="voiceRoom">
    <section class="stack">
      ${title('Lời đọc tiếng Việt',tag('15 giây · 0 credit Flow'))}
      <div class="pair">
        <label>Sản phẩm<select id="voiceSku">${choose(products(true),sel.code)}</select></label>
        <label>Kịch bản<select id="voiceVariant"></select></label>
      </div>
      <div id="voiceScript"></div>
      <div class="pair">
        <label>Giọng đọc<select id="voiceSpeaker">${choose(speakers,'4')}</select></label>
        <label>Tốc độ<select id="voiceSpeed">${choose({calm:'Chậm · 0,9×',normal:'Tự nhiên · 1×',brisk:'Nhanh · 1,1×'},'normal')}</select></label>
      </div>
      ${state.voice.available?'':'<p class="warning">Chạy SetupVoiceVI.cmd rồi mở lại Studio để cài 5 giọng đọc trên máy.</p>'}
      <div class="voiceListen">
        <button type="button" id="voicePreview">${icon('voice')} Nghe thử</button>
        <audio id="voicePlayer" controls preload="auto" aria-label="Lời đọc đã căn theo cảnh"></audio>
      </div>
      <div class="row" id="voiceFiles"></div>
      <div class="voiceMix">
        <label>Âm thanh gốc<select id="voiceBed">${choose({'0':'Tắt tiếng gốc','12':'Nhẹ · 12%','25':'Vừa · 25%','50':'Rõ · 50%'},'12')}</select></label>
        <label class="tick"><input id="voiceBurn" type="checkbox" checked> In phụ đề vào video</label>
      </div>
      ${sub('Âm thanh và phụ đề được tạo trên máy. Tắt tiếng gốc nếu clip đã có người nói.')}
      <p id="voiceStatus" role="status" hidden></p>
    </section>
    <section class="stack voiceResult">
      ${title('Video thành phẩm',tag('1080 × 1920'))}
      <div id="voiceScreen"></div>
      <label>Video gốc trong thư viện<select id="voiceVideo"></select></label>
      <div id="voiceImport">
        <input id="voiceFile" type="file" accept="video/mp4,.mp4" hidden>
        <button type="button" id="voiceUpload">${icon('upload')} Thêm MP4</button>
        ${sub('Video dọc 10 hoặc 15 giây, tối đa 500 MB.')}
      </div>
      <p class="muted" id="voiceNote"></p>
      <button type="button" id="voiceExport" class="primary">${icon('download')} Xuất MP4 · 15 giây</button>
      <div id="voiceOutput"></div>
    </section>
  </div>`;
  const root=$('.voiceRoom'), variant=$('#voiceVariant'), source=$('#voiceVideo'), player=$('#voicePlayer');
  const preview=$('#voicePreview'), submit=$('#voiceExport'), status=$('#voiceStatus');
  let draft, take, pending=false, serial=0;
  const clips=()=>items('video').filter(v=>v.code===sel.code&&voiceEligible(v));
  const controls=()=>{
    root.querySelectorAll('select,input,button').forEach(el=>el.disabled=pending);
    preview.disabled=pending||!draft||!state.voice.available;
    submit.disabled=preview.disabled||!source.value;
  };
  function message(value,error=false){
    status.hidden=!value;
    status.textContent=value;
    status.className=error?'warning':'voiceInfo';
  }
  function mark(time){
    const active=take?.cues.find(c=>time>=c.start&&time<c.end);
    root.querySelectorAll('[data-scene]').forEach(row=>row.classList.toggle('reading',+row.dataset.scene===active?.scene));
    const cue=$('#activeCue');
    if(cue)cue.textContent=active?.text||'';
  }
  player.ontimeupdate=()=>mark(player.currentTime);
  function screen(video,done=false){
    const box=$('#voiceScreen');
    box.innerHTML=video?`<video id="voiceMovie" controls playsinline preload="${done?'auto':'metadata'}" aria-label="${done?'Video thành phẩm':'Video gốc'}"
      src="/api/video/${esc(video)}?play=1"></video>`:
      `<img src="/api/photo/${esc(sel.code)}" alt="Ảnh sản phẩm"><span>Chọn MP4 để ghép lời</span>`;
    if(video){
      const movie=$('#voiceMovie');
      movie.onplay=()=>player.pause();
      if(done)movie.ontimeupdate=()=>mark(movie.currentTime);
    }
    player.onplay=()=>$('#voiceMovie')?.pause();
  }
  function resetOutput(){
    $('#voiceOutput').innerHTML='';
    message('');
    const clip=clips().find(v=>v.id===source.value);
    screen(clip?.id);
    $('#voiceNote').textContent=!clip?'Bạn có thể nghe và tải lời trước khi chọn video.':
      clip.duration_sec<12?'Studio ghép thêm 5 giây ảnh sản phẩm ở cuối clip.':'Giữ đủ 15 giây hình ảnh của video gốc.';
    controls();
  }
  function clearTake(){
    take=null;
    player.pause();
    player.removeAttribute('src');
    player.load();
    $('#voiceFiles').innerHTML='';
    mark(-1);
    resetOutput();
  }
  function listClips(id){
    const all=clips();
    const entries=Object.fromEntries(all.map(v=>[v.id,v.title+' · '+v.duration_sec+'s']));
    const match=all.find(v=>v.id===id)||all.find(v=>clipVariant(v)===sel.variant);
    source.innerHTML=choose({'':'Chọn video cùng sản phẩm',...entries},match?.id||'');
  }
  async function reload(){
    const n=++serial;
    sel={...sel,code:$('#voiceSku').value,variant:variant.value||sel.variant};
    variant.innerHTML=choose(Object.fromEntries(state.stories[sel.code].map(([title],i)=>
      [variantNames[i],variantNames[i]+' · '+title])),sel.variant);
    draft=null;
    listClips(voiceSource);
    voiceSource='';
    clearTake();
    const box=$('#voiceScript');
    if(sel.variant==='D'){
      box.innerHTML=`<div class="voiceInfo">Bản D giữ tiếng ASMR. Ghi chú dựng sẽ không được đọc hoặc chèn lên video.</div>`;
      return;
    }
    box.innerHTML=sub('Đang lấy lời đã áp dụng…');
    try{
      const data=await api('writer?'+new URLSearchParams({code:sel.code,variant:sel.variant}));
      if(!root.isConnected||n!==serial)return;
      draft=data;
      box.innerHTML=`<div class="row"><b>${data.applied?'Lời đã áp dụng':'Lời gốc'}</b>
        ${link('#script',icon('editor')+' Chỉnh lời','plain')}</div>
        ${data.stale?'<p class="warning">Ảnh đã thay đổi. Hãy kiểm tra lại lời gốc.</p>':''}
        ${data.lines.map((line,i)=>`<div class="voiceScene" data-scene="${i}">
          <b>${data.times[i].join('–')}s</b><div><small>${['Mở đầu','Giới thiệu','Mời xem giỏ hàng'][i]}</small>
          <p>${esc(line)}</p></div></div>`).join('')}`;
      controls();
    }catch(e){if(root.isConnected&&n===serial)box.textContent=e.message;}
  }
  async function work(label,fn){
    if(pending)return;
    pending=true;
    player.pause();
    $('#voiceMovie')?.pause();
    controls();
    message(label);
    try{await fn();}
    catch(e){if(root.isConnected)message(e.message,true);}
    finally{pending=false;if(root.isConnected)controls();}
  }
  $('#voiceUpload').onclick=()=>$('#voiceFile').click();
  $('#voiceFile').onchange=e=>{
    const file=e.target.files[0];
    if(!file)return;
    e.target.value='';
    work('Đang thêm video vào thư viện…',async()=>{
      const q=new URLSearchParams({code:sel.code,title:file.name.replace(/\.mp4$/i,'').slice(0,180)});
      const row=await api('upload?'+q,file);
      await refresh();
      if(!root.isConnected)return;
      listClips(row.id);
      resetOutput();
      if(!clips().some(v=>v.id===row.id))message('Đã thêm vào thư viện. Để lồng tiếng, chọn video gốc 10 hoặc 15 giây.',true);
    });
  };
  function run(exporting){
    if(!draft)return;
    const input={code:draft.code,variant:draft.variant,previous:draft.revision,
      speaker:Number($('#voiceSpeaker').value),speed:$('#voiceSpeed').value,
      video:source.value,bed:Number($('#voiceBed').value),captions:$('#voiceBurn').checked,take:take?.key};
    return work(exporting?'Đang dựng video trên máy…':'Đang tạo giọng đọc và căn phụ đề…',async()=>{
      const data=await api('voice/'+(exporting?'render':'preview'),input);
      if(exporting)await refresh();
      if(!root.isConnected)return;
      take=data;
      player.src=trackURL(data.key,'wav',true);
      $('#voiceFiles').innerHTML=`<div id="activeCue" aria-hidden="true"></div><div class="actions">${trackLinks(data.key)}</div>`;
      if(exporting){
        screen(data.video,true);
        $('#voiceOutput').innerHTML=`<div class="actions">
          ${link('/api/video/'+data.video,icon('download')+' Tải MP4','primary')}
          ${qualityButton(data.video)}
          ${action('fromVideo','Lên lịch',data.video)}</div>
          ${sub('Đã lưu một bản mới trong thư viện. Khi đăng TikTok, bật “Nội dung do AI tạo”.')}`;
        message('Đã ghép lời và lưu MP4. Video gốc được giữ nguyên.');
      }else{
        message('Đã căn '+data.cues.length+' cụm lời theo 3 cảnh. Khi xuất, Studio dùng lại bản thu này.');
        await player.play().catch(()=>{});
      }
    });
  }
  preview.onclick=()=>run(false);
  submit.onclick=()=>run(true);
  $('#voiceSpeaker').onchange=$('#voiceSpeed').onchange=clearTake;
  source.onchange=$('#voiceBed').onchange=$('#voiceBurn').onchange=resetOutput;
  $('#voiceSku').onchange=variant.onchange=reload;
  reload();
}
