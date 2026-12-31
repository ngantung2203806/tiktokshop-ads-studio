'use strict';
// Run fetch in the open dashboard's isolated world. Never relax the Python
// server's same-origin checks, expose CORS, or send file paths to Google.
async function exchange(request) {
  const node = document.querySelector('#quickSession[data-job]');
  if (location.hostname !== '127.0.0.1' || location.hash !== '#quick' ||
      !document.querySelector('meta[name="flow-studio"][content="4"]') || !node ||
      (request.id && request.id !== node.dataset.job)) return null;
  const response = await fetch('/api/quick/bridge', {
    method:'POST', redirect:'error', credentials:'omit',
    headers:{'Content-Type':'application/json','X-Flow':'studio'},
    body:JSON.stringify({...request,id:node.dataset.job})
  });
  return response.json();
}

async function relay(request, sender) {
  const popup = sender.url === chrome.runtime.getURL('popup.html');
  const project = /^https:\/\/flow\.google\.com\/project\/[\w-]+\/?(?:[?#].*)?$/.test(sender.url);
  if (sender.id !== chrome.runtime.id || !(popup && request.op === 'read' ||
      project && sender.frameId === 0 && /^[a-f0-9]{32}$/.test(request.id) &&
      ['claim','image','filled','failed'].includes(request.op))) {
    throw Error('Sai trang hoặc tác vụ.');
  }
  const tabs = (await chrome.tabs.query({url:'http://127.0.0.1/*'})).filter(tab => {
    const url = new URL(tab.url);
    return url.pathname === '/' && url.hash === '#quick' && tab.title?.endsWith('· Flow Studio');
  });
  if (tabs.length !== 1) throw Error('Mở đúng một thẻ Tạo nhanh của Flow Studio trong hồ sơ Chrome này.');
  const [answer] = await chrome.scripting.executeScript({
    target:{tabId:tabs[0].id}, func:exchange, args:[request]
  });
  if (!answer?.result) throw Error('Hãy chuẩn bị một lượt mới trong thẻ Tạo nhanh.');
  return answer.result;
}

chrome.runtime.onMessage.addListener((request, sender, respond) => {
  relay(request, sender).then(respond, error => respond({error:error.message}));
  return true;
});
