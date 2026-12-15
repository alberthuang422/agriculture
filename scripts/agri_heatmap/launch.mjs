// 桌面启动器：负责 端口释放 → 起服务 → 等就绪 → 开浏览器 → 退出清理
// 由 "启动-农产品热力图.bat" 调用（bat 只保留 ASCII，中文全在这里，避开 cmd 编码地狱）
import { spawn, execFileSync } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PORT = 8787;
const URL_ = `http://127.0.0.1:${PORT}/`;

function log(s = '') { process.stdout.write(s + '\n'); }

// ---- 找到监听该端口的 PID 并杀掉 ----
function killPort() {
  let out = '';
  try {
    out = execFileSync('netstat', ['-ano'], { encoding: 'utf8', windowsHide: true });
  } catch { return false; }
  const pids = new Set();
  for (const line of out.split(/\r?\n/)) {
    if (!line.includes(':LISTENING')) continue;
    // 只匹配本地地址列里的 :8787（避免命中 87870 之类）
    const cols = line.trim().split(/\s+/);
    if (!cols[1] || !new RegExp(`:${PORT}$`).test(cols[1])) continue;
    const pid = cols[cols.length - 1];
    if (pid && pid !== '0') pids.add(pid);
  }
  let hit = false;
  for (const pid of pids) {
    try {
      execFileSync('taskkill', ['/F', '/PID', pid], { stdio: 'ignore', windowsHide: true });
      log(`  端口 ${PORT} 被 PID ${pid} 占用，已释放`);
      hit = true;
    } catch { /* 忽略：可能已退出 */ }
  }
  return hit;
}

async function ping() {
  try {
    const r = await fetch(URL_, { signal: AbortSignal.timeout(2000) });
    return r.ok;
  } catch { return false; }
}

function openBrowser() {
  // start 是 cmd 内建，需经 cmd /c；空标题占位防止 URL 被当作标题
  try {
    spawn('cmd', ['/c', 'start', '', URL_], { detached: true, stdio: 'ignore', windowsHide: true }).unref();
    return true;
  } catch { return false; }
}

// ---------------------------- main ----------------------------
log('');
log('  ============================================');
log('     农产品热力图  Agri Heatmap');
log('  ============================================');
log('');

killPort();
await sleep(400);

log('  正在启动数据服务（首次取数约需 3-8 秒）...');
log(`  服务地址： ${URL_}`);
log('');
log('  * 请勿关闭本窗口，关闭即停止服务');
log('');

const srv = spawn(process.execPath, [path.join(HERE, 'server.mjs')], {
  cwd: path.resolve(HERE, '..', '..'),
  stdio: ['ignore', 'inherit', 'inherit'],
});

let dead = false;
srv.on('exit', (code) => { dead = true; log(`\n  [服务已退出 code=${code}]`); });

// 轮询就绪
let ok = false;
for (let i = 0; i < 30; i++) {
  await sleep(1000);
  if (dead) break;
  if (await ping()) { ok = true; break; }
}

if (ok) {
  log('  服务已就绪，正在打开浏览器...');
  openBrowser();
} else {
  log('');
  log('  [警告] 服务启动超时，请手动在浏览器打开： ' + URL_);
  log('         若反复超时，检查 scripts\\agri_heatmap\\config.mjs 与网络代理设置。');
}

// 保活：等服务进程结束 或 用户 Ctrl+C
log('');
log('  --------------------------------------------');
log('  运行中。按 Ctrl+C 或直接关闭本窗口即可停止。');
log('  --------------------------------------------');

function bye() {
  if (!dead) { try { srv.kill(); } catch {} }
  process.exit(0);
}
process.on('SIGINT', bye);
process.on('SIGTERM', bye);
process.on('SIGHUP', bye);

await new Promise(() => {});
