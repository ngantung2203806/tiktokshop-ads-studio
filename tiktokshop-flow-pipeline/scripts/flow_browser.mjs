/**
 * Google Flow Web operations for an existing, signed-in Playwright Page.
 * Bind visible controls in the active project (English or Vietnamese) at runtime.
 * The caller checks the project/account and resolves mode/settings on screen.
 * No login automation, remote debugging, cookie storage, selectors from a batch,
 * or requests to private service endpoints.
 */
const normalize = text => text.replace(/\s+/gu, ' ').trim();
const filename = path => path.split(/[\\/]/u).pop();
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function check(ok, message) {
  if (!ok) throw new Error(message);
}

async function onFlow(tab) {
  const url = new URL(await tab.url());
  check(url.origin === 'https://flow.google.com' && !url.pathname.startsWith('/about'),
        'Select the signed-in Google Flow project.');
  return tab.playwright ?? tab;
}

async function readPrompt(editor) {
  const text = await editor.evaluate(el => el.value ?? el.innerText);
  return normalize(text);
}

function expected(view) {
  check(['draft', 'ready'].includes(view.state) && view.current, 'No editable action.');
  const {model, mode, duration, resolution} = view.current;
  return {model, mode, duration, resolution, aspect_ratio: '9:16', outputs: 1};
}

async function verify(tab, view, ui, count, text) {
  await onFlow(tab);
  if (view.current.mode === 'Extend') {
    check(typeof ui.readExtensionSource === 'function' &&
          await ui.readExtensionSource() === view.current.source_id,
          'Select the verified 10s source in Flow before extending.');
  }
  const values = await ui.readSettings();
  for (const [name, want] of Object.entries(expected(view))) {
    check(values[name] === want, 'Verify Flow setting: ' + name);
  }
  const refs = view.current.inputs.slice(0, count).map(filename);
  check(same(await ui.readAttachments(), refs), 'Check ingredient order or a pending upload.');
  check(await readPrompt(ui.editor) === normalize(text), 'The prompt changed. Recheck this project.');
}

/**
 * ui.configure(settings) selects Video → Ingredients / Frames or Image, x1.
 * ui.openUpload(index) clicks the observed upload control for this slot.
 * ui.awaitUpload(index) handles any visible crop/confirmation and waits until ready.
 * readAttachments() returns the filenames in the prompt box, in display order.
 * Stop on an ambiguous attachment. Never clear an unrelated draft.
 */
export async function draft(tab, view, ui) {
  const page = await onFlow(tab);
  const settings = expected(view);
  check(await readPrompt(ui.editor) === '' && (await ui.readAttachments()).length === 0,
        'Open an empty composer.');
  await ui.configure(settings);
  const {inputs, prompt} = view.current;
  for (const [index, path] of inputs.entries()) {
    await verify(tab, view, ui, index, '');
    const [chooser] = await Promise.all([
      page.waitForEvent('filechooser', {timeout: 15000}),
      ui.openUpload(index),
    ]);
    await onFlow(tab);
    await chooser.setFiles([path]);
    await ui.awaitUpload(index);
  }
  await verify(tab, view, ui, inputs.length, '');
  await ui.editor.fill(prompt);
  await verify(tab, view, ui, inputs.length, prompt);
  return {state: 'filled', id: view.current.id, quote: await ui.readQuote()};
}

/**
 * Call separately, after inspecting the draft and obtaining spending authority.
 * reserve(id, quote) runs flow_direct.py reserve and returns its single-use receipt.
 * If the click times out, the reservation must stay pending for reconciliation.
 */
export async function generate(tab, view, ui, reserve) {
  const job = view.current;
  check(view.state === 'ready' && Number.isInteger(view.budget), 'Preview only.');
  await verify(tab, view, ui, job.inputs.length, job.prompt);
  const quote = await ui.readQuote();
  check(Number.isInteger(quote) && quote >= 0 && quote <= job.estimated_credits &&
        view.reserved_credits + quote <= view.budget, 'Missing or excessive quote.');
  check(await ui.generate.isEnabled(), 'Generate is not ready.');
  const receipt = await reserve(job.id, quote);
  check(receipt.state === 'reserved_once' && receipt.id === job.id &&
        receipt.quoted_credits === quote && same(receipt.current, job), 'Stale reservation.');
  await verify(tab, view, ui, job.inputs.length, job.prompt);
  check(await ui.readQuote() === quote, 'Quote changed. Do not retry automatically.');
  await ui.generate.click();
  return {state: 'pending', id: job.id};
}

/** Bind the actual download control of the completed, matched result only. */
export async function download(tab, control) {
  const page = await onFlow(tab);
  const [file] = await Promise.all([
    page.waitForEvent('download', {timeout: 120000}),
    control.click(),
  ]);
  const path = await file.path();
  check(path, 'Download incomplete.');
  return path;
}
