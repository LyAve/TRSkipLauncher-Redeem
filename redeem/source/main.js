// @//author/ 落羽<vae.ave7@gmail.com>
const { app, BrowserWindow, ipcMain, BrowserView } = require('electron');
const path = require('path');
const fs = require('fs');

const SITE = 'https://trevent.funtown.com.hk/serial/app/serial_code.php';
const DATA_FILE = path.join(app.getPath('userData'), 'tr_accounts.json');

let mainWindow = null;
let siteView = null;
let pendingRedeem = null;
let batch = null;        // { list:[{name,acc,pwd}], code, index, results:[] }

function loadAccounts() {
  try {
    if (fs.existsSync(DATA_FILE)) {
      const d = JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
      if (Array.isArray(d.list)) return d;
    }
  } catch (e) {}
  return { list: [], selected: '' };
}
function saveAccounts(data) {
  try { fs.writeFileSync(DATA_FILE, JSON.stringify(data, null, 2), 'utf8'); } catch (e) {}
}
function send(channel, data) { if (mainWindow) mainWindow.webContents.send(channel, data); }

// 在网页填入帳密+序號, 並監控 Turnstile token, 驗證通過後自動送出表單
function injectAndMonitor(acc, pwd, code) {
  const a = JSON.stringify(String(acc || ''));
  const p = JSON.stringify(String(pwd || ''));
  const c = JSON.stringify(String(code || ''));
  const js = `
  (function(){
    try{
      var a=${a}, p=${p}, c=${c};
      var ia=document.querySelector('input[name="account"]');
      var ip=document.querySelector('input[name="passward"]');
      var ic=document.querySelector('input[name="code"]');
      if(ia){ia.value=a;ia.dispatchEvent(new Event('input',{bubbles:true}));}
      if(ip){ip.value=p;ip.dispatchEvent(new Event('input',{bubbles:true}));}
      if(ic){ic.value=c;ic.dispatchEvent(new Event('input',{bubbles:true}));}
      if(window.__trMon){clearInterval(window.__trMon);}
      var last='';
      window.__trMon=setInterval(function(){
        var tk=document.querySelector('input[name="cf-turnstile-response"]');
        var v=tk?(tk.value||''):'';
        if(v && v!==last && v.length>10){
          last=v;
          clearInterval(window.__trMon);
          var f=document.getElementById('serial')||document.forms['serial'];
          if(f){
            setTimeout(function(){
              try{ if(f.requestSubmit){f.requestSubmit();} else {f.submit();} }catch(e){}
            },150);
          }
        }
      },400);
      return true;
    }catch(e){return false;}
  })();
  `;
  return siteView.webContents.executeJavaScript(js).catch(() => false);
}

// 批次: 推進到下一個帳號(或結束)
async function batchAdvance() {
  if (!batch) return;
  if (batch.index >= batch.list.length) {
    const results = batch.results.slice();
    batch = null;
    send('batch-done', results);
    return;
  }
  const item = batch.list[batch.index];
  send('batch-progress', { index: batch.index + 1, total: batch.list.length, name: item.name });
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) {
    const ok = await injectAndMonitor(item.acc, item.pwd, batch.code);
    if (!ok) send('redeem-status', 'fillfail');
  } else {
    siteView.webContents.loadURL(SITE); // did-finish-load 會再注入
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280, height: 800,
    title: 'TR 序號兌換 - 多帳號',
    webPreferences: { nodeIntegration: false, contextIsolation: true, preload: path.join(__dirname, 'preload.js') }
  });

  siteView = new BrowserView({
    webPreferences: { nodeIntegration: false, contextIsolation: true, webSecurity: true }
  });
  mainWindow.addBrowserView(siteView);
  const [w, h] = mainWindow.getSize();
  siteView.setBounds({ x: 300, y: 0, width: w - 300, height: h });
  siteView.setAutoResize({ width: true, height: true });

  siteView.webContents.on('did-finish-load', async () => {
    const url = siteView.webContents.getURL();
    if (url.indexOf('serial_code.php') >= 0) {
      if (batch) { await batchAdvance(); return; }
      if (pendingRedeem) {
        const d = pendingRedeem; pendingRedeem = null;
        const ok = await injectAndMonitor(d.acc, d.pwd, d.code);
        send('redeem-status', ok ? 'filled' : 'fillfail');
      }
    } else if (url.indexOf('serial_code_back') >= 0) {
      let txt = '';
      try { txt = await siteView.webContents.executeJavaScript('document.body.innerText'); } catch (e) {}
      const clean = String(txt || '').replace(/\s+/g, ' ').trim().slice(0, 240) || '(無結果文字)';
      if (batch) {
        batch.results.push({ name: batch.list[batch.index].name, result: clean });
        batch.index++;
        siteView.webContents.loadURL(SITE); // 下一個帳號
      } else {
        send('redeem-result', clean);
      }
    }
  });

  siteView.webContents.loadURL(SITE);
  mainWindow.loadFile(path.join(__dirname, 'renderer.html'));
  mainWindow.on('resize', () => {
    const [nw, nh] = mainWindow.getSize();
    siteView.setBounds({ x: 300, y: 0, width: nw - 300, height: nh });
  });
}

// ---- IPC ----
ipcMain.handle('get-accounts', () => loadAccounts());
ipcMain.handle('save-accounts', (e, data) => { saveAccounts(data); return true; });

ipcMain.handle('fill-form', async (e, acc, pwd) => {
  if (!siteView) return false;
  const safeAcc = JSON.stringify(String(acc || ''));
  const safePwd = JSON.stringify(String(pwd || ''));
  const js = `
    (function(){
      var a=${safeAcc}, p=${safePwd};
      var ia=document.querySelector('input[name="account"]');
      var ip=document.querySelector('input[name="passward"]');
      if(ia){ ia.value=a; ia.dispatchEvent(new Event('input',{bubbles:true})); }
      if(ip){ ip.value=p; ip.dispatchEvent(new Event('input',{bubbles:true})); }
      return !!(ia&&ip);
    })();
  `;
  try { return await siteView.webContents.executeJavaScript(js); } catch (e) { return false; }
});

// 單帳號(old, 保留相容)
ipcMain.handle('start-redeem', async (e, acc, pwd, code) => {
  if (!siteView) return false;
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) return await injectAndMonitor(acc, pwd, code);
  pendingRedeem = { acc, pwd, code };
  siteView.webContents.loadURL(SITE);
  return true;
});

// 批次兌換: 所有帳號都用這個序號
ipcMain.handle('start-batch', async (e, list, code) => {
  if (!siteView || !Array.isArray(list) || !list.length) return false;
  batch = { list: list.slice(), code: String(code || ''), index: 0, results: [] };
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) await batchAdvance();
  else siteView.webContents.loadURL(SITE);
  return true;
});

ipcMain.handle('stop-batch', () => { batch = null; pendingRedeem = null; return true; });

ipcMain.handle('reload-site', () => {
  if (siteView) { batch = null; pendingRedeem = null; siteView.webContents.loadURL(SITE); }
  return true;
});

app.whenReady().then(createWindow);
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
