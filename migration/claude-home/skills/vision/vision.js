#!/usr/bin/env node
/**
 * 全局识图脚本 — 给无原生视觉的模型提供看图能力（薄 CLI，核心在 vision-client.js）
 *
 * 单一事实源：`vision-client.js`（同目录）。本文件只负责参数解析 + 调用 + 输出。
 * 后端链（自动 failover，见 client）：
 *   1. cc-switch 本地代理（默认，零配置，sonnet→视觉模型映射）
 *   2. openrouter（逃生门，不切 cc-switch 也可用）
 *   3. dashscope（qwen-vl）
 *   4. custom（任意 OpenAI 兼容端点）
 *
 * 用法:
 *   node vision.js <图片路径> [问题]                       # 自动沿链找可用后端
 *   node vision.js --url <图片链接> [问题]
 *   node vision.js --backend <cc-switch|openrouter|dashscope|custom> <图片路径> [问题]  # 强制后端
 *   node vision.js --list                                  # 查看后端链与配置状态
 *
 * 环境变量见 vision-client.js（可用 VISION_BACKEND 设默认后端；key 放同目录 .env）。
 */

'use strict';

const vision = require('./vision-client.js');

// ─── 参数解析 ─────────────────────────────────────

function parseArgs() {
  const argv = process.argv.slice(2);
  let imageSource = '';
  let prompt = '';
  let isUrl = false;
  let backend = process.env.VISION_BACKEND || '';

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--url' && argv[i + 1]) {
      isUrl = true;
      imageSource = argv[++i];
    } else if (a === '--backend' && argv[i + 1]) {
      backend = argv[++i];
    } else if (a === '--list') {
      return { list: true, backend };
    } else if (!a.startsWith('--')) {
      if (!imageSource) imageSource = a;
      else prompt = prompt ? prompt + ' ' + a : a;
    }
  }
  if (!prompt) prompt = '请用中文详细描述这张图片的内容，包括布局、颜色、文字、组件。';
  return { imageSource, prompt, isUrl, backend, list: false };
}

// ─── 入口 ─────────────────────────────────────────

async function main() {
  const args = parseArgs();

  if (args.list) {
    console.log(vision.describeChain());
    return;
  }

  if (!args.imageSource) {
    console.error('用法: node vision.js <图片路径> [问题]');
    console.error('      node vision.js --url <图片链接> [问题]');
    console.error('      node vision.js --backend <cc-switch|openrouter|dashscope|custom> <图片路径> [问题]');
    console.error('      node vision.js --list');
    process.exit(1);
  }

  const image = args.imageSource; // 传给 analyze：路径/URL 均可，client 自行判别
  const opts = args.backend ? { forceBackend: args.backend } : {};

  try {
    const result = await vision.analyze(image, args.prompt, opts);
    if (!result.ok) {
      console.error(`识图失败: ${result.error}`);
      console.error(`提示: ${result.hint || ''}`);
      console.error('可用: node vision.js --list 查看后端，--backend 强制指定');
      process.exit(1);
    }
    console.log(`[${result.backend} · ${result.model}]`);
    console.log(result.text);
  } catch (err) {
    console.error(`识图失败: ${err.message}`);
    process.exit(1);
  }
}

main();
