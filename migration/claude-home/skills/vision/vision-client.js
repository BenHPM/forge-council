#!/usr/bin/env node
/**
 * 统一视觉能力客户端 — 单一事实源
 *
 * 把"识图能力"收敛为一份实现，供多个调用方使用：
 *   - vision.js（全局 skill CLI）— 临时看图
 *   - tools/visual-review/review.js — 正式视觉门禁
 *
 * 后端链（优先级，解析顺序固定）：
 *   1. cc-switch 本地代理（默认）— 端点恒定 http://127.0.0.1:15721/v1，
 *      发一个 `claude-sonnet-*` 形状的**槽选择器**，代理按 sonnet 槽换成当前供应商的视觉模型。
 *      ⚠️ 不依赖任何套餐 env（MAAS_*、ANTHROPIC_* 前缀）——切 MAAS/火山/OpenRouter
 *      套餐时代理自动跟随当前激活供应商，零 env 依赖、零重启。
 *   2. OpenRouter（备选）— 从 cc-switch 配置提取的 key + base，配一个视觉模型。
 *      不切换 cc-switch 时也能走通的逃生门。
 *   3. dashscope（千问 qwen-vl）— DASHSCOPE_API_KEY
 *   4. custom — 任意 OpenAI 兼容端点（VISION_BASE_URL/VISION_API_KEY）
 *
 * 门禁语义（fail-closed）：
 *   - 调用方迭代的价值依赖"从截图提取有效信息"。视觉不可用 → 明确失败，
 *     绝不静默降级到非视觉手段冒充。全部后端不可用 → probe/analyze 返回失败。
 *
 * 环境变量（可放 ~/.claude/skills/vision/.env，本模块自动加载）:
 *   CC_SWITCH_BASE_URL / CC_SWITCH_MODEL   cc-switch 代理
 *   OPENROUTER_API_KEY / OPENROUTER_BASE_URL / OPENROUTER_VISION_MODEL  OpenRouter
 *   DASHSCOPE_API_KEY / VISION_MODEL        dashscope
 *   VISION_BASE_URL / VISION_API_KEY / VISION_CUSTOM_MODEL / VISION_FORMAT  custom
 *
 * API:
 *   probe(opts?)         → { capable, backend?, reason?, modelResponse?, tried[] }
 *   analyze(images, prompt, opts?) → { ok, backend?, model?, text?, usage?, error?, tried[] }
 *   getBackends()        → 后端定义数组
 *   describeChain()      → 人类可读后端列表
 *   openrouterQuota()    → OpenRouter 逃生门当日配额水位 { used, limit, exhausted }
 *   resolveImage(), buildPayload(), request()  → 底层（供高级调用方复用）
 *     request() 返回 { text, usage }（usage 归一为 { inputTokens, outputTokens }，缺失为 null）
 *   detectVisualRefusal(), evaluateProbeResponse() → 探测/审查共用的判定
 *
 * 用量与配额（P0-1 调用证据契约）：
 *   - analyze 成功时透传 API usage（anthropic: usage.input_tokens；openai: usage.prompt_tokens）
 *   - OpenRouter 免费档每日限额（默认 50，OPENROUTER_DAILY_LIMIT 可调）：水位记录在
 *     ~/.claude/skills/vision/.openrouter-usage.json（OPENROUTER_USAGE_STATE_PATH 可覆盖），
 *     耗尽后跳过该后端并明说原因，不再让 429 伪装成"链路不可用"（2026-09-06 假 FAIL 教训）
 */

'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const https = require('https');
const http = require('http');
const zlib = require('zlib');

