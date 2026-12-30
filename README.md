# AI 年度回放 · AI Year Replay

把自己电脑上的 AI 使用记录，做成一张能翻页、能听、能带走的年度唱片。

**[下载最新版 Skill（ZIP，约 2.5 MB）](https://github.com/fisecoco-byte/ai-year-replay/releases/latest/download/ai-year-replay.zip)**　·　[查看版本](https://github.com/fisecoco-byte/ai-year-replay/releases)　·　[统计范围](references/sources.md)

![年度回放的默认封面插画，戴着耳机的旅人与机器人坐在唱片上俯瞰夜色](assets/cover.webp)

## 安装和使用

将下载的 `ai-year-replay.zip` 交给能访问本机文件并支持 Skills 的 Agent，发送这句话即可。

> 请检查并安装附件中的 ai-year-replay Skill，用这台电脑上今年的 AI 使用记录生成一份带音乐的离线年度报告。使用默认插画和配乐，保留统计数字，隐藏项目和对话内容。

也可以手动安装到 Codex。解压后，把整个 `ai-year-replay` 文件夹放到 `~/.codex/skills/`，确认文件路径是 `~/.codex/skills/ai-year-replay/SKILL.md`。自定义了 `CODEX_HOME` 时，放在它的 `skills` 子目录。新开会话，输入以下提示。

```text
$ai-year-replay 生成我的年度 AI 使用报告。
```

报告是一个独立的 HTML 文件。用浏览器打开，点击「开启年度回放」即可播放音乐。支持自动翻页、手机滑动和方向键，末页可保存 PNG 海报。

## 换成自己的风格

- **只换封面**　让 Agent 画一幅雪山日出，其他插画和配乐保持默认。
- **只换音乐**　让 Agent 创作一段轻快的原创钢琴曲，或使用自己提供的音频。
- **整套定制**　让 Agent 按统一风格重画插画并重新配乐。未替换的场景自动使用内置素材。

默认包包含 8 幅插画和 72 秒纯音乐。重新创作需要你自己的 Agent 具备相应能力。文件名和格式见[素材替换指南](references/art-direction.md)。

## 直接运行

基础网页需要 Python 3.9 或更高版本。在解压后的技能目录中运行下面的命令。Windows 可将 `python3` 换成 `py -3`。

```sh
python3 -B scripts/replay.py --out outputs/AI-Replay.html
```

可以通过 `--year` 指定年份，通过 `--only` 选择工具。还支持 `--art-dir`、`--music` 和 `--no-music`。使用 `--help` 查看完整选项。

```sh
python3 -B scripts/replay.py --only "Codex,Claude Code,Antigravity,ZCode" --out outputs/selected.html
```

读取部分 Codex 压缩日志需要 Python 的 Zstandard 支持或本机的 `zstd`。只有脚本导出海报或视频时需要额外的 Node.js、Playwright 和 Chromium，导出视频还需要 FFmpeg。操作方法见 [SKILL.md](SKILL.md)。

## 数据和隐私

- 支持识别 Codex、Claude Code、Antigravity、OMP、ZCode、Hermes、Kimi Code、Qoder、OpenCode 的部分本地记录格式。Gemini 仅统计本地 Antigravity 中能确认的调用。ChatGPT 可选导入自己导出的 `conversations.json`。
- 生成脚本在本机运行，无需账号密钥。安装包不含个人报告。网页只嵌入汇总数据、固定词表中的通用短句和所用素材，不嵌入项目名、路径和原始聊天记录。
- 消息和调用分别统计。Token 处理量可能包含缓存读取、自动化任务和子代理。书本换算是帮助理解数量级的类比。历史保留时间、客户端版本和记录格式会影响覆盖范围。
- 自选图片和音频会原样嵌入网页。分享前请检查它们的内容、元数据和使用授权。只分享生成的成品，无需发送日志或账号配置。
