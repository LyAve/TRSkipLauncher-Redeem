// @//author/ 落羽<vae.ave7@gmail.com>
// 純邏輯：序號清單解析與批次任務產生（不依賴 Electron，可在一般 Node 環境單獨測試）
'use strict';

// 把輸入文字拆成序號陣列：支援換行、空白、逗號、頓號、分號分隔，
// 去空白、去重（不分大小寫，保留第一次出現的寫法與順序）。
function parseCodes(input) {
  const raw = Array.isArray(input) ? input.join('\n') : String(input || '');
  const out = [];
  const seen = new Set();
  for (const part of raw.split(/[\s,，、;；]+/)) {
    const code = part.trim();
    if (!code) continue;
    const key = code.toUpperCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(code);
  }
  return out;
}

// 產生兌換任務佇列：[{ name, acc, pwd, code }]
// 固定規則：每個帳號都兌換全部序號（依帳號分組，帳號 × 序號）。
function buildTasks(list, codes) {
  const accounts = (Array.isArray(list) ? list : []).filter(a => a && a.name);
  const codeList = parseCodes(codes);
  const tasks = [];
  if (!accounts.length || !codeList.length) return tasks;
  accounts.forEach(acc => {
    codeList.forEach(code => {
      tasks.push({ name: acc.name, acc: acc.acc || '', pwd: acc.pwd || '', code });
    });
  });
  return tasks;
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { parseCodes, buildTasks };
}
