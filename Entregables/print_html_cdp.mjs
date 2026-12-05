import fs from 'node:fs';

const [htmlPath, pdfPath] = process.argv.slice(2);
if (!htmlPath || !pdfPath) throw new Error('Uso: node print_html_cdp.mjs archivo.html salida.pdf');

const targets = await (await fetch('http://127.0.0.1:9225/json/list')).json();
const target = targets.find((item) => item.type === 'page' && item.webSocketDebuggerUrl);
if (!target) throw new Error('No se encontró una pestaña Edge por CDP en el puerto 9225.');

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.onopen = resolve;
  ws.onerror = reject;
});

let sequence = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (!message.id || !pending.has(message.id)) return;
  const waiter = pending.get(message.id);
  pending.delete(message.id);
  if (message.error) waiter.reject(new Error(message.error.message));
  else waiter.resolve(message.result);
};
function send(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

try {
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Page.navigate', { url: new URL(`file:///${htmlPath.replaceAll('\\', '/')}`).href });
  let ready = false;
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const result = await send('Runtime.evaluate', {
      expression: 'document.readyState === "complete" && [...document.images].every(i => i.complete && i.naturalWidth > 0)',
      returnByValue: true,
    });
    if (result.result?.value === true) {
      ready = true;
      break;
    }
    await sleep(150);
  }
  if (!ready) throw new Error('El documento o alguna imagen no terminó de cargar.');
  await sleep(250);
  const printed = await send('Page.printToPDF', {
    printBackground: true,
    preferCSSPageSize: true,
    displayHeaderFooter: false,
    transferMode: 'ReturnAsBase64',
  });
  fs.writeFileSync(pdfPath, Buffer.from(printed.data, 'base64'));
  console.log(`PDF temporal guardado (${fs.statSync(pdfPath).size} bytes).`);
} finally {
  await send('Page.navigate', { url: 'about:blank' }).catch(() => {});
  ws.close();
}