// ─── .env 加载（轻量，零依赖；key 不进命令行历史） ───
(function loadDotEnv() {
  const candidates = [
    path.resolve(__dirname, '.env'),
    path.join(os.homedir(), '.claude', 'skills', 'vision', '.env')
  ];
  for (const envPath of candidates) {
    if (!fs.existsSync(envPath)) continue;
    try {
      for (const rawLine of fs.readFileSync(envPath, 'utf-8').split(/\r?\n/)) {
        const line = rawLine.trim();
        if (!line || line.startsWith('#')) continue;
        const eq = line.indexOf('=');
        if (eq <= 0) continue;
        const k = line.slice(0, eq).trim();
        const v = line.slice(eq + 1).trim().replace(/^["']|["']$/g, '');
        if (!(k in process.env)) process.env[k] = v;
      }
    } catch { /* 忽略损坏的 .env */ }
  }
})();

// ─── 后端定义 ─────────────────────────────────────

const CC_SWITCH_DEFAULT_PORT = 15721;

/**
 * cc-switch 后端发的模型名 = **槽选择器，不是版本 pin**（2026-09-26 实测四条）：
 *   · `claude-sonnet-4-5` 与 `claude-sonnet-5[1M]` **都命中**同一视觉模型
 *     ⇒ 代理按 sonnet 槽映射，**版本号不决定跑哪个模型**；
 *   · 裸 `sonnet` / `claude-sonnet` **打不通**，会静默落到逃生门（openrouter）
 *     ⇒ 形状必须保持 `claude-sonnet-*`。
 * 所以：别因为"4-5 看着旧"去改版本号（无收益），也别把版本号当成事实
 * （真正跑什么由 cc-switch 当前 provider 决定，见框架 `harness/model-routing.json`）。
 * 要显式指定用 CC_SWITCH_MODEL，但格式仍需 `claude-sonnet-*`。
 */
const CC_SWITCH_SLOT_MODEL = process.env.CC_SWITCH_MODEL || 'claude-sonnet-4-5';

/**
 * 后端链（优先级从高到低）。configured 表示必要条件已齐（key/base 等）。
 */
function getBackends() {
  const ccSwitchBase = process.env.CC_SWITCH_BASE_URL || `http://127.0.0.1:${CC_SWITCH_DEFAULT_PORT}/v1`;

  return [
    {
      name: 'cc-switch',
      label: 'cc-switch 本地代理（sonnet→视觉模型）',
      base: ccSwitchBase.replace(/\/$/, ''),
      key: 'local-proxy', // 代理自行注入凭据，Bearer 内容无关紧要
      model: CC_SWITCH_SLOT_MODEL,
      // 2026-08-27 排查定论：cc-switch 代理按端点分流--/v1/chat/completions 走
      // Codex 池（当时 Grox，无订阅 403 SUBSCRIPTION_NOT_FOUND），/v1/messages 才
      // 走 Claude 池（当前供应商的 sonnet 视觉映射）。默认必须 anthropic 格式，
      // 否则永远打不到 Sonnet 视觉模型（被误报"视觉后端不可用"）。
      format: (process.env.VISION_FORMAT || 'anthropic').toLowerCase(),
      configured: true // 代理假定在跑；是否真能识图由 probe 实测
    },
    {
      name: 'openrouter',
      label: 'OpenRouter 视觉模型（逃生门，无需切 cc-switch）',
      base: (process.env.OPENROUTER_BASE_URL || 'https://openrouter.ai/api/v1').replace(/\/$/, ''),
      key: process.env.OPENROUTER_API_KEY || '',
      model: process.env.OPENROUTER_VISION_MODEL || 'qwen/qwen2.5-vl-72b-instruct',
      format: 'openai',
      configured: !!process.env.OPENROUTER_API_KEY
    },
    {
      name: 'dashscope',
      label: '千问 DashScope (qwen-vl)',
      base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
      key: process.env.DASHSCOPE_API_KEY || '',
      model: process.env.VISION_MODEL || 'qwen-vl-max',
      format: 'openai',
      configured: !!process.env.DASHSCOPE_API_KEY
    },
    {
      name: 'custom',
      label: '自定义 OpenAI 兼容端点',
      base: (process.env.VISION_BASE_URL || '').replace(/\/$/, ''),
      key: process.env.VISION_API_KEY || '',
      model: process.env.VISION_CUSTOM_MODEL || process.env.VISION_MODEL || '',
      format: (process.env.VISION_FORMAT || 'openai').toLowerCase(),
      configured: !!process.env.VISION_BASE_URL
    }
  ];
}

function getBackendByName(name) {
  const n = (name || '').toLowerCase();
  return getBackends().find(b => b.name === n) || null;
}

/**
 * 人类可读后端列表（--list 用）
 */
function describeChain() {
  const lines = ['\n可用后端（优先级）:'];
  for (const b of getBackends()) {
    const state = b.configured
      ? `模型=${b.model}`
      : (b.name === 'custom' ? '(未配置 VISION_BASE_URL)' : '(未配置 key)');
    lines.push(`  ${b.name.padEnd(10)} ${b.label}  ${state}`);
  }
  lines.push('');
  return lines.join('\n');
}

// ─── 图片解析 ─────────────────────────────────────

const MIME_MAP = { jpg: 'jpeg', jpeg: 'jpeg', png: 'png', gif: 'gif', webp: 'webp', bmp: 'bmp' };

/**
 * 解析图片输入 → content block。支持文件路径 / data URI / http(s) URL。
 * 大图（>2048px）自动降采样省 token（sharp 可用时）。
 * @returns {{ isUrl: boolean, source: string, mime: string|null }}
 */
function resolveImage(input) {
  if (Buffer.isBuffer(input)) {
    // 原始图片字节（如运行时生成的探测 PNG）→ data URI
    return { isUrl: false, source: `data:image/png;base64,${input.toString('base64')}`, mime: 'image/png' };
  }
  if (typeof input === 'object' && input !== null) {
    if (input.url) return { isUrl: true, source: input.url, mime: null };
    if (input.data) return { isUrl: false, source: input.data, mime: input.mime || 'image/png' };
    if (input.source) return input;
    throw new Error('无法识别的图片对象: ' + JSON.stringify(input).substring(0, 80));
  }

  const s = String(input);
  if (/^https?:\/\//i.test(s)) return { isUrl: true, source: s, mime: null };
  if (/^data:image\//i.test(s)) return { isUrl: false, source: s, mime: null };

  const resolved = path.resolve(s);
  if (!fs.existsSync(resolved)) throw new Error(`文件不存在: ${resolved}`);
  const ext = path.extname(resolved).toLowerCase().replace('.', '');
  const mime = `image/${MIME_MAP[ext] || 'jpeg'}`;

  let data = fs.readFileSync(resolved);
  try {
    const sharp = require('sharp');
    const meta = sharp(data).metadata();
    const maxDim = Math.max(meta.width || 0, meta.height || 0);
    if (maxDim > 2048) {
      data = sharp(data).resize({ width: 2048, height: 2048, fit: 'inside' }).toBufferSync();
    }
  } catch { /* sharp 不可用则原样发送 */ }

  return { isUrl: false, source: `data:${mime};base64,${data.toString('base64')}`, mime };
}

// ─── 探测用测试图（运行时生成 64×64 纯色 PNG，零文件依赖） ───

function crc32(buf) {
  let table = crc32.table;
  if (!table) {
    table = crc32.table = new Int32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      table[n] = c;
    }
  }
  let c = 0xFFFFFFFF;
  for (let i = 0; i < buf.length; i++) c = table[(c ^ buf[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const typeBuf = Buffer.from(type, 'ascii');
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])));
  return Buffer.concat([len, typeBuf, data, crcBuf]);
}

/**
 * 生成 64×64 纯红色 PNG（探测视觉能力用，模型应回答"红色"）。
 * 尺寸说明：doubao-seed 系列拒绝 <14px 图片（2026-08-27 实测 400
 * "Image dimensions are too small"），64×64 对主流视觉模型均安全。
 */
function makeProbePng() {
  const w = 64, h = 64;
  const raw = Buffer.alloc(h * (1 + w * 4));
  for (let y = 0; y < h; y++) {
    raw[y * (1 + w * 4)] = 0; // filter: none
    for (let x = 0; x < w; x++) {
      const o = y * (1 + w * 4) + 1 + x * 4;
      raw[o] = 255; raw[o + 1] = 0; raw[o + 2] = 0; raw[o + 3] = 255;
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // color type RGBA
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]),
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', zlib.deflateSync(raw)),
    pngChunk('IEND', Buffer.alloc(0))
  ]);
}

