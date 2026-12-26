// @//author/ 落羽<vae.ave7@gmail.com>
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('trApi', {
  getAccounts: () => ipcRenderer.invoke('get-accounts'),
  saveAccounts: (d) => ipcRenderer.invoke('save-accounts', d),
  fillForm: (acc, pwd) => ipcRenderer.invoke('fill-form', acc, pwd),
  startRedeem: (acc, pwd, code) => ipcRenderer.invoke('start-redeem', acc, pwd, code),
  startBatch: (list, codes) => ipcRenderer.invoke('start-batch', list, codes),
  stopBatch: () => ipcRenderer.invoke('stop-batch'),
  reloadSite: () => ipcRenderer.invoke('reload-site'),
  onStatus: (cb) => ipcRenderer.on('redeem-status', (e, v) => cb(v)),
  onResult: (cb) => ipcRenderer.on('redeem-result', (e, v) => cb(v)),
  onBatchProgress: (cb) => ipcRenderer.on('batch-progress', (e, v) => cb(v)),
  onBatchDone: (cb) => ipcRenderer.on('batch-done', (e, v) => cb(v)),
});
