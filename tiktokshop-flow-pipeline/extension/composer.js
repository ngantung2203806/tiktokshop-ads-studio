// Runs only after the user chooses this project in the extension popup.
// This adapter has no action for submitting, purchasing, signing in or retrying.
(() => {
  'use strict';
  const norm = s => String(s || '').normalize('NFC').replace(/\s+/g,' ').trim();
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const all = css => [...document.querySelectorAll(css)].filter(visible);
  const label = e => norm(e.getAttribute('aria-label') || e.getAttribute('title') || e.innerText);
  const buttons = 'button,[role="button"],[role="menuitem"],[role="radio"],[role="tab"]';
  const check = (ok, message) => { if (!ok) throw Error(message); };
  function one(elements) {
    check(elements.length <= 1, 'Có nhiều điều khiển trùng tên. Kiểm tra lại dự án.');
    return elements[0];
  }
  const button = regex => one(all(buttons).filter(e => regex.test(label(e))));
  const enabled = e => e && !e.disabled && e.getAttribute('aria-disabled') !== 'true';
  const value = e => norm(e.value ?? e.innerText);
  const editors = () => all('textarea,input[type="text"],[contenteditable="true"],[role="textbox"]')
    .filter(e => /bạn muốn tạo|what (would|do) you (like|want) to (create|make)|describe what you/i.test(
      [e.getAttribute('aria-label'),e.getAttribute('placeholder'),e.dataset.placeholder].join(' ')));
  const editor = () => one(editors());
  const chips = () => all('button,[role="button"]').filter(e =>
    /^(thành phần|ingredient)$/i.test(label(e)) && !e.closest('mat-button-toggle,[role="radiogroup"]'));
  const settings = () => button(/^(điều kiện kích hoạt cài đặt|settings trigger|generation settings|open settings)$/i);
  const checked = e => e && (e.getAttribute('aria-checked') === 'true' ||
    e.getAttribute('aria-pressed') === 'true' || e.matches(':checked') ||
    !!e.closest('.mat-button-toggle-checked,[data-state="checked"]'));
  const add = () => button(/^(thêm thành phần vào ô nhập câu lệnh|add (an )?ingredient(s)? to (the )?prompt( box)?|add to prompt box)$/i);
  const picker = () => button(/^(tải nội dung nghe nhìn lên|upload media)$/i);
  const attach = () => button(/^(thêm vào câu lệnh|add to prompt)$/i);
  const uploadReady = name => all('img,[role="img"]').some(e =>
    norm(e.getAttribute('alt') || label(e)).endsWith(name) &&
    /bản xem trước|preview/i.test(e.getAttribute('alt') || label(e)) &&
    (!('complete' in e) || (e.complete && e.naturalWidth > 0)));
  const model = () => button(/^(chọn nhóm mô hình|select model( family)?|choose model( family)?)$/i);
  const radio = re => one(all('[role="radio"],mat-button-toggle button,button[aria-pressed]')
    .filter(e => re.test(label(e))));
  const readQuote = () => {
    const quotes = all('a,[role="link"]').map(label)
      .map(s => /^(\d+) (?:tín dụng|(?:AI )?credits?)$/i.exec(s)).filter(Boolean);
    return quotes.length === 1 ? Number(quotes[0][1]) : null;
  };

  function notice() {
    const host = document.createElement('div');
    host.style.cssText = 'position:fixed;right:18px;top:78px;z-index:2147483647;width:min(340px,85vw)';
    const shadow = host.attachShadow({mode:'closed'});
    const box = document.createElement('div');
    box.style.cssText = 'font:14px/1.55 system-ui;background:#11362e;color:white;padding:16px;border-radius:14px;box-shadow:0 6px 28px #0003';
    const msg = document.createElement('span');
    msg.setAttribute('role','status');
    const close = document.createElement('button');
    close.textContent = 'Đóng';
    close.style.cssText = 'margin-left:10px;color:#b6edc1;background:none;border:0;cursor:pointer';
    close.onclick = () => host.remove();
    close.hidden = true;
    box.append(msg, close);
    shadow.append(box);
    document.body.append(host);
    return (text, end=false) => { msg.textContent = text; close.hidden = !end; };
  }

  function setValue(field, data) {
    if (field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement) {
      const proto = field instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(field, data);
    } else {
      field.textContent = data;
    }
    field.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data}));
    field.dispatchEvent(new Event('change',{bubbles:true}));
  }

  globalThis.fillStudioDraft = async job => {
    const url = location.href;
    const update = notice();
    const message = async (op, extra={}) => {
      const data = await chrome.runtime.sendMessage({op, id:job.id, ...extra});
      check(data && !data.error, data?.error || 'Mất kết nối Flow Studio.');
      return data;
    };
    let claimed = false;
    const guard = () => check(location.href === url, 'Đã chuyển dự án. Dừng điền.');
    async function wait(test, error, timeout=4500) {
      const until = Date.now()+timeout;
      do {
        guard();
        const found = test();
        if (found) return found;
        await new Promise(resolve => setTimeout(resolve,150));
      } while (Date.now()<until);
      throw Error(error);
    }
    function empty(count) {
      guard();
      const field = editor();
      check(field && !value(field) && chips().length === count,
        'Ô nhập đã thay đổi. Giữ nguyên nội dung và kiểm tra lại ảnh.');
      return field;
    }
    function click(el) {
      guard();
      check(enabled(el), 'Thiếu điều khiển hoặc Flow chưa sẵn sàng.');
      el.click();
    }
    const specs = [
      [/^Video$/i,'Video'], [/^(Thành phần|Ingredients)$/i,'Thành phần'],
      [/^x1$/i,'x1'], [/^9:16$/,'9:16'], [/^360p( |$)/i,'360p']
    ];
    async function configure() {
      const agent = button(/^(Tác nhân Flow|Flow agent)$/i);
      check(!agent || !checked(agent), 'Tắt Tác nhân Flow trước khi điền.');
      click(settings());
      for (const [regex, description] of specs) {
        const opt = await wait(() => radio(regex), 'Chọn thủ công Omni 1.2 Flash và '+description+'.');
        if (!checked(opt)) click(opt);
        await wait(() => checked(radio(regex)), 'Không xác nhận được '+description+'.');
      }
      const selector = model();
      check(selector && /omni (1\.2 flash|flash 1\.2)/i.test(norm(selector.innerText)),
        'Chọn Omni 1.2 Flash rồi thử lại.');
      const length = one(all('input[type="range"]').filter(e =>
        /^(độ dài|duration|length)$/i.test(label(e))));
      check(length, 'Không tìm thấy thanh Độ dài.');
      const seconds = () => [...document.querySelectorAll('span,div,output,small,p')]
        .filter(e=>!e.children.length && visible(e)).map(e=>/^(\d+)\s*(giây|s|sec|seconds?)$/i.exec(norm(e.innerText)))
        .filter(Boolean);
      const current = one(seconds());
      check(current, 'Không đọc được thời lượng. Chọn 10 giây.');
      // Flow currently uses a zero-based slider where 12 represents 15 seconds.
      if (Number(current[1]) !== 10) setValue(length,String(+length.value + 10 - Number(current[1])));
      await wait(() => one(seconds())?.[1] === '10', 'Không xác nhận được 10 giây.');
      const safe = () => specs.every(([pattern]) => checked(radio(pattern))) &&
        one(seconds())?.[1] === '10' && /omni (1\.2 flash|flash 1\.2)/i.test(norm(model()?.innerText)) &&
        Number.isInteger(readQuote()) && readQuote() <= job.estimated;
      await wait(safe, 'Không đọc được giá hoặc giá cao hơn dự toán. Kiểm tra trên Flow.');
      await new Promise(resolve=>setTimeout(resolve,350));
      check(safe(), 'Cấu hình hoặc giá đã thay đổi.');
      const quote = readQuote();
      click(settings());
      await wait(()=>!radio(/^Video$/i),'Hãy đóng bảng cài đặt.');
      return quote;
    }
    async function upload(index) {
      const name = job.names[index];
      const image = await message('image',{index});
      check(image.name === name, 'Ảnh không khớp lượt chạy.');
      const raw = atob(image.content);
      const bytes = new Uint8Array(raw.length);
      for (let k=0;k<raw.length;k++) bytes[k]=raw.charCodeAt(k);
      const dt = new DataTransfer();
      dt.items.add(new File([bytes], name, {type:image.mime}));
      empty(index);
      click(add());
      await wait(picker,'Không thấy trình chọn ảnh.');
      const inputs = [...document.querySelectorAll('input[type="file"]')].filter(e =>
        !e.disabled && /image|\.png|\.jpe?g/i.test(e.accept));
      const local = picker().closest('[role=dialog],.cdk-overlay-pane');
      const candidates = inputs.filter(e => local?.contains(e));
      const input = one(candidates.length ? candidates : inputs);
      if (input) {
        input.files = dt.files;
        input.dispatchEvent(new Event('change',{bubbles:true}));
        await wait(()=>uploadReady(name) && enabled(attach()),'Chưa xác minh được ảnh '+name+'. Kiểm tra thủ công.',45000);
        check(chips().length === index, 'Đã có ảnh mới. Dừng để tránh trùng.');
        click(attach());
      } else {
        // Some builds create the file chooser only on demand. Use the editor's
        // standard file paste support instead of opening a native chooser.
        click(add());
        await wait(()=>!picker(),'Hãy đóng bảng chọn ảnh.');
        const field = empty(index);
        field.focus();
        field.dispatchEvent(new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:dt}));
      }
      await wait(()=>chips().length === index+1 && !picker() && !all('[role=progressbar]').length,
        'Kiểm tra ảnh '+name+' trên Flow. Chưa xác minh được ảnh, dừng để tránh trùng.',45000);
      empty(index+1);
    }

    try {
      check(/^https:\/\/flow\.google\.com\/project\/[\w-]+\/?(?:[?#].*)?$/.test(url), 'Mở dự án Google Flow.');
      check(job.names.length >= 1 && job.names.length <= 6 && job.estimated === 10, 'Sai cấu hình Studio.');
      update('Đang kiểm tra ô nhập, cấu hình và giá…');
      empty(0);
      const quote = await configure();
      empty(0);
      const {prompt} = await message('claim');
      claimed = true;
      for (const [i,name] of job.names.entries()) {
        update('Đang thêm ảnh '+(i+1)+'/'+job.names.length+' · '+name);
        await upload(i);
      }
      const field = empty(job.names.length);
      field.focus();
      setValue(field,prompt);
      await wait(()=>editor() && value(editor())===norm(prompt),'Kiểm tra lại prompt trong ô nhập.');
      check(await configure() === quote && value(editor())===norm(prompt) && chips().length===job.names.length,
        'Giá, ảnh hoặc prompt thay đổi. Kiểm tra thủ công.');
      await message('filled',{quote});
      update('Đã điền '+job.code+'-'+job.variant+' · '+job.names.length+' ảnh · '+quote+
        ' credit. Kiểm tra thứ tự ảnh và giá, rồi tự bấm Tạo. Tải bản gốc 360p khi hoàn tất.',true);
      return {ok:true,quote};
    } catch (e) {
      if (claimed) await message('failed').catch(()=>{});
      update('Đã dừng. '+e.message+' Chưa bấm Tạo.',true);
      return {ok:false,error:e.message};
    }
  };
})();
