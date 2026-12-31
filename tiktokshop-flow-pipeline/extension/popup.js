'use strict';
const button = document.querySelector('button');
const message = document.querySelector('[role=status]');
const showError = e => { message.textContent = e.message; };

async function init() {
  const [tab] = await chrome.tabs.query({active:true, currentWindow:true});
  if (!/^https:\/\/flow\.google\.com\/project\/[\w-]+\/?(?:[?#].*)?$/.test(tab?.url)) {
    throw Error('Mở dự án trống trên flow.google.com rồi bấm lại biểu tượng tiện ích.');
  }
  const job = await chrome.runtime.sendMessage({op:'read'});
  if (job.error) throw Error(job.error);
  if (job.state !== 'ready') throw Error('Đã có lượt điền. Xem lại dự án và thẻ Tạo nhanh.');
  document.querySelector('#job').textContent = job.code+'-'+job.variant+' · '+job.title;
  for (const name of job.names) {
    const li = document.createElement('li');
    li.textContent = name;
    document.querySelector('ol').append(li);
  }
  message.textContent = 'Kiểm tra tài khoản Google Flow. Tiện ích gửi các ảnh trên vào dự án đang mở, đặt 9:16 · 360p · 10 giây · x1. Bạn tự bấm Tạo sau khi kiểm tra giá.';
  button.hidden = false;
  button.onclick = async () => {
    button.disabled = true;
    try {
      const target = {tabId:tab.id};
      const [injected] = await chrome.scripting.executeScript({target, files:['composer.js']});
      const [started] = await chrome.scripting.executeScript({
        target:{tabId:tab.id, documentIds:[injected.documentId]},
        func:(url, job) => {
          if (location.href !== url || globalThis.studioBusy) return false;
          globalThis.studioBusy = true;
          globalThis.fillStudioDraft(job).finally(() => { globalThis.studioBusy = false; });
          return true;
        },
        args:[tab.url, job]
      });
      if (!started.result) throw Error('Dự án đã chuyển hoặc đang điền. Kiểm tra lại.');
      window.close();
    } catch (e) { showError(e); }
  };
}
init().catch(showError);
