// @//author/ 落羽<vae.ave7@gmail.com>
const { app, BrowserWindow, ipcMain, BrowserView } = require('electron');
const path = require('path');
const fs = require('fs');
const { parseCodes, buildTasks } = require('./logic.js');

const SITE = 'https://trevent.funtown.com.hk/serial/app/serial_code.php';
const DATA_FILE = path.join(app.getPath('userData'), 'tr_accounts.json');

let mainWindow = null;
let siteView = null;
let pendingRedeem = null;
let batch = null;        // { tasks:[{name,acc,pwd,code}], index, results:[{name,code,result}] }
let batchJustFinished = false; // 批次剛結束時忽略兌換頁自動跳轉產生的單筆結果事件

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

// 批次: 推進到下一個任務(或結束)；每個任務 = 一個帳號 + 一個序號
async function batchAdvance() {
  if (!batch) return;
  if (batch.index >= batch.tasks.length) {
    const results = batch.results.slice();
    batch = null;
    batchJustFinished = true;
    send('batch-done', results);
    return;
  }
  const task = batch.tasks[batch.index];
  send('batch-progress', { index: batch.index + 1, total: batch.tasks.length, name: task.name, code: task.code });
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) {
    const ok = await injectAndMonitor(task.acc, task.pwd, task.code);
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
        const task = batch.tasks[batch.index];
        batch.results.push({ name: task.name, code: task.code, result: clean });
        batch.index++;
        siteView.webContents.loadURL(SITE); // 下一個任務
      } else if (!batchJustFinished) {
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
  batchJustFinished = false;
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) return await injectAndMonitor(acc, pwd, code);
  pendingRedeem = { acc, pwd, code };
  siteView.webContents.loadURL(SITE);
  return true;
});

// 批次兌換: 支援多序號，每個帳號都兌換全部序號（帳號 × 序號）
//   list = 帳號清單; codes = 序號文字(一行或多行) 或陣列
ipcMain.handle('start-batch', async (e, list, codes) => {
  if (!siteView || !Array.isArray(list) || !list.length) return { ok: false, error: 'no-accounts' };
  const codeList = parseCodes(codes);
  if (!codeList.length) return { ok: false, error: 'no-codes' };
  const tasks = buildTasks(list, codeList);
  if (!tasks.length) return { ok: false, error: 'no-tasks' };
  batch = { tasks, index: 0, results: [] };
  batchJustFinished = false;
  const url = siteView.webContents.getURL();
  if (url.indexOf('serial_code.php') >= 0) await batchAdvance();
  else siteView.webContents.loadURL(SITE);
  return {
    ok: true,
    accounts: new Set(tasks.map(t => t.name)).size,
    codes: codeList.length,
    total: tasks.length,
  };
});

ipcMain.handle('stop-batch', () => { batch = null; pendingRedeem = null; batchJustFinished = true; return true; });

ipcMain.handle('reload-site', () => {
  if (siteView) { batch = null; pendingRedeem = null; batchJustFinished = true; siteView.webContents.loadURL(SITE); }
  return true;
});

app.whenReady().then(createWindow);
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
