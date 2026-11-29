import { execFile, spawn } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, statSync, unlinkSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SidecarApp, Response } from 'sidecar_sdk';

const __dirname = dirname(fileURLToPath(import.meta.url));
const PLUGIN_ROOT = join(__dirname, '..', '..');
const BUNDLED_BACKEND = join(PLUGIN_ROOT, 'backend');
const SAP_WORKSPACE = process.env.DRAGONFLY_SAP_DIR
  || (existsSync(BUNDLED_BACKEND) ? BUNDLED_BACKEND : 'c:\\Users\\Admin\\Desktop\\sap');
const VENV_PYTHON = join(SAP_WORKSPACE, '.venv', 'Scripts', 'python.exe');
const RUNNER_PY = join(SAP_WORKSPACE, 'pipeline_runner.py');
const STATE_FILE = join(SAP_WORKSPACE, '.dragonfly_state.json');

function findSap2000Exe() {
  if (process.env.SAP2000_PATH && existsSync(process.env.SAP2000_PATH)) {
    return { path: process.env.SAP2000_PATH, label: 'SAP2000 (Custom)' };
  }
  const roots = [
    process.env.ProgramFiles || 'C:\\Program Files',
    process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)',
    'D:\\Program Files',
    'D:\\Program Files (x86)',
  ];
  const found = [];
  for (const r of roots) {
    const csiDir = join(r, 'Computers and Structures');
    if (!existsSync(csiDir)) continue;
    try {
      for (const entry of readdirSync(csiDir, { withFileTypes: true })) {
        if (!entry.isDirectory() || !/^sap2000/i.test(entry.name)) continue;
        const exe = join(csiDir, entry.name, 'SAP2000.exe');
        if (existsSync(exe)) {
          const m = entry.name.match(/(\d+)/);
          found.push({ path: exe, label: entry.name, ver: m ? parseInt(m[1], 10) : 0 });
        }
      }
    } catch {}
  }
  found.sort((a, b) => b.ver - a.ver);
  return found[0] || null;
}

function checkSapRunning() {
  return new Promise((resolve) => {
    execFile('tasklist', ['/FI', 'IMAGENAME eq SAP2000.exe', '/NH'], { windowsHide: true }, (err, stdout) => {
      if (err) return resolve(false);
      resolve(String(stdout || '').toLowerCase().includes('sap2000.exe'));
    });
  });
}

function defaultPipelineState() {
  return {
    job_name: 'Sẵn sàng nhận video / bản vẽ / số liệu SAP2000',
    status: 'idle',
    started_at: null,
    finished_at: null,
    agents: {
      coordinator: { status: 'idle', task: 'Điều phối đội ngũ Dragonfly', detail: 'Chờ nhiệm vụ từ người dùng hoặc bấm Chạy thử 6 Agent.' },
      'sap-input-analyst': { status: 'idle', task: 'Đọc video, bản vẽ, file .sdb mẫu', detail: 'Trích xuất sơ đồ kết cấu, hệ lưới, điều kiện biên.' },
      'sap-data-engineer': { status: 'idle', task: 'Chuẩn hóa số liệu Excel/Word/TCVN', detail: 'Chuẩn hóa đơn vị, vật liệu, tiết diện, dấu tải & tổ hợp.' },
      'sap-modeler': { status: 'idle', task: 'Dựng hình học & cấu kiện SAP2000', detail: 'Tạo nút, thanh, tấm, gối tựa, releases, mesh & lưu .sdb.' },
      'sap-load-engineer': { status: 'idle', task: 'Gán tải trọng & tổ hợp tải', detail: 'Khai báo Load Patterns, gán tải & Load Combinations.' },
      'sap-analyzer-designer': { status: 'idle', task: 'Phân tích, Thiết kế & Xuất Excel', detail: 'Chạy Run Analysis, Design Check & xuất báo cáo .xlsx.' },
      'sap-qa-verifier': { status: 'idle', task: 'Thẩm tra độc lập kết quả', detail: 'Kiểm tra cân bằng lực ∑F, chuyển vị & tỷ số thiết kế.' },
    },
    feed: [],
  };
}

