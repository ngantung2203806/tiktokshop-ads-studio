'use strict';

let openImagesFor, imageDraft;
const discardPhotos=()=>confirm('Bỏ thay đổi chưa lưu? Các tệp đã thêm vẫn nằm trong kho ảnh.');
window.addEventListener('beforeunload',e=>{
  if(imageDraft?.()){e.preventDefault();e.returnValue=true;}
});
const imageActions={
  viewImages:code=>{modal.close();openImagesFor=code;go('images');}
};
const imageURL=(code,name)=>'/api/images/preview?'+new URLSearchParams({code,name});
function photoPreview(code,name,label) {
  return `<figure><img src="${esc(imageURL(code,name))}" alt="${esc(name)}">
    <figcaption>${esc(label)}</figcaption></figure>`;
}

function imagesPage(){
  let code=openImagesFor||sel.code, variant=code===sel.code&&sel.variant!=='ALL'?sel.variant:'A';
  openImagesFor=null;
  page.innerHTML=`<section class="pair imagePick">
    <label>Sản phẩm<select id="imageSku">${choose(products(),code)}</select></label>
    <label>Kịch bản<select id="imageVariant"></select></label>
    ${link('#new',icon('plus')+' Tạo sản phẩm mới')}
    </section><div id="photoWorkspace" class="photoWorkspace"></div>`;
  const sku=$('#imageSku'), kb=$('#imageVariant'), box=$('#photoWorkspace');
  let data, previous={}, choices={}, working=false, note='', problems=[];
  const dirty=()=>data?.slots.some(s=>choices[s.base]!==previous[s.base]);
  imageDraft=()=>working||dirty();
  const active=()=>box.isConnected;
  const photo=key=>data.photos.find(p=>p.key===key);
  const selection=()=>({code,variant});

  function lock(on){
    working=on;
    sku.disabled=on;
    kb.disabled=on||!state.stories[code];
    box.inert=on;
  }
  async function run(fn){
    if(working||!active())return;
    lock(true);
    try{await fn();}
    catch(e){
      if(active()){
        if(!data)box.innerHTML=`<p class="warning">${esc(e.message)}</p>`;
        else say(e.message);
      }
    }finally{lock(false);}
  }
  async function load(){
    data=null;
    note='';
    problems=[];
    const stories=state.stories[code];
    if(stories){
      sel={code,variant,mode:sel.mode};
      kb.innerHTML=choose(Object.fromEntries(stories.map((s,i)=>[variantNames[i],variantNames[i]+' · '+s[0]])),variant);
    }else kb.innerHTML='<option>Chưa có kịch bản · Chỉ lưu ảnh</option>';
    box.innerHTML=sub('Đang mở kho ảnh…');
    data=await api('images?'+new URLSearchParams(selection()));
    previous=Object.fromEntries(data.slots.filter(s=>s.selected).map(s=>[s.base,s.selected]));
    choices={...previous};
    draw();
  }
  sku.onchange=kb.onchange=()=>{
    if(dirty()&&!discardPhotos()){
      sku.value=code;kb.value=variant;return;
    }
    variant=sku.value!==code?'A':kb.value;
    code=sku.value;
    run(load);
  };

  function slotRow(slot,i){
    const key=choices[slot.base], name=key||slot.base;
    const options={'':'Ảnh gốc · '+(photo(slot.base)?.label||slot.base),
      ...Object.fromEntries(data.photos.filter(p=>p.key!==slot.base).map(p=>[p.key,p.label]))};
    const kind=slot.model?'Người mẫu':slot.ending?'Sản phẩm · Ảnh kết':'Sản phẩm';
    return `<div class="refLine ${key?'picked':''}">
      <span class="refNo">${String(i+1).padStart(2,'0')}</span>
      <button class="refThumb" data-preview="${esc(name)}" aria-label="Xem ảnh ${i+1}">
        <img src="${esc(imageURL(code,name))}" alt=""></button>
      <div class="stack"><div class="row"><b>${kind}</b>${slot.model?tag('Cố định'):key?tag('Ảnh của bạn'):''}</div>
      ${slot.model?sub(esc(slot.base)):`<select aria-label="Chọn ảnh vị trí ${i+1}" data-slot="${i}">
        ${choose(options,key||'')}</select>`}</div></div>`;
  }
  function galleryItem(p){
    const used=p.original?'Ảnh gốc':p.used.length?'Đã lưu · '+p.used.join(', '):'';
    return `<div class="photoItem">
      <button class="refThumb" data-preview="${p.key}" aria-label="Xem ${esc(p.label)}">
        <img loading="lazy" src="${esc(imageURL(code,p.key))}" alt=""></button>
      <div class="row"><strong title="${esc(p.label)}">${esc(p.label)}</strong>
        ${!used?`<button class="plain danger" data-remove="${p.key}" aria-label="Xóa ${esc(p.label)}" title="Xóa khỏi kho">${icon('close')}</button>`:''}</div>
      <small>${p.width} × ${p.height}${used?' · '+esc(used):''}</small></div>`;
  }
  function draw(){
    if(!active())return;
    const ready=data.slots.length>0;
    const originalCount=data.slots.filter(s=>!s.model&&!choices[s.base]).length;
    box.innerHTML=`<section class="stack photoShelf">
      ${title('Kho ảnh '+code,tag(data.photos.length+' ảnh'))}
      <input id="photoFiles" type="file" accept="image/png,image/jpeg,image/webp" multiple hidden>
      <button id="dropPhotos" type="button">
        <span class="symbol">${icon('upload')}</span>
        <b>Thả ảnh vào đây hoặc <u>chọn từ máy</u></b>
        <small>JPG, PNG, WebP · Tối đa 12 MB mỗi ảnh</small>
      </button>
      <div id="photoNote" role="status">${note?`<p class="hint">${esc(note)}</p>`:''}
        ${problems.map(p=>`<p class="warning">${esc(p)}</p>`).join('')}</div>
      ${data.photos.length?`<div class="photoGallery">${data.photos.map(galleryItem).join('')}</div>`:''}
      ${sub('Ảnh được lưu trên máy này, tách riêng khỏi ảnh mẫu. Studio không tự gửi ảnh lên Google Flow hoặc Drive.')}
      </section>
      <section class="stack photoOrder">
        ${title('Thứ tự ảnh trên Flow',ready?tag(code+' · '+variant):'')}
        ${ready?`<p class="muted">${data.custom?'Ảnh đầu tiên là ảnh chính và ảnh kết. Chọn ảnh bên dưới để thay hoặc đổi chỗ cho kịch bản này.':'Studio tự xếp ảnh mới vào vị trí còn dùng ảnh gốc. Chọn lại bên dưới để đổi thứ tự. Giữ đúng màu và góc chụp của mẫu.'}</p>
          <div class="refList">${data.slots.map(slotRow).join('')}</div>
          ${!data.custom&&originalCount&&Object.keys(choices).length?`<p class="warning">Bộ này vẫn dùng ${originalCount} ảnh sản phẩm gốc. Kiểm tra xem các ảnh có cùng mẫu hàng không.</p>`:''}
          <div class="row"><small class="photoStatus">${dirty()?'Chưa lưu thay đổi':Object.keys(choices).length?'Đã lưu bộ ảnh':'Đang dùng ảnh gốc'}</small>
          ${Object.keys(choices).length?'<button class="plain" id="resetPhotos">Dùng lại ảnh gốc</button>':''}</div>
          <div class="actions">
            ${dirty()?'<button id="savePhotos">Lưu bộ ảnh</button>':link('#script','Xem kịch bản')}
            <button id="photosQuick" class="primary">${icon('quick')} ${dirty()?'Lưu và tạo nhanh':'Tạo nhanh'}</button>
          </div>
          ${sub('Ảnh kết dùng cho 5 giây cuối của bản 15 giây. Thay đổi chỉ áp dụng cho '+code+'-'+variant+'.')}
          `:sub('Mã này chưa có kịch bản. Chọn Tạo sản phẩm mới để viết 5 kịch bản từ tên và ảnh của bạn.')}
      </section>`;
    const input=$('#photoFiles'), drop=$('#dropPhotos');
    drop.onclick=()=>input.click();
    input.onchange=()=>run(()=>uploadPhotos([...input.files]));
    drop.ondragover=e=>{e.preventDefault();drop.classList.add('over');};
    drop.ondragleave=()=>drop.classList.remove('over');
    drop.ondrop=e=>{
      e.preventDefault();
      drop.classList.remove('over');
      const files=[...e.dataTransfer.files];
      if(files.length)run(()=>uploadPhotos(files));
    };
    if(!ready)return;
    if($('#resetPhotos'))$('#resetPhotos').onclick=()=>{choices={};note='';draw();};
    if($('#savePhotos'))$('#savePhotos').onclick=()=>run(()=>save(false));
    $('#photosQuick').onclick=()=>run(()=>save(true));
  }
  box.onchange=e=>{
    if(!e.target.matches('[data-slot]'))return;
    const base=data.slots[Number(e.target.dataset.slot)].base, key=e.target.value||base;
    const other=data.slots.find(s=>s.base!==base&&(choices[s.base]||s.base)===key);
    if(other){
      const previousKey=choices[base]||base;
      if(previousKey!==other.base&&photo(previousKey))choices[other.base]=previousKey;
      else delete choices[other.base];
    }
    if(key!==base)choices[base]=key;
    else delete choices[base];
    note='';
    draw();
    box.querySelector(`[data-slot="${e.target.dataset.slot}"]`).focus({preventScroll:true});
  };
  box.onclick=e=>{
    const btn=e.target.closest('button');
    if(!btn||working)return;
    const {preview,remove}=btn.dataset;
    if(preview){
      const label=photo(preview)?.label||preview;
      popup(esc(label),`<img class="bigPhoto" src="${esc(imageURL(code,preview))}" alt="${esc(label)}">`);
    }
    if(remove&&confirm('Xóa “'+photo(remove).label+'” khỏi kho ảnh trên máy này?')){
      run(async()=>{
        await api('images/remove',{code,key:remove});
        data.photos=data.photos.filter(p=>p.key!==remove);
        for(const base in choices)if(choices[base]===remove)delete choices[base];
        note='Đã xóa ảnh khỏi kho.';
        draw();
      });
    }
  };
  async function uploadPhotos(files){
    let count=0, duplicate=0, assigned=0;
    problems=[];
    const free=data.custom?[]:data.slots.filter(s=>!s.model&&!choices[s.base]);
    for(const file of files){
      if(active())box.querySelector('#photoNote').textContent='Đang thêm ảnh '+(count+duplicate+problems.length+1)+' / '+files.length+'…';
      try{
        if(file.size>12*1024*1024)throw new Error('Ảnh vượt 12 MB.');
        const res=await api('images/upload?'+new URLSearchParams({code,name:file.name}),file);
        if(res.duplicate)duplicate++;else count++;
        if(free.length&&!Object.values(choices).includes(res.key)){
          choices[free.shift().base]=res.key;
          assigned++;
        }
      }catch(e){problems.push(file.name+' · '+e.message);}
    }
    const updated=await api('images?'+new URLSearchParams(selection()));
    data.photos=updated.photos;
    note=[count?'Đã thêm '+count+' ảnh':'',duplicate?duplicate+' ảnh đã có trong kho':'',
      assigned?'Đã chọn '+assigned+' ảnh cho '+code+'-'+variant:count&&data.slots.length?'Chọn vị trí cho ảnh mới':''
    ].filter(Boolean).join(' · ');
    draw();
  }
  async function save(quick){
    if(dirty()){
      await api('images/assign',{...selection(),choices,previous});
      if(!active())return;
      previous={...choices};
      if(!quick){await load();say('Đã lưu ảnh cho '+code+'-'+variant+'.');}
    }
    if(quick&&active()){
      sel={code,variant,mode:'photo'};
      imageDraft=null;
      go('quick');
    }
  }
  run(load);
}
