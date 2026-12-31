'use strict';
// Shared view helpers and navigation live in app.js. All scores come from the local server.
let scope='', panel='overview', csvText='', nextCheck;
const findRow=id=>state.records.find(e=>e.id===id);
const viNumber=(n)=>n==null?'—':Number(n).toLocaleString('vi-VN',{maximumFractionDigits:2});
const percent=n=>n==null?'—':viNumber(n)+'%';
const dateHour=at=>vnDate(at)+' · '+at.slice(11);
const matches=e=>!scope||e.code===scope;
const postedRows=()=>items('event').filter(e=>e.status==='posted'&&matches(e)).sort(byTime);
const info48=e=>state.insights.posts[e.id];
function measureButton(r){
  const info=info48(r);
  if(info.state==='waiting') return tag('Đủ 48h · '+dateHour(info.deadline));
  return action('measure',info.state==='measured'?'Sửa số liệu':'Nhập số liệu',r.id,
    info.state==='measured'?'':'primary');
}
function insightReminder(){
  const entries=Object.values(state.insights.posts);
  const due=entries.filter(i=>i.state==='ready').length;
  return entries.length?`<section class="row insightNotice"><div>${title(due?due+' bài đã đủ 48 giờ':'Hiệu quả sau 48 giờ')}
    ${sub(state.insights.totals.count+' bài có số liệu · '+entries.filter(i=>i.state==='waiting').length+' bài đang chờ đủ giờ')}</div>
    ${action('open48', (due?'Nhập số liệu':'Xem phân tích')+' '+icon('arrow'),due?'queue':'overview')}</section>`:'';
}
function metricsForm(id){
  const event=findRow(id), old=event.result48;
  const field=(label,name,extra='')=>`<label>${label}<input type="number" name="${name}" min="0"
    value="${old?.[name]??''}" ${name==='revenue'?'':'required'} ${extra}></label>`;
  popup('Kết quả 48 giờ đầu',`<form id="numbers" class="stack">
    <div><b>${esc(event.code+' · '+event.title)}</b>
      ${sub(dateHour(event.at)+' đến '+dateHour(info48(event).deadline)+' · Giờ Việt Nam')}</div>
    <div class="hint">Dùng số liệu trong đúng 48 giờ đầu kể từ khi đăng, kể cả khi nhập muộn.</div>
    <div class="pair">${field('Lượt xem','views')}${field('Tỷ lệ xem ≥ 3 giây (%)','retention','max="100" step="any"')}
      ${field('Lượt bấm sản phẩm','clicks')}${field('Số đơn','orders')}</div>
    ${field('Doanh thu (đồng, tùy chọn)','revenue','placeholder="Để trống nếu chưa có dữ liệu"')}
    <div id="ratios" class="row"></div>
    <div class="actions">${old?action('clearResult','Xóa số liệu',id,'danger'):''}<button class="primary">Lưu kết quả</button></div></form>`);
  const form=$('#numbers');
  form.oninput=()=>{
    const {views,clicks,orders}=form.elements;
    const rate=(a,b)=>a.value!==''&&Number(b.value)>0?percent(100*Number(a.value)/Number(b.value)):'—';
    $('#ratios').textContent=`Tỷ lệ bấm  ${rate(clicks,views)}   ·   Đơn trên lượt bấm  ${rate(orders,clicks)}`;
  };
  form.oninput();
  form.onsubmit=e=>submit(e,async d=>{
    const values=Object.fromEntries(Object.entries(d).map(([k,v])=>[k,v===''?null:Number(v)]));
    await record(event,values);
  });
}
async function record(event,values){
  await api('metrics',{id:event.id,modified:event.modified,result48:values});
  modal.close();
  await refresh();
  render();
  say(values?'Đã cập nhật phân tích 48 giờ.':'Đã xóa số liệu. Bài vẫn có trong lịch.');
}
function kpis(stats48){
  const m=stats48;
  const cards=[['library','Lượt xem',m.views,m.count+' bài có số liệu'],
    ['analytics','Bấm sản phẩm',m.clicks,'Tỷ lệ bấm '+percent(m.ctr)],
    ['product','Đơn hàng',m.orders,'Đơn / lượt bấm '+percent(m.cvr)],
    ['credit','Doanh thu',m.revenue,m.reported+' / '+m.count+' bài ghi doanh thu']];
  return `<div class="metrics performance">${cards.map(([i,title,v,description])=>`<section>
    <div class="metric"><span class="symbol ${i}">${icon(i)}</span>${title}</div>
    <strong>${viNumber(v)}${i==='credit'&&v!=null?' ₫':''}</strong><small>${description}</small></section>`).join('')}</div>`;
}
function breakdown(m){
  const bars=[['Xem ít nhất 3 giây',m.retention,'Trên tổng lượt xem'],
    ['Bấm sản phẩm',m.ctr,viNumber(m.clicks)+' / '+viNumber(m.views)+' lượt xem'],
    ['Đặt hàng',m.cvr,viNumber(m.orders)+' / '+viNumber(m.clicks)+' lượt bấm']];
  return `<section class="bars48">${title('Từ lượt xem đến đơn hàng',tag('48 giờ đầu'))}
    ${bars.map(([k,v,h],i)=>`<div><div class="row"><b>${k}</b><strong>${percent(v)}</strong></div>
      <progress class="${['photo','extend','full'][i]}" value="${v??0}" max="100"></progress>${sub(h)}</div>`).join('')}</section>`;
}
function plan48(code,p){
  if(!p.proposal)return `<section class="stack">${title(esc(code)+' · Chờ thêm dữ liệu')}
    <p>Chưa có nhóm nào đủ ${state.insights.min_clicks} lượt bấm và ít nhất 1 đơn.</p>
    ${sub('Tiếp tục đo các bài cùng mã, kịch bản và phương án trước khi chọn bài gốc.')}
    ${action('panel','Xem bài cần đo','queue')}</section>`;
  const q=p.proposal, source=findRow(q.source), best=p.leader;
  return `<section class="recommend stack">
    <div class="row">${tag(code+' · Kịch bản '+q.variant)}<span>${names[q.mode]}</span></div>
    <h2>Thử hai cách mở đầu</h2>
    <p>${esc(source.title)}</p>
    <div class="why">Nhóm này có <b>${viNumber(best.orders)} đơn / ${viNumber(best.clicks)} lượt bấm</b>
    (${percent(best.cvr)}) trên ${best.count} bài. ${q.learned?'Giữ câu mở đầu có tỷ lệ đơn cao hơn ở lần thử trước.':'Giữ nguyên thân bài, đổi câu mở đầu.'}</div>
    ${arms(q)}
    ${action('saveAB',icon('plus')+' Lưu thử nghiệm A/B',code,'primary')}
  </section>`;
}
function arms(q){
  return `<div class="arms">${['A','B'].map(k=>`<div><b>${k}</b>${esc(q.hooks[k])}</div>`).join('')}</div>`;
}
function rankingTable(groups) {
  return `<section class="stack">${title('So sánh kịch bản',action('method','Cách tính','','plain'))}
    <div class="scroll"><table><thead><tr><th>Sản phẩm / Kịch bản</th><th>Bài</th><th>Lượt xem</th><th>Xem ≥ 3s</th>
      <th>Bấm</th><th>Tỷ lệ bấm</th><th>Đơn</th><th>Đơn / bấm</th></tr></thead><tbody>
      ${groups.flatMap(([code,p])=>p.ranking.map((r,i)=>`<tr>
        <td><button class="plain" data-action="filter48" data-id="${code}">${esc(code)} · ${r.variant} · ${names[r.mode]}</button>
          ${i===0&&p.leader?tag('Gợi ý thử'):''}
          ${p.clicks?.source===r.source?tag('Tỷ lệ bấm cao'):''}
          ${!r.eligible?'<small>Chưa đủ dữ liệu</small>':''}</td>
        <td data-heading="Bài">${r.count}</td><td data-heading="Lượt xem">${viNumber(r.views)}</td>
        <td data-heading="Xem ≥ 3s">${percent(r.retention)}</td><td data-heading="Bấm">${viNumber(r.clicks)}</td>
        <td data-heading="Tỷ lệ bấm">${percent(r.ctr)}</td><td data-heading="Đơn">${viNumber(r.orders)}</td>
        <td data-heading="Đơn / bấm"><b>${percent(r.cvr)}</b></td></tr>`)).join('')}
    </tbody></table></div>
    ${sub('So sánh trong từng mã sản phẩm. Mức chuyển đổi quan sát được có thể chịu ảnh hưởng của giá, nguồn truy cập và thời điểm đăng.')}</section>`;
}
function report48(overview,ready,waiting){
  const groups=Object.entries(overview.products).filter(([code])=>!scope||code===scope)
    .sort((a,b)=>Number(!!b[1].proposal)-Number(!!a[1].proposal)||b[1].stats.orders-a[1].stats.orders);
  const m=scope?overview.products[scope]?.stats:overview.totals;
  if(!m?.count) return `<section class="welcome48"><div class="symbol">${icon('analytics')}</div>
    <h2>${ready?ready+' bài đã đủ 48 giờ':'Đo hiệu quả video sau 48 giờ'}</h2>
    <p>${ready?'Nhập kết quả để so sánh kịch bản và tìm cách mở đầu cho video tiếp theo.':
      waiting?'Đang chờ '+waiting+' bài đủ thời gian. Bạn có thể xem mốc đo cho từng bài.':
      'Ghi lại giờ đăng thực tế của video. Sau 48 giờ, nhập lượt xem, tỷ lệ xem 3 giây, lượt bấm sản phẩm và số đơn.'}</p>
    <div class="actions">${ready||waiting?action('panel','Xem danh sách','queue','primary'):action('posted','Thêm bài đã đăng','','primary')}
      ${action('method','Cách tính')}</div></section>`;
  return kpis(m)+`<div class="duo48">${breakdown(m)}${plan48(...groups[0])}</div>`+
    rankingTable(groups)+(groups.length>1?`<div class="duo48">${groups.slice(1).map(g=>plan48(...g)).join('')}</div>`:'');
}
function queue48(records){
  const sets=[['ready','Đã đến giờ đo'],['waiting','Chưa đủ 48 giờ'],['measured','Đã đo']];
  return sets.map(([status,name])=>{
    const list=records.filter(e=>info48(e).state===status);
    if(!list.length)return '';
    return `<section>${title(name,tag(list.length))}
      ${list.map(e=>{
        const p=info48(e),m=p.stats;
        return `<div class="entry">${tag(e.code+' · '+e.variant)}
          <div class="grow"><b>${esc(e.title)}</b>${sub('Đăng '+dateHour(e.at)+' · Đủ 48 giờ '+dateHour(p.deadline))}
          ${m?sub(`${viNumber(m.views)} lượt xem · ≥ 3s ${percent(m.retention)} · ${viNumber(m.clicks)} bấm · ${viNumber(m.orders)} đơn · Đơn / bấm ${percent(m.cvr)}`):''}</div>
          ${p.state!=='waiting'?measureButton(e):''}${action('edit','Chi tiết',e.id)}</div>`;
      }).join('')}</section>`;
  }).join('')||`<section class="empty">Chưa có bài đã đăng trong lựa chọn này. ${action('posted','Thêm bài đã đăng')}</section>`;
}
function testView(t){
  const status=state.insights.tests[t.id],source=findRow(t.source);
  const output=findRow(t.outputs.A);
  const verdict={waiting:'Chờ kết quả hai bài',small:'Chưa đủ lượt bấm',tie:'Tỷ lệ đơn ngang nhau',
    A:'Mở A có tỷ lệ đơn cao hơn',B:'Mở B có tỷ lệ đơn cao hơn'}[status.verdict];
  return `<section class="stack">
    <div class="row"><div><h2>${esc(t.code)} · Kịch bản ${t.variant} · ${esc(t.title)}</h2>
      ${sub(`${names[t.mode]} · ${source?'Bài gốc đăng '+dateHour(source.at):'Bài gốc đã xóa'}`)}</div>${tag(verdict)}</div>
    ${output?warnings(output):''}
    <div class="pair">${['A','B'].map((side,i)=>{
      const event=findRow(status.events[i]), file=findRow(t.outputs[side]);
      const m=event&&info48(event)?.stats;
      return `<article class="cut stack"><div class="row">${tag('Mở '+side+' · 0–3s')}
        ${action('copyAB',icon('copy')+' Sao chép',t.id+side,'plain')}</div><h3>${esc(t.hooks[side])}</h3>
        ${m?sub(`${viNumber(m.views)} lượt xem · ${viNumber(m.clicks)} lượt bấm · ${m.orders} đơn · ${percent(m.cvr)} đơn / bấm`):
           sub(event?stats[event.status]+' · '+(event.at?dateHour(event.at):'Chưa có giờ'):'Chưa lên lịch')}
        <div class="actions">
        ${file?.available?link('/api/video/'+file.id,icon('download')+' MP4 '+side):file?tag('Chưa tải tệp về'):''}
        ${event?action('edit','Chi tiết',event.id):action('scheduleAB','Lên lịch '+side,t.id+side)}
        ${event?.status==='posted'?measureButton(event):''}</div></article>`;
    }).join('')}</div>
    <div class="row"><div class="grow"><b>3–15 giây · Dùng chung hình và tiếng</b>
    ${sub('Giữ nguyên phần giới thiệu sản phẩm, lời mời xem giỏ hàng và âm thanh của bản gốc. Chỉ thay chữ mở đầu.')}</div>
    ${link('/api/experiment.txt?id='+t.id,icon('download')+' Kịch bản TXT')}
    ${!t.outputs.A&&!status.events.some(Boolean)?action('makeAB','Xuất hai MP4',t.id,'primary'):''}</div>
  </section>`;
}
function testsView(){
  return items('ab').filter(matches).map(testView).join('')||`<section class="empty">${icon('script')}
    <div class="grow"><b>Chưa lưu thử nghiệm nào</b>${sub('Khi có nhóm chuyển đổi đủ dữ liệu, lưu đề xuất ở phần Phân tích.')}</div>
    ${action('panel','Xem phân tích','overview')}</section>`;
}
function analytics(){
  const report=state.insights, list=postedRows();
  const ready=list.filter(r=>info48(r).state==='ready').length;
  const waiting=list.filter(r=>info48(r).state==='waiting').length;
  const tabs={overview:'Phân tích',queue:`Bài đã đăng · ${list.length}`,tests:'Thử nghiệm A/B'};
  page.innerHTML=`<div class="row top48">
    <select aria-label="Sản phẩm cần phân tích" id="scope">${choose({'':'Tất cả sản phẩm',...products()},scope)}</select>
    <div class="actions">${action('posted',icon('plus')+' Bài đã đăng')}
      ${action('uploadCSV','Nhập CSV') }
      ${link('/api/metrics.csv?code='+scope,icon('download')+' Báo cáo CSV')}</div>
    </div>
    <div class="row"><div class="actions panels">${Object.entries(tabs).map(([k,v])=>action('panel',v,k,k===panel?'chosen':'')).join('')}</div>
    ${ready?action('panel',icon('clock')+' '+ready+' bài cần đo','queue','due48'):sub('Giờ Việt Nam · Cập nhật '+dateHour(report.local_time))}</div>
    ${panel==='queue'?queue48(list):panel==='tests'?testsView():report48(report,ready,waiting)}`;
  $('#scope').onchange=e=>{scope=e.target.value;analytics();};
}
function showMethod(){
  popup('Cách tính sau 48 giờ',`<div class="stack">
    <p>Chỉ dùng số liệu 48 giờ đầu của bài đã đăng đủ 48 giờ. Lượt xem là trọng số của tỷ lệ xem ít nhất 3 giây.</p>
    <p>Tỷ lệ bấm = tổng lượt bấm / tổng lượt xem. Tỷ lệ chuyển đổi = tổng đơn / tổng lượt bấm. Dấu “—” chỉ số liệu còn thiếu hoặc không có mẫu số.</p>
    <p>Trong từng sản phẩm, nhóm theo kịch bản A–E và phương án. Nhãn tỷ lệ bấm cao cần ít nhất ${state.insights.min_views} lượt xem. Nhóm đề xuất cần ít nhất ${state.insights.min_clicks} lượt bấm và một đơn.</p>
    <p>Để giảm ảnh hưởng của mẫu nhỏ, khi xếp hạng nhóm và chọn bài gốc, Studio cộng thêm ${state.insights.min_clicks} lượt bấm giả định ở tỷ lệ chuyển đổi chung của sản phẩm. Bảng luôn hiển thị tỷ lệ thực tế.</p>
    <p>A/B so sánh tỷ lệ đơn quan sát khi mỗi bản đã đủ ${state.insights.min_clicks} lượt bấm. Chưa thể kết luận nguyên nhân từ chênh lệch này.</p>
  </div>`);
}
function importForm(){
  csvText='';
  popup('Nhập kết quả từ CSV',`<div class="stack">
    ${link('/api/metrics.csv?template=1&code='+scope,icon('download')+' Tải mẫu cho bài đến hạn')}
    <p>Mẫu chỉ gồm bài đủ 48 giờ chưa có số liệu trong bộ lọc này. Điền các cột cuối, giữ nguyên mã và thời gian. Bỏ trống cả dòng số liệu để bỏ qua.</p>
    ${sub('views = lượt xem · retention = % xem 3 giây · clicks = lượt bấm · orders = số đơn · revenue = doanh thu VND nếu có.')}
    <label>CSV UTF-8, phân cách bằng dấu phẩy<input id="csv48" type="file" accept=".csv,text/csv"></label>
    ${action('checkCSV','Xem trước')}
    <div id="import48"></div>
  </div>`);
  $('#csv48').onchange=()=>{csvText='';$('#import48').replaceChildren();};
}
async function previewCSV(){
  const input=$('#csv48'),file=input.files[0];
  if(!file||file.size>1024*1024)throw new Error('Chọn tệp CSV tối đa 1 MB.');
  const text=await file.text();
  const report=await api('metrics/csv',{csv:text,preview:true});
  if(!input.isConnected||input.files[0]!==file)return;
  csvText=text;
  $('#import48').innerHTML=`<div class="stack"><b>${report.updates.length} bài sẽ được cập nhật</b>
    <div class="csvList">${report.updates.map(r=>`<p>${esc(r.title)} · ${r.result48.views} lượt xem · ${r.result48.orders} đơn</p>`).join('')}</div>
    ${action('confirmCSV','Xác nhận nhập','','primary')}</div>`;
}
function makeAB(id){
  const t=findRow(id);
  const clips=items('video').filter(v=>v.code===t.code&&v.available&&Math.abs(v.duration_sec-15)<=.25);
  const file=clips.find(v=>v.id===t.video);
  const options=file?[file]:clips;
  popup('Xuất cặp video A/B',`<div class="stack">${arms(t)}
    <p>Studio thêm chữ ở 3 giây đầu, giữ âm thanh chung và dùng lại cùng một đoạn 12 giây cho hai bản. Mỗi bản 1080 × 1920, 30 hình/giây.</p>
    ${sub('Chọn đúng clip gốc 15 giây, chưa có câu mở đầu chèn sẵn. Xem lại vị trí chữ trước khi đăng.')}
    ${options.length?`<label>Video gốc ${esc(t.code)}<select id="original48">${choose(
      {...(file?{}:{'':'Chọn clip trong thư viện'}),...Object.fromEntries(options.map(v=>[v.id,v.title]))},file?.id||'')}</select></label>
      ${action('renderAB','Xuất hai bản trên máy',id,'primary')}`:
      `<p class="warning">Chưa có video phù hợp trên máy. Hãy thêm video ${esc(t.code)} dài 15 giây vào thư viện hoặc tải xuống qua Drive.</p>
      ${action('addSource','Thêm video',t.code)}`}
    <div id="renderProgress"></div>
  </div>`);
}
const analyticsActions={
  open48:key=>{scope='';panel=key;go('analytics');},
  method:showMethod,
  panel:key=>{panel=key;analytics();},
  filter48:code=>{scope=code;analytics();window.scrollTo(0,0);},
  posted:()=>schedule({code:scope||sel.code,status:'posted',at:state.insights.local_time}),
  measure:metricsForm,
  clearResult:id=>{if(confirm('Xóa số liệu 48 giờ của bài này?'))return record(findRow(id),null);},
  uploadCSV:importForm,
  checkCSV:previewCSV,
  confirmCSV:async()=>{
    const r=await api('metrics/csv',{csv:csvText,preview:false});
    csvText='';modal.close();panel='overview';await refresh();render();say('Đã cập nhật '+r.updates.length+' bài.');
  },
  saveAB:async code=>{
    await api('test',{code,proposal:state.insights.products[code].proposal});
    scope=code;panel='tests';await refresh();render();say('Đã lưu cặp kịch bản thử.');
  },
  copyAB:async key=>{
    const t=findRow(key.slice(0,-1));
    await navigator.clipboard.writeText(`${t.code} · ${t.title}\n0–3s · ${t.hooks[key.at(-1)]}\n3–15s · Dùng lại hình và âm thanh từ cùng bài gốc.`);
    say('Đã sao chép kịch bản.');
  },
  makeAB,
  addSource:code=>{modal.close();sel.code=code;upload(false);},
  renderAB:async id=>{
    const t=findRow(id),video=$('#original48').value;
    if(!video)throw new Error('Vui lòng chọn clip gốc.');
    $('#renderProgress').textContent='Đang dựng hai video bằng FFmpeg…';
    try {
      await api('test/render',{id,video,modified:t.modified});
      modal.close();await refresh();render();say('Đã lưu hai MP4 vào thư viện.');
    } finally {if($('#renderProgress'))$('#renderProgress').textContent='';}
  },
  scheduleAB:key=>{
    const t=findRow(key.slice(0,-1)),arm=key.at(-1);
    schedule({experiment:t.id,arm,code:t.code,variant:t.variant,mode:t.mode,
      title:`Mở ${arm} · ${t.hooks[arm]}`,actual:0,video:t.outputs[arm]||''});
  }
};
function scheduleCheck(){
  clearTimeout(nextCheck);
  const deadlines=Object.values(state.insights.posts).filter(e=>e.state==='waiting').map(e=>Date.parse(e.deadline+':00+07:00'));
  if(!deadlines.length)return;
  const delay=Math.max(1000,Math.min(...deadlines)-Date.now()+500);
  nextCheck=setTimeout(async()=>{
    if(modal.open||document.hidden){nextCheck=setTimeout(scheduleCheck,30000);return;}
    try{
      await refresh();
      if(!modal.open&&['home','analytics','calendar'].includes(current))render();
    }catch{nextCheck=setTimeout(scheduleCheck,30000);}
  },Math.min(delay,2147483647));
}
