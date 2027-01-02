'use strict';
let creditState, budgetTimer, budgetEpoch=0, creditFilter='all';
const units=n=>n.toLocaleString('vi-VN',{maximumFractionDigits:2});
const outOfBudget=b=>b.paused||[b.daily,b.monthly].some(p=>p.left!==null&&p.left<state.prices.photo);
const productionToggle=b=>action('productionToggle',b.paused?icon('play')+' Tiếp tục sản xuất':
  icon('pause')+' Tạm dừng sản xuất',b.paused?'resume':'pause',b.paused?'primary':'');
const creditName=r=>r.origin==='manual'?'Chi ngoài Studio':r.code+'-'+r.variant;

async function prepareOnce(route,fields){
  try{return await api(route,fields);}
  catch(e){
    if(!e.duplicate)throw e;
    if(!confirm(e.message+'\n\nBạn đã kiểm tra và vẫn muốn chuẩn bị lại, với một khoản tạm giữ mới?'))
      throw new Error('Đã giữ nguyên lượt cũ.');
    return api(route,{...fields,repeat:e.duplicate});
  }
}
function stopBudgetView(){
  clearTimeout(budgetTimer);
  budgetEpoch++;
  $('#creditBar').hidden=true;
  $('#creditBar').replaceChildren();
}
function rememberBudget(b){
  if(creditState&&b.version<creditState.version)return false;
  creditState=b;
  return true;
}
function creditBar(b){
  if(!rememberBudget(b))return;
  const bar=$('#creditBar');
  bar.hidden=current==='budget'||(!b.paused&&!['quick','queue'].includes(current));
  if(bar.hidden)return;
  const left=p=>p.left===null?'chưa đặt trần':'còn '+units(p.left);
  const warning=b.paused?'Đã tạm dừng':outOfBudget(b)?'Thiếu hạn mức cho lượt mới':
    b.daily.alert||b.monthly.alert?'Sắp hết hạn mức':'Ngân sách';
  bar.classList.toggle('attention',!!(b.paused||b.daily.alert||b.monthly.alert||outOfBudget(b)));
  bar.innerHTML=`<div><a href="#budget">${icon('budget')} ${warning} ${icon('next')}</a>
    <small>Ngày ${left(b.daily)} · Tháng ${left(b.monthly)} · Tạm giữ ${units(b.daily.held)} credit</small></div>
    <div class="actions">${b.pending?link('#budget',b.pending+' chờ đối soát','plain'):''}${productionToggle(b)}</div>`;
  const btn=$('#quickForm button.primary');
  if(btn&&$('#qPlan .qSummary'))btn.disabled=outOfBudget(b);
}
async function syncCreditBar(){
  const tick=budgetEpoch;
  try{
    const summary=await api('budget?summary=1');
    if(tick===budgetEpoch)creditBar(summary);
  }catch(e){if(tick===budgetEpoch&&current==='quick')say(e.message);}
}

