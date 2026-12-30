---
name: ai-year-replay
description: 为用户生成中文年度 AI 使用报告、像年度听歌回放一样的离线音乐网页、Token 用量与书本换算、年度海报或竖屏视频。适合用户要求总结自己年度 AI 使用习惯、比较本机 Agent 用量、定制年度回放插画或配乐时使用。统计只读，默认不包含项目、对话原文和身份信息。
---

# AI 年度回放

以当前用户本机可核实的数据生成一份可保存和分享的报告。按用户指定年份统计，未指定时取本地当前年。不要把别人的报告、示例数据、网页访问次数或推测的单次用量当作使用记录。

## 选择素材

用户想直接生成报告时，使用包内原创插画和纯音乐，不需要先做选择。如果用户指定了自己的文件、画风、音乐风格，或想让自己的 Agent 创作，按 [素材替换方式](references/art-direction.md) 处理。可以只换一张插画或只换音乐。仅为明确要求重做的素材调用可用生成工具，生成指令不包含使用日志或私人项目内容。参考素材仅使用用户明确指定的文件。明确要求静音时用 `--no-music`。需要新素材但当前环境无法生成时说明限制和实际使用的默认素材，不要把默认作品说成刚生成的。

## 制作

将本技能目录作为脚本路径基准，输出放在用户工作区。下面用 `SKILL_DIR` 代表当前 SKILL.md 的父目录，请解析为实际路径。只需 Python 3.9 或更新版本。Windows 可使用 `py -3`。

```sh
python3 -B "$SKILL_DIR/scripts/replay.py" --out "outputs/AI-Replay.html"
```

- 通过 `--year YYYY` 指定年份。可用 `--only "Codex,Claude Code,Antigravity,ZCode"` 限定工具，不指定则自动检查支持的本地来源。
- 仅当用户提供或明确指定本地 ChatGPT 导出文件时追加 `--chatgpt "/path/to/conversations.json"`。不登录云端，不读取浏览器记录。Gemini 仅统计本地 Antigravity 内有标记的调用。
- 可选 `--art-dir "work/art"`、`--music "work/score.mp3"`。用户没有要求覆盖已有文件时，选择空闲文件名。
- 如果 Codex 的压缩日志无法读取，优先使用已有 zstd、Python 的 compression.zstd 或 zstandard。需要且允许补依赖时可用 `uv run --no-project --with zstandard python -B` 替代 python3。基本网页不需要 API 密钥或构建前端。
- 工具口径与缺失数据见 [统计范围](references/sources.md)。警告只说明来源和缺失项。未发现可用数据时说明具体缺口，不编造报告。检查汇总前不要把调用数当作提问数。
- 网页的末页可下载 PNG 海报。已安装 Node、Playwright 及配套 Chromium 时，可在可解析 playwright 的工作目录运行 `node "$SKILL_DIR/scripts/export.cjs" "outputs/AI-Replay.html" "outputs/AI-Replay.png"` 导出海报。仅在用户需要视频时加第三个参数 `"outputs/AI-Replay.mp4"`，需要 FFmpeg。只对本次生成并验证过的网页运行导出器。

## 自检与交付

检查手机和桌面的封面、数据页与末页，确认无溢出、素材完整、点击可播放、自动和手动翻页、海报下载可用。没有可运行浏览器时不要声称已完成视觉检查。查看脚本的统计来源和警告，区分个人消息和包含自动任务的模型处理量。书本数是预设尺度的换算，不能当作实际阅读或创作量。

只交付用户要求的成品，附统计时间范围、可用来源与重要缺失。用户需要分享时，保留汇总与允许的通用短语，不暴露本机路径、项目、标识符、提示词或逐条轨迹。自选图片音频原样嵌入，分享前注意文件内容、元数据和使用权。不自动上传或向第三方发送。分发 Skill 只打包技能目录，排除报告、缓存、私人素材、日志与本机配置。