// ─── 请求构造与发送 ───────────────────────────────

/**
 * 构造 payload。images 为 resolveImage 结果数组。
 * 支持 openai (/chat/completions) 与 anthropic (/messages) 双格式。
 */
function buildPayload(images, prompt, backend, maxTokens) {
  const text = prompt || '请描述这张图片。';
  if (backend.format === 'anthropic') {
    return {
      model: backend.model,
      max_tokens: maxTokens || 1024,
      messages: [{
        role: 'user',
        content: [
          ...images.map(img => img.isUrl
            ? { type: 'image', source: { type: 'url', url: img.source } }
            : { type: 'image', source: { type: 'base64', media_type: img.mime || 'image/png', data: img.source.split(',')[1] || img.source } }),
          { type: 'text', text }
        ]
      }]
    };
  }
  return {
    model: backend.model,
    messages: [{
      role: 'user',
      content: [
        ...images.map(img => ({ type: 'image_url', image_url: { url: img.source } })),
        { type: 'text', text }
      ]
    }],
    stream: false,
    max_tokens: maxTokens || 1024
  };
}

/**
 * 发送请求。超时由调用方传入的 signal 控制（调用方可用 AbortSignal.timeout）。
 * 返回 { text, usage }：usage 归一为 { inputTokens, outputTokens }（API 未提供时为 null）。
 * HTTP ≥400 或解析失败 → reject（429 由调用方按后端语义处理）。
 */