async function budgetPage(){
  const tick=budgetEpoch;
  page.innerHTML=sub('Đang đọc sổ credit…');
  async function update(){
    try{
      const data=await api('budget');
      if(tick!==budgetEpoch)return;
      if(!$('#creditLog')||data.version!==creditState?.version||data.today!==creditState?.today||
         data.active!==creditState?.active)drawBudget(data);
    }catch(e){if(tick===budgetEpoch)page.textContent=e.message;}
    if(tick===budgetEpoch)budgetTimer=setTimeout(update,5000);
  }
  await update();
}
function creditPeriod(label,period,day){
  const {limit,spent,held,left,alert}=period,used=spent+held;
  const status=alert==='full'?(used>limit?'Vượt '+units(used-limit):'Đã chạm trần'):
    alert==='near'?'Gần hết':limit===null?'Chưa đặt trần':'Trong hạn mức';
  return `<section class="creditPeriod ${alert}">
    <div class="row"><div class="metric">${icon('calendar')} ${label}</div><span class="badge">${status}</span></div>
    <div class="creditNumber"><strong>${left===null?'—':units(left)}</strong><span>credit còn lại</span></div>
    <div class="creditMeter" aria-label="Đã ghi và tạm giữ">
      <progress max="${Math.max(1,limit||used)}" value="${limit===null?0:used}"></progress>
      <progress max="${Math.max(1,limit||used)}" value="${limit===null?0:spent}"></progress>
    </div>
    <div class="row"><span class="creditKeys">Đã ghi <b>${units(spent)}</b></span>
      <span class="creditKeys hold">Tạm giữ <b>${units(held)}</b></span>
      <span>Trần <b>${limit===null?'—':units(limit)}</b></span></div>
    ${sub(day)}
  </section>`;
}
function drawBudget(b){
  if(!rememberBudget(b))return;
  const day=vnDate(b.today),pending=b.pending;
  page.innerHTML=`<section class="creditHead">
    <div><div class="metric">${icon('budget')} Chi phí sản xuất</div>
    <strong>${b.average===null?'—':units(b.average)} <span>credit / video</span></strong>
    <p>${b.completed} video Flow hoàn tất đã đối soát · Toàn bộ thời gian</p></div>
    <div class="actions">${action('creditLimits','Đặt hạn mức') }${productionToggle(b)}</div>
  </section>
  ${b.paused?'<p class="warning">Đã tạm dừng. Video đang dựng sẽ hoàn tất. Hãy kiểm tra các lượt đã gửi trên Google Flow.</p>':''}
  <div class="creditPeriods">${creditPeriod('Hôm nay',b.daily,day+' · Giờ Việt Nam')}
    ${creditPeriod('Tháng này',b.monthly,day.slice(3)+' · Tháng dương lịch')}</div>
  <section class="creditHistory">
    <div class="row"><h2>Sổ credit</h2><div class="actions">
      ${action('creditManual',icon('plus')+' Ghi chi ngoài Studio')}
      <select id="creditFilter" aria-label="Lọc sổ credit">${choose({all:'Tất cả',pending:'Chờ đối soát ('+pending+')',
        confirmed:'Đã đối soát',local:'MP4 có sẵn'},creditFilter)}</select></div></div>
    ${pending?`<div class="creditPrompt row"><div><b>${pending} lượt cần đối soát · ${units(b.daily.held)} credit tạm giữ</b>
      ${sub('Kiểm tra Flow trước khi ghi. Lượt chưa đối soát vẫn giữ hạn mức khi sang ngày mới.')}</div>
      ${action('creditPending','Xem các lượt')}</div>`:''}
    <div id="creditLog"></div>
    <details><summary>Cách tính và phạm vi kiểm soát</summary>
      <p>Studio giữ mức dự kiến cho mỗi lượt Tạo nhanh, kể cả khi mở từ hàng đợi. Báo giá chỉ để tham khảo. Sau khi đóng lượt, ghi số thực tế trên Flow, kể cả khi bằng 0.</p>
      <p>Trần ngày và tháng cùng áp dụng. Cảnh báo ở 80%. Bỏ trống để không đặt trần. Đặt 0 để chỉ hậu kỳ trên máy.</p>
      <p>Bình quân tính trên các lượt Flow có video và chi phí đã xác nhận. Bản 10 giây, bản có ảnh kết và bản lồng tiếng cùng lượt chỉ tính một lần.</p>
      <p>Sổ này lưu trên máy. Studio không đọc số dư Google, không cộng lại chi phí ở Lịch đăng và không chặn thao tác bên ngoài Studio.</p>
    </details>
  </section>`;
  $('#creditFilter').onchange=e=>{creditFilter=e.target.value;creditLog();};
  creditLog();
}
function creditLog(){
  const b=creditState;
  const rows=b.entries.filter(r=>creditFilter==='all'||(creditFilter==='pending'&&r.actual===null)||
    (creditFilter==='confirmed'&&r.actual!==null&&['manual','flow'].includes(r.origin))||
    (creditFilter==='local'&&['legacy','local'].includes(r.origin)));
  $('#creditLog').innerHTML=rows.map(r=>{
    const live=r.id===b.active,local=['legacy','local'].includes(r.origin);
    const label=live?'Đang chạy':r.actual===null?'Chờ đối soát':local?'MP4 có sẵn':'Đã ghi';
    const detail=r.origin==='flow'?`Dự kiến ${units(r.estimate)} · Báo giá ${r.quote===null?'—':units(r.quote)}`:
      r.origin==='manual'?'Ghi thủ công':r.origin==='legacy'?'Video cũ · Chưa rõ chi phí':'Hậu kỳ trên máy';
    return `<div class="entry creditRow">
      <div class="grow"><b>${esc(creditName(r))}</b> <span class="badge ${r.actual===null?'pending':''}">${label}</span>
      ${sub(vnDate(r.day)+(r.time?' · Mở lượt lúc '+esc(r.time):'')+' · '+detail)}</div>
      <strong>${r.actual===null||r.origin==='legacy'?'—':units(r.actual)} credit</strong>
      <div class="actions">${r.video?link('/api/video/'+r.video,icon('download')+' MP4'):''}
      ${live?link('#quick','Mở lượt'):local?'':action('creditSettle',r.actual===null?'Đối soát':'Sửa',r.id,r.actual===null?'primary':'plain')}</div>
    </div>`;
  }).join('')||`<div class="empty">${icon('credit')}<div><b>${b.entries.length?'Không có lượt phù hợp':'Chưa ghi nhận lượt nào'}</b>
    ${sub('Chi phí sẽ xuất hiện khi bạn chuẩn bị một video hoặc ghi chi ngoài Studio.')}</div>${link('#queue','Mở hàng đợi')}</div>`;
}
async function applyBudget(data){
  const result=await api('budget',data);
  modal.close();
  if(current==='budget')drawBudget(result);
  else{
    creditBar(result);
    if(current==='queue'&&board?.data)await queueCommand();
    if(current==='quick'&&quickJob?.state==='waiting')await quickPage();
  }
  return result;
}
function creditLimits(){
  const {daily,monthly,version}=creditState;
  popup('Đặt hạn mức credit',`<form class="stack" id="limitsForm">
    <div class="pair">${[[daily,'daily','Mỗi ngày'],[monthly,'monthly','Mỗi tháng']].map(([p,name,label])=>
    `<label>${label}<input name="${name}" type="number" min="0" max="10000000" step="1" value="${p.limit??''}" placeholder="Không giới hạn"></label>`).join('')}</div>
    ${sub('Để trống nếu chưa đặt trần. Nhập 0 để chặn lượt Flow mới. Studio cảnh báo khi đã ghi và tạm giữ từ 80% hạn mức.')}
    <button class="primary">Lưu hạn mức</button></form>`);
  $('#limitsForm').onsubmit=e=>submit(e,async d=>{
    const value=v=>v===''?null:Number(v);
    await applyBudget({op:'limits',daily:value(d.daily),monthly:value(d.monthly),version});
    say('Đã lưu hạn mức trên máy.');
  });
}
async function creditEntry(id){
  const b=await api('budget'),r=id&&b.entries.find(x=>x.id===id);
  if(id&&!r)throw new Error('Không tìm thấy lượt này trong sổ credit.');
  if(id&&id===b.active)throw new Error('Chờ kết thúc hoặc dừng theo dõi trước khi đối soát.');
  if(modal.open)modal.close();
  popup(r?'Đối soát · '+esc(creditName(r)):'Ghi chi ngoài Studio',`<form class="stack" id="entryForm">
    ${r?.origin==='flow'?`<div class="hint">Dự kiến ${units(r.estimate)} credit · Báo giá ${r.quote===null?'chưa có':units(r.quote)+' credit'}</div>`:
      sub('Chỉ ghi khoản chưa có trong sổ để tránh cộng hai lần.')}
    <div class="pair"><label>Ngày trừ credit<input required type="date" name="day" max="${b.today}" value="${r?.day||b.today}"></label>
      <label>Credit thực tế<input required type="number" min="${r?0:1}" max="10000000" step="1" name="actual" value="${r?.actual??''}" placeholder="Nhập số đã trừ"></label></div>
    ${sub('Đối chiếu trên Google Flow. Chỉ ghi 0 nếu chắc chắn không bị trừ credit.')}
    <div class="actions"><button type="submit" class="primary">Lưu chi phí</button>
    ${r?.actual===null?action('creditZero','Không bị trừ · 0 credit'):''}</div>
  </form>`);
  $('#entryForm').onsubmit=e=>submit(e,async data=>{
    await applyBudget({op:r?'settle':'manual',id,version:b.version,day:data.day,actual:Number(data.actual)});
    say('Đã ghi '+data.actual+' credit.');
  });
}
const budgetActions={
  creditLimits,creditSettle:creditEntry,creditManual:()=>creditEntry(),
  creditPending:()=>{creditFilter='pending';$('#creditFilter').value=creditFilter;creditLog();},
  creditZero:()=>{
    const form=$('#entryForm');
    form.elements.actual.value=0;
    form.requestSubmit(form.querySelector('[type=submit]'));
  },
  productionToggle:async op=>{
    if(op==='pause'&&!confirm('Dừng theo dõi và chặn lượt mới? Studio sẽ hoàn tất video đang dựng. Lượt đã gửi trên Google Flow vẫn có thể chạy.'))return;
    await applyBudget({op,version:creditState.version});
    say(op==='pause'?'Đã tạm dừng sản xuất.':'Đã mở lại sản xuất. Bạn có thể chọn lượt tiếp theo.');
  }
};
