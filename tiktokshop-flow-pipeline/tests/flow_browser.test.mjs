import test from 'node:test';
import assert from 'node:assert/strict';
import {download, draft, generate} from '../scripts/flow_browser.mjs';

function fixture() {
  const view = {
    state: 'draft', budget: null, reserved_credits: 0,
    current: {id: 'S09-KB1-A', prompt: 'Just a jacket.', inputs: ['/run/model.png','/run/coat.png'],
              mode: 'Ingredients', duration: 15, resolution: '360p', model: 'Omni Flash 1.2',
              estimated_credits: 20},
  };
  const events = [];
  const files = [];
  let settings = {};
  const editor = {value: '', fill: async s => {editor.value = s;}, evaluate: fn => fn(editor)};
  const tab = {
    url: () => 'https://flow.google.com/project/example',
    waitForEvent: async name => {
      events.push(name);
      if (name === 'download') return {path: async () => '/run/result.mp4'};
      return {setFiles: async ([p]) => files.push(p.split('/').pop())};
    },
  };
  const ui = {
    editor, readQuote: async () => 20, readAttachments: async () => files, readSettings: async () => settings,
    configure: async s => { settings = {...s}; }, openUpload: i => events.push('add-' + i),
    awaitUpload: i => events.push('loaded-' + i),
    generate: {isEnabled: async () => true, click: async () => events.push('click')},
  };
  const reserve = async (id, quote) => {
    events.push('reserve');
    return {id, quoted_credits: quote, current: view.current, state: 'reserved_once'};
  };
  return {view, events, files, tab, ui, reserve};
}

test('Draft loads one ordered file at a time and cannot spend', async () => {
  const {view, events, tab, ui, reserve} = fixture();
  await draft(tab, view, ui);
  assert.equal(ui.editor.value, view.current.prompt);
  await assert.rejects(generate(tab, view, ui, reserve), /Preview/);
  assert.deepEqual(events, ['filechooser','add-0','loaded-0','filechooser','add-1','loaded-1']);
});

test('Click follows reservation, never counts as a completed output', async () => {
  const {view, events, tab, ui, reserve} = fixture();
  view.state = 'ready';
  view.budget = 20;
  await draft(tab, view, ui);
  assert.equal((await generate(tab, view, ui, reserve)).state, 'pending');
  assert.deepEqual(events.slice(-2), ['reserve','click']);
  assert.equal(await download(tab, {click: () => events.push('save')}), '/run/result.mp4');
  assert.deepEqual(events.slice(-2), ['download','save']);
});

test('Stop on a wrong origin, stale form, reorder, missing quote or wrong output count', async () => {
  for (const change of [
    ({tab}) => {tab.url = () => 'https://flow.google.com.example.org/';},
    ({ui}) => {ui.editor.value = 'Another product';},
    ({files}) => files.reverse(),
    ({ui}) => {ui.readQuote = async () => null;},
    ({ui}) => {ui.readQuote = async () => 60;},
    async ({ui}) => {(await ui.readSettings()).outputs = 2;},
  ]) {
    const f = fixture();
    f.view.state = 'ready';
    f.view.budget = 20;
    await draft(f.tab, f.view, f.ui);
    await change(f);
    await assert.rejects(generate(f.tab, f.view, f.ui, f.reserve));
    assert(!f.events.includes('reserve') && !f.events.includes('click'));
  }
});

test('Extend needs a verified 10s source both at draft time and before spending', async () => {
  const {view, events, tab, ui, reserve} = fixture();
  const source_id = view.current.id;
  view.current = {...view.current, source_id, id: source_id+'-EXT', mode:'Extend', inputs:[],
                  duration:5, estimated_credits:5};
  view.state = 'ready';
  view.budget = 15;
  view.reserved_credits = 10;
  ui.readQuote = async () => 5;
  await assert.rejects(draft(tab, view, ui), /10s source/);
  ui.editor.value = '';
  ui.readExtensionSource = async () => source_id;
  await draft(tab, view, ui);
  ui.readExtensionSource = async () => 'other';
  await assert.rejects(generate(tab, view, ui, reserve), /10s source/);
  assert.deepEqual(events, []);
  ui.readExtensionSource = async () => source_id;
  await generate(tab, view, ui, reserve);
  assert.deepEqual(events, ['reserve','click']);
});

test('Never click after a price change between reservation and submit', async () => {
  const {view, events, tab, ui, reserve} = fixture();
  view.state = 'ready';
  view.budget = 20;
  await draft(tab, view, ui);
  await assert.rejects(generate(tab, view, ui, async (...args) => {
    ui.readQuote = async () => 21;
    return reserve(...args);
  }), /Quote changed/);
  assert(!events.includes('click'));
});