function readPipelineState() {
  try {
    if (existsSync(STATE_FILE)) {
      return JSON.parse(readFileSync(STATE_FILE, 'utf-8'));
    }
  } catch {}
  return defaultPipelineState();
}

function listRecentOutputs() {
  const results = [];
  const walk = (dir, depth = 0) => {
    if (depth > 2 || !existsSync(dir)) return;
    let entries = [];
    try { entries = readdirSync(dir, { withFileTypes: true }); } catch { return; }
    for (const e of entries) {
      if (e.name === '.venv' || e.name === '__pycache__' || e.name.startsWith('.')) continue;
      const full = join(dir, e.name);
      if (e.isDirectory()) {
        walk(full, depth + 1);
      } else if (/\.(sdb|xlsx)$/i.test(e.name)) {
        try {
          const st = statSync(full);
          results.push({ name: e.name, path: full, size: st.size, mtime: st.mtimeMs });
        } catch {}
      }
    }
  };
  walk(SAP_WORKSPACE);
  results.sort((a, b) => b.mtime - a.mtime);
  return results.slice(0, 12);
}

const app = new SidecarApp();

app.page('/', () => readFileSync(join(__dirname, 'index.html'), 'utf-8'));

app.api('/logo.jpg', () => {
  const logoPath = join(PLUGIN_ROOT, 'assets', 'logo.jpg');
  if (!existsSync(logoPath)) return new Response('', { status: 404 });
  return new Response(readFileSync(logoPath), {
    contentType: 'image/jpeg',
    status: 200,
    headers: { 'Cache-Control': 'max-age=3600' },
  });
}, 'GET');

app.api('/api/status', async () => {
  const sapRunning = await checkSapRunning();
  const sapInfo = findSap2000Exe();
  const mcpPath = join(PLUGIN_ROOT, '..', '..', 'mcp_config.json');
  let mcpActive = false;
  try {
    if (existsSync(mcpPath)) {
      const cfg = JSON.parse(readFileSync(mcpPath, 'utf-8'));
      mcpActive = Boolean(cfg?.mcpServers?.sap2000 && !cfg.mcpServers.sap2000.disabled);
    }
  } catch {}
  return {
    sapRunning,
    sapInstalled: Boolean(sapInfo),
    sapVersion: sapInfo ? sapInfo.label : 'SAP2000',
    mcpActive,
    workspace: SAP_WORKSPACE,
    pipeline: readPipelineState(),
    outputs: listRecentOutputs(),
    timestamp: new Date().toISOString(),
  };
}, 'GET');

app.api('/api/launch-sap', () => {
  const sapInfo = findSap2000Exe();
  if (!sapInfo) {
    return { ok: false, message: 'Không tìm thấy SAP2000 trên máy (có thể đặt biến môi trường SAP2000_PATH).' };
  }
  const child = spawn(sapInfo.path, [], { detached: true, stdio: 'ignore', windowsHide: false });
  child.unref();
  return { ok: true, message: `Đang khởi chạy ${sapInfo.label}...` };
}, 'POST');

app.api('/api/run-pipeline', () => {
  if (!existsSync(VENV_PYTHON) || !existsSync(RUNNER_PY)) {
    return { ok: false, message: 'Thiếu pipeline_runner.py hoặc .venv trong ' + SAP_WORKSPACE };
  }
  const child = spawn(VENV_PYTHON, [RUNNER_PY], {
    cwd: SAP_WORKSPACE,
    detached: true,
    stdio: 'ignore',
    windowsHide: true,
  });
  child.unref();
  return { ok: true, message: 'Đã kích hoạt luồng 6 AI Agent chạy trực tiếp trên SAP2000 26!' };
}, 'POST');

app.api('/api/reset-pipeline', () => {
  try { if (existsSync(STATE_FILE)) unlinkSync(STATE_FILE); } catch {}
  return { ok: true, message: 'Đã đặt lại sơ đồ về trạng thái sẵn sàng.' };
}, 'POST');

app.run();