function request(backend, payload, signal) {
  const endpoint = backend.format === 'anthropic'
    ? `${backend.base}/messages`
    : `${backend.base}/chat/completions`;
  const url = new URL(endpoint);
  const body = JSON.stringify(payload);
  const transport = url.protocol === 'https:' ? https : http;

  return new Promise((resolve, reject) => {
    const req = transport.request(url, {
      method: 'POST',
      signal,
      headers: {
        'Authorization': `Bearer ${backend.key}`,
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(body),
        ...(backend.format === 'anthropic'
          ? { 'x-api-key': backend.key, 'anthropic-version': '2023-06-01' }
          : backend.name === 'openrouter'
            ? { 'HTTP-Referer': 'https://hos-ralph.local', 'X-Title': 'HOS-Ralph Vision' }
            : {})
      }
    }, (res) => {
      let data = '';
      res.on('data', (c) => data += c);
      res.on('end', () => {
        if (res.statusCode >= 400) {
          const err = new Error(`API ${res.statusCode}: ${data.slice(0, 300)}`);
          err.statusCode = res.statusCode;
          return reject(err);
        }
        try {
          const json = JSON.parse(data);
          const u = json.usage || {};
          const usage = (u.input_tokens != null || u.prompt_tokens != null || u.output_tokens != null || u.completion_tokens != null)
            ? {
                inputTokens: u.input_tokens != null ? u.input_tokens : (u.prompt_tokens != null ? u.prompt_tokens : null),
                outputTokens: u.output_tokens != null ? u.output_tokens : (u.completion_tokens != null ? u.completion_tokens : null),
                // 截断信号：thinking 型模型输出预算被 thinking 块吃光时 stop_reason=max_tokens
                stopReason: json.stop_reason || (json.choices && json.choices[0] && json.choices[0].finish_reason) || null
              }
            : null;
          let text;
          if (backend.format === 'anthropic') {
            // content 存在但 text 全空（thinking 耗尽预算/截断）→ 返回空串，
            // 由调用方按"空响应"failover；不得回退原始 JSON 体伪装成功（2026-09-07 glm 实测）
            text = json.content ? json.content.map(b => b.text).filter(Boolean).join('') : data;
          } else {
            text = (json.choices && json.choices[0] && json.choices[0].message.content) || data;
          }
          resolve({ text, usage });
        } catch { resolve({ text: data, usage: null }); }
      });
    });
    req.on('error', reject);
    req.write(body);
    req.end();
  });
}

