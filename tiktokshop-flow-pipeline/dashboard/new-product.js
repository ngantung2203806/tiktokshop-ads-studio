'use strict';
let newProductDraft;
async function createProduct(name, files){
  const header={name,files:files.map(file=>({name:file.name,size:file.size}))};
  const body=new Blob([JSON.stringify(header)+'\n',...files],{type:'application/octet-stream'});
  const result=await fetch('/api/products/create',{method:'POST',headers:{'X-Flow':'studio'},body});
  const product=await result.json();
  if(!result.ok)throw new Error(product.error);
  return product;
}

window.addEventListener('beforeunload',e=>{
  if(newProductDraft?.dirty()){e.preventDefault();e.returnValue=true;}
});

function newProductPage(){
  const concepts=[
    ['Từ chi tiết đến toàn cảnh','Mở bằng một chi tiết để người xem đoán sản phẩm.'],
    ['Một góc đời thường','Đặt sản phẩm trong bối cảnh phù hợp với tên hàng.'],
    ['Đổi góc nhìn','So sánh góc chính diện với góc nghiêng nhẹ.'],
    ['Cận cảnh không lời','Tập trung vào bề mặt và âm thanh tự nhiên.'],
    ['Màu sắc hay kiểu dáng?','Gợi người xem chọn giữa màu sắc và hình dáng.'],
  ];
  page.innerHTML=`<div class="newLayout">
    <section><form id="newProductForm" class="stack">
      ${title('Thông tin sản phẩm',tag('Tự cấp mã'))}
      <label for="newName">Tên sản phẩm
        <input id="newName" required maxlength="80" placeholder="Ví dụ, Túi đeo vai màu nâu" autocomplete="off">
      </label>
      <div class="row"><h3>Ảnh sản phẩm</h3><small id="fileCount">0 / 6 ảnh</small></div>
      <input type="file" id="newFiles" accept="image/jpeg,image/png,image/webp" multiple hidden>
      <button id="dropPhotos" type="button">
        <span class="symbol">${icon('upload')}</span>
        <b>Thả ảnh vào đây hoặc <u>chọn từ máy</u></b>
        <small>1–6 ảnh JPG, PNG, WebP · Tối đa 12 MB mỗi ảnh</small>
      </button>
      <div class="newGallery" id="newGallery"></div>
      ${sub('Chọn ảnh của cùng một sản phẩm. Ảnh đầu tiên làm ảnh chính và ảnh kết cho bản 15 giây.')}
      <p class="warning" id="newError" role="alert" hidden></p>
      <button type="submit" class="primary">${icon('script')} Tạo 5 kịch bản A–E</button>
    </form></section>
    <section class="stack newStories">
      ${title('5 kịch bản tự động',tag('0 credit'))}
      <div>${concepts.map(([name,body],i)=>`<div class="entry">
        <span class="symbol">${variantNames[i]}</span><div class="grow"><b>${name}</b>${sub(body)}</div>
      </div>`).join('')}</div>
      <div class="hint visionIntro"><strong>${state.vision?'AI phân tích ảnh trên máy':'Dùng mẫu theo tên sản phẩm'}</strong>
        ${state.vision?'CLIP nhận diện nhóm hàng, góc chụp và chi tiết. Studio ước tính màu từ ảnh chính. Bạn có thể bỏ gợi ý chưa đúng trước khi tạo video.':
        'Để bật AI, chạy SetupProductVision.cmd trong thư mục dự án rồi mở lại Studio.'}</div>
      ${sub('Bạn chọn từng kịch bản để tạo video sau. Bước này không gửi ảnh lên Google Flow.')}
    </section></div>`;
  const form=$('#newProductForm'), name=$('#newName'), files=$('#newFiles'), drop=$('#dropPhotos');
  const error=$('#newError'), gallery=$('#newGallery'), button=form.querySelector('[type=submit]');
  const album=[];
  let pending=false;
  const dirty=()=>!!(pending||album.length||name.value.trim());
  const clear=()=>album.splice(0).forEach(item=>URL.revokeObjectURL(item.url));
  newProductDraft={dirty,leave:()=>{
    if(pending){say('Đang tạo sản phẩm. Vui lòng đợi lưu xong.');return false;}
    if(dirty()&&!confirm('Rời trang và bỏ sản phẩm chưa tạo?'))return false;
    clear();return true;
  }};
  function message(text=''){error.hidden=!text;error.textContent=text;}
  function draw(){
    $('#fileCount').textContent=album.length+' / 6 ảnh';
    drop.classList.toggle('compact',!!album.length);
    drop.disabled=album.length===6;
    gallery.innerHTML=album.map(({file,url},i)=>`<div class="newPhoto">
      <img src="${esc(url)}" alt="${esc(file.name)}">
      <span class="tag">${i?i+1:'Ảnh chính'}</span>
      <div class="row">
        <button type="button" data-left="${i}" aria-label="Đưa ảnh ${i+1} sang trái" ${!i?'disabled':''}>${icon('prev')}</button>
        <button type="button" class="danger" data-delete="${i}" aria-label="Bỏ ảnh ${i+1}">${icon('close')}</button>
        <button type="button" data-right="${i}" aria-label="Đưa ảnh ${i+1} sang phải" ${i===album.length-1?'disabled':''}>${icon('next')}</button>
      </div></div>`).join('');
  }
  function add(list){
    if(pending||!list.length)return;
    if(album.length+list.length>6)return message('Chọn tối đa 6 ảnh. Thử lại với ít ảnh hơn.');
    const invalid=list.find(f=>!f.size||f.size>12*1024*1024||!/\.(jpe?g|png|webp)$/i.test(f.name));
    if(invalid)return message(invalid.name+' · Chọn JPG, PNG hoặc WebP tối đa 12 MB.');
    message();
    for(const file of list)album.push({file,url:URL.createObjectURL(file)});
    draw();
  }
  files.onchange=()=>{add([...files.files]);files.value='';};
  drop.onclick=()=>files.click();
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over');};
  drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');add([...e.dataTransfer.files]);};
  gallery.onclick=e=>{
    const btn=e.target.closest('button');
    if(!btn||pending)return;
    const {left,right,delete:remove}=btn.dataset;
    if(remove!==undefined){
      URL.revokeObjectURL(album.splice(+remove,1)[0].url);
    }else{
      const i=Number(left??right), j=i+(left===undefined?1:-1);
      [album[i],album[j]]=[album[j],album[i]];
    }
    message();draw();
  };
  form.onsubmit=async e=>{
    e.preventDefault();
    if(pending)return;
    if(!name.value.trim())return message('Nhập tên sản phẩm.');
    if(!album.length)return message('Chọn ít nhất một ảnh sản phẩm.');
    message();
    pending=true;
    form.inert=true;
    const label=button.innerHTML;
    button.textContent=state.vision?'Đang phân tích ảnh và viết 5 kịch bản…':'Đang kiểm tra ảnh và viết 5 kịch bản…';
    try{
      const product=await createProduct(name.value,album.map(x=>x.file));
      clear();newProductDraft=null;
      try{await refresh();}
      catch{location.replace('/#home');location.reload();return;}
      sel={code:product.code,variant:'ALL',mode:'photo'};
      go('script');
      say('Đã lưu '+product.code+' và 5 kịch bản A–E trên máy.');
    }catch(err){message(err.message);}
    finally{pending=false;form.inert=false;button.innerHTML=label;}
  };
}
