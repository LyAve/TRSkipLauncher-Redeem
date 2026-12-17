// @//author/ 落羽<vae.ave7@gmail.com>
// 手动下载 Electron 二进制(走国内镜像, 正确处理 302), 绕开 install.js 的超时问题
const https = require('https');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { execFileSync } = require('child_process');

const VER = '28.3.3';
const BASE = 'https://npmmirror.com/mirrors/electron/';
const FILE = `electron-v${VER}-win32-x64.zip`;
const DIST = path.join(__dirname, 'node_modules', 'electron', 'dist');
const ZIP = path.join(__dirname, '_electron_tmp.zip');
let expect;

function get(url, redirects = 0) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, { headers: { 'User-Agent': 'Mozilla/5.0' } }, r => {
      if (r.statusCode >= 300 && r.statusCode < 400 && r.headers.location) {
        r.resume();
        return resolve(get(new URL(r.headers.location, url).href, redirects + 1));
      }
      if (r.statusCode !== 200) { r.resume(); return reject(new Error('HTTP ' + r.statusCode)); }
      console.log('[下载] 状态 200, 大小 ' + (r.headers['content-length'] || '?') + ' 字节');
      resolve(r);
    });
    req.on('error', reject);
    req.setTimeout(30000, () => req.destroy(new Error('连接超时')));
  });
}

async function download(url, dest) {
  const r = await get(url);
  const out = fs.createWriteStream(dest);
  const hash = crypto.createHash('sha256');
  let total = 0, last = 0;
  for await (const chunk of r) {
    out.write(chunk); hash.update(chunk); total += chunk.length;
    if (total - last > 10 * 1024 * 1024) { last = total; console.log('  已下载 ' + (total / 1024 / 1024).toFixed(1) + ' MB'); }
  }
  await new Promise(res => out.end(res));
  return hash.digest('hex');
}

(async () => {
  try {
    // 1) 取校验值
    const r = await get(BASE + VER + '/SHASUMS256.txt');
    let txt = ''; for await (const c of r) txt += c;
    const line = txt.split('\n').find(l => l.includes(FILE));
    expect = line ? line.trim().split(/\s+/)[0] : null;
    console.log('[校验] 期望 SHA256 =', expect);

    // 2) 下载 zip
    console.log('[下载] ' + FILE + ' ...');
    const actual = await download(BASE + VER + '/' + FILE, ZIP);
    console.log('[校验] 实际 SHA256 =', actual);
    if (expect && actual !== expect) { console.error('!! 校验失败, 停止'); process.exit(2); }
    console.log('[校验] OK');

    // 3) 用 PowerShell Expand-Archive 解压 (通过 powershell.exe)
    fs.mkdirSync(DIST, { recursive: true });
    console.log('[解压] 到 ' + DIST);
    execFileSync('powershell.exe', ['-NoProfile', '-Command',
      `Expand-Archive -LiteralPath '${ZIP}' -DestinationPath '${DIST}' -Force`],
      { stdio: 'inherit' });

    // 4) 写 path.txt (electron 包靠它找 exe)
    fs.writeFileSync(path.join(__dirname, 'node_modules', 'electron', 'path.txt'), 'electron.exe\n', 'utf8');
    fs.unlinkSync(ZIP);
    console.log('[完成] electron.exe =', fs.existsSync(path.join(DIST, 'electron.exe')));
  } catch (e) {
    console.error('[失败]', e.message);
    process.exit(1);
  }
})();