// ─── OpenRouter 逃生门配额水位（P0-1：免费档每日限额不伪装成链路故障） ──

const QUOTA_STATE_PATH_DEFAULT = path.join(os.homedir(), '.claude', 'skills', 'vision', '.openrouter-usage.json');

function quotaStatePath() {
  return process.env.OPENROUTER_USAGE_STATE_PATH || QUOTA_STATE_PATH_DEFAULT;
}

function openrouterDailyLimit() {
  const n = parseInt(process.env.OPENROUTER_DAILY_LIMIT || '50', 10);
  return Number.isFinite(n) && n > 0 ? n : 50;
}

function quotaToday() {
  return new Date().toISOString().slice(0, 10);
}

function readQuotaState() {
  try {
    const s = JSON.parse(fs.readFileSync(quotaStatePath(), 'utf-8'));
    if (s && s.date === quotaToday()) return { date: s.date, count: s.count || 0, exhausted: !!s.exhausted };
  } catch { /* 无记录/损坏 → 当日从零开始 */ }
  return { date: quotaToday(), count: 0, exhausted: false };
}

function writeQuotaState(s) {
  try { fs.writeFileSync(quotaStatePath(), JSON.stringify(s), 'utf-8'); } catch { /* 水位记录失败不阻塞调用 */ }
}

/** 当前水位：{ used, limit, exhausted }（exhausted 含显式标记与计数达限两种来源） */
function openrouterQuota() {
  const s = readQuotaState();
  const limit = openrouterDailyLimit();
  return { used: s.count, limit, exhausted: !!s.exhausted || s.count >= limit };
}

function recordOpenrouterSuccess() {
  const s = readQuotaState();
  s.count += 1;
  writeQuotaState(s);
}

function recordOpenrouterExhausted() {
  const s = readQuotaState();
  s.exhausted = true;
  writeQuotaState(s);
}

/**
 * 调用前的配额闸门：openrouter 耗尽 → 返回跳过原因；其余后端返回 null。
 */
function quotaGateSkipReason(backend) {
  if (backend.name !== 'openrouter') return null;
  const q = openrouterQuota();
  if (!q.exhausted) return null;
  return `当日配额已耗尽 (${q.used}/${q.limit})，明日自动重置——如需立即恢复请配付费 key 或调 OPENROUTER_DAILY_LIMIT`;
}

// ─── 视觉判定（探测/审查共用） ─────────────────────

const COLOR_WORDS = ['白', '黑', '灰', '红', '蓝', '绿', '黄', '橙', '紫', '粉',
  '浅', '深', '暖', '冷', '暗', '亮', '米', '棕', '青', '褐',
  '宣纸', '朱砂', '米白', '奶白', '象牙',
  'white', 'black', 'gray', 'red', 'blue', 'green', 'yellow', 'dark', 'light', 'warm', 'cool'];

/** 检测模型响应中的视觉拒绝信号 */
function detectVisualRefusal(text) {
  const refusalPatterns = [
    /无法.*(查看|看到|识别|分析|访问|处理).*图片/i,
    /不能.*(查看|看到|识别|分析|访问|处理).*图片/i,
    /没有.*视觉/i,
    /我.*(看不|无法看|不能看)/i,
    /无法处理图片/i,
    /不支持.*图片/i,
    /text-only/i,
    /语言模型.*不能/i,
    /作为.*语言模型/i,
    /我无法直接查看/i,
    /i.*(can't|cannot).*(see|view|access|process).*(image|picture|screenshot)/i,
    /unable.*(see|view|access|process).*(image|picture|screenshot)/i,
    /cannot.*(analyze|examine|review).*(image|screenshot)/i
  ];
  for (const pattern of refusalPatterns) {
    const match = text.match(pattern);
    if (match) return match[0];
  }
  return null;
}

/**
 * 评估探测响应：模型是否真的看到了图片。
 * 拒绝信号 → 不通过；描述出颜色词 → 通过；模糊 → 不通过（fail-closed）。
 */
function evaluateProbeResponse(response) {
  const refusal = detectVisualRefusal(response);
  if (refusal) {
    return { capable: false, reason: `模型明确表示无法查看图片: "${response.substring(0, 80)}"` };
  }
  const hasColorWord = COLOR_WORDS.some(w => response.toLowerCase().includes(w));
  if (hasColorWord) return { capable: true };
  return { capable: false, reason: `模型响应不含颜色词（疑似无视觉）: "${response.substring(0, 80)}"` };
}

// ─── 探测：沿链找第一个能识图的后端（fail-closed） ──

// ⚠️ prompt 不得包含任何颜色示例（如"红色"）——text-only 模型复述示例即可
// 骗过探测（假阴性），2026-09-07 glm-5.3-flash 实测发现
const PROBE_PROMPT = '这是一张纯色图片。它是什么颜色？只回答一个颜色词，不要输出其他内容。';

/**
 * @param {object} [opts]
 * @param {string} [opts.forceBackend]  只探测指定后端
 * @param {string} [opts.testImage]     自定义探测图（路径/url），默认运行时生成 8×8 红图
 * @param {number} [opts.timeoutMs]     单后端超时（默认 30000）
 * @returns {Promise<{capable:boolean, backend?:string, model?:string, reason?:string, modelResponse?:string, tried:string[]}>}
 */
async function probe(opts) {
  const o = opts || {};
  const forced = o.forceBackend ? getBackendByName(o.forceBackend) : null;
  // forceBackend 指定的名字不在链上（历史别名如 maas/anthropic 或拼写错误）→ 降级为整链
  const backends = forced ? [forced] : getBackends().filter(b => b.configured);

  if (backends.length === 0) {
    return { capable: false, reason: '无可配置的视觉后端（需要 cc-switch 代理或任一 key）', tried: [] };
  }

  const testImage = o.testImage
    ? resolveImage(o.testImage)
    : resolveImage(makeProbePng());

  const tried = [];
  const skipNotes = [];
  for (const b of backends) {
    tried.push(b.name);
    const quotaSkip = quotaGateSkipReason(b);
    if (quotaSkip) {
      skipNotes.push(`${b.name}: ${quotaSkip}`);
      o._log && console.warn(`[PROBE] ${b.name} 跳过: ${quotaSkip}`);
      continue;
    }
    try {
      // maxTokens 512：思考型模型（如 glm-5.3-flash）先在 thinking 块烧输出预算，
      // 64 会被吃光导致 text 为空（2026-09-07 实测）
      const payload = buildPayload([testImage], PROBE_PROMPT, b, o.probeMaxTokens || 512);
      const timeoutMs = o.timeoutMs || 30000;
      const signal = AbortSignal.timeout(timeoutMs);
      const { text, usage } = await request(b, payload, signal);
      const verdict = evaluateProbeResponse(text.trim());
      if (verdict.capable) {
        if (b.name === 'openrouter') recordOpenrouterSuccess();
        return { capable: true, backend: b.name, model: b.model, modelResponse: text.trim(), usage, tried };
      }
      // 该后端识图失败/无视觉，记录原因后继续下一后端
      o._log && console.warn(`[PROBE] ${b.name} 通过但未识别出颜色: "${text.substring(0, 60)}"`);
    } catch (err) {
      // 区分"连接级失败"（不可达）与"存活但不可用"（如 503 未配置供应商）——
      // 一律报"不可达"会误导（V4 验证发现）：代理活着只是没配供应商，不是连不上
      const _msg = String(err.message).substring(0, 120);
      const _kind = /ECONNREFUSED|ETIMEDOUT|ENOTFOUND|aborted/i.test(_msg) ? '不可达' : '不可用';
      if (b.name === 'openrouter' && err.statusCode === 429) recordOpenrouterExhausted();
      o._log && console.warn(`[PROBE] ${b.name} ${_kind}: ${_msg}`);
    }
  }
  const skipSuffix = skipNotes.length > 0 ? `；跳过: ${skipNotes.join('；')}` : '';
  return {
    capable: false,
    reason: `全部 ${tried.length} 个后端不可用或无法识图（${tried.join(', ')}）${skipSuffix}`,
    tried
  };
}

// ─── 识图：带链内 failover（fail-closed） ──────────

/**
 * @param {Array<string|object>} images  图片路径 / http(s) URL / resolveImage 结果
 * @param {string} prompt
 * @param {object} [opts]
 * @param {string} [opts.forceBackend]  强制指定后端（跳过 failover）
 * @param {number} [opts.maxTokens]
 * @param {number} [opts.timeoutMs]      单后端超时（默认 120000）
 * @returns {Promise<{ok:boolean, backend?:string, model?:string, text?:string, usage?:{inputTokens:number|null,outputTokens:number|null}, error?:string, tried:string[]}>}
 */
async function analyze(images, prompt, opts) {
  const o = opts || {};
  const forced = o.forceBackend ? getBackendByName(o.forceBackend) : null;
  // forceBackend 指定的名字不在链上（历史别名如 maas/anthropic 或拼写错误）→ 降级为整链
  const backends = forced ? [forced] : getBackends().filter(b => b.configured);

  const resolvedImages = (Array.isArray(images) ? images : [images]).map(resolveImage);
  const tried = [];
  const errors = [];

  for (const b of backends) {
    tried.push(b.name);
    const quotaSkip = quotaGateSkipReason(b);
    if (quotaSkip) {
      errors.push(`${b.name}: ${quotaSkip}`);
      continue;
    }
    try {
      const payload = buildPayload(resolvedImages, prompt, b, o.maxTokens || 4096);
      const signal = AbortSignal.timeout(o.timeoutMs || 120000);
      const { text, usage } = await request(b, payload, signal);
      const trimmed = text.trim();

      const refusal = detectVisualRefusal(trimmed);
      if (refusal) {
        errors.push(`${b.name}: 模型拒绝看图(${refusal})`);
        continue;
      }
      if (!trimmed) {
        const truncated = usage && usage.stopReason === 'max_tokens';
        errors.push(`${b.name}: 空响应${truncated ? '（stop_reason=max_tokens：思考型模型输出预算被 thinking 耗尽，需调大 maxTokens）' : ''}`);
        continue;
      }
      if (b.name === 'openrouter') recordOpenrouterSuccess();
      return { ok: true, backend: b.name, model: b.model, text: trimmed, usage, tried };
    } catch (err) {
      if (b.name === 'openrouter' && err.statusCode === 429) recordOpenrouterExhausted();
      errors.push(`${b.name}: ${String(err.message).substring(0, 150)}`);
    }
  }

  return {
    ok: false,
    error: errors.join(' | '),
    tried,
    hint: '视觉门禁 fail-closed：无可用视觉后端时停止该节点，不降级。'
      + '可切换 cc-switch 到视觉映射配置，或配 OPENROUTER_API_KEY/DASHSCOPE_API_KEY。'
  };
}

module.exports = {
  getBackends,
  getBackendByName,
  describeChain,
  resolveImage,
  buildPayload,
  request,
  makeProbePng,
  // PNG 组装原语（导出供 review.js 合成 canary 阳性对照图复用）
  crc32,
  pngChunk,
  probe,
  analyze,
  detectVisualRefusal,
  evaluateProbeResponse,
  // OpenRouter 逃生门配额水位（P0-1）
  openrouterQuota,
  recordOpenrouterSuccess,
  recordOpenrouterExhausted,
  quotaGateSkipReason,
  // 探测 prompt（导出供单测断言无答案泄漏）
  PROBE_PROMPT
};
