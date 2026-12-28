# amv-mashup · 本地离线 AI 动漫混剪 Skill

一套面向 AI Agent（支持 Claude Code / WorkBuddy / Antigravity / Cursor 等 Skills 规范）的 **本地全离线动漫/影视高燃卡点混剪（AMV）工作流**。

> **先灵魂，后卡点。** 让 AI 先听完 BGM、拆解歌词情感与叙事弧线，再调用本地 Python 脚本与 FFmpeg 完成节拍分析、素材扫描打标、瞬态峰值对齐、打击音效合成、帧级硬切与电影级双语字幕合成。

---

## 核心特性

- **七步法工作流（`SKILL.md`）**：听审 BGM 与提取节拍 → 输出导演企划书 → 扫描素材接触表 → 准备/合成打击音效 → `edit_plan.json` 帧级渲染与自动 BGM 闪避 → 音画双审 → 矢量电影级字幕合成。
- **老师傅级混剪铁律**：
  - 禁止为卡点而无逻辑拼接；景别与情绪同步呼吸（远景 → 中景 → 蓄势 → 高潮 → 首尾闭环）。
  - **文武分明**：有台词的文戏必须完整放完一整句，禁止腰斩。
  - **单向递增零回跳**：同一源视频的入点时间戳严格递增，禁止 `A→B→A` 回跳。
  - **零 1–3 帧闪切尾帧**，严核源片原生切点。
  - **动作语义正确**：开战用拔刀/蓄势，收尾用合刀/归鞘。
  - **实测瞬态峰值零误差对齐**：绝不靠肉眼猜响指/拔刀秒数。
- **100% 本地离线，零云端算力费用**：内置 8 枚纯数学波形合成的 48kHz 立体声无版权打击音效（`sfx/`）。

---

## 目录结构

```text
amv-mashup/
├── SKILL.md                              # 核心规范、铁律与七步法工作流
├── scripts/
│   ├── analyze_bgm.py                    # librosa 提取 BPM、节拍、强拍、Drop 与低谷
│   ├── scan_clips.py                     # 批量扫描素材并生成带标签缩略图接触表
│   ├── detect_sfx_peaks.py               # 实测原片音轨瞬态峰值（响指/拔刀/合刀）
│   ├── gen_sfx.py                        # 离线合成 8 枚 48kHz 无版权打击音效
│   ├── render_edl.py                     # 帧级硬切 + 2.39:1 宽银幕黑边 + 特效 + 动态 BGM 闪避
│   ├── render_overlay_template.mjs       # 无头 Edge CDP 矢量透明字幕与双语歌词模板
│   └── compose_subtitles_template.py     # FFmpeg 讲话氛围特效与透明图层无损合成模板
└── sfx/                                  # 预生成的 8 枚 48kHz 无版权打击音效
    ├── snap_hit.wav
    ├── sword_draw.wav
    ├── sheathe_click.wav
    ├── slash_whoosh.wav
    ├── metal_clash.wav
    ├── sub_boom.wav
    ├── black_flash.wav
    └── riser_2s.wav
```

---

## 环境依赖

- Python 3.10+：`librosa`、`soundfile`、`scipy`、`numpy`、`pillow`
- `FFmpeg`（建议加入系统 `PATH`）
- （可选）Node.js 20+ 与 Microsoft Edge（用于 `render_overlay_template.mjs` 无头矢量字幕渲染）

```bash
pip install librosa soundfile scipy numpy pillow
```

---

## 快速上手

1. **安装 Skill**：将本仓库放入你的 AI Agent 本地技能目录（例如 `~/.agents/skills/amv-mashup/`）。
2. **准备素材**：准备一首 BGM 音频和一个装有动漫/影视片段的文件夹。
3. **直接发给 AI**：
   > 「用 `amv-mashup` 帮我剪一条高燃动漫卡点混剪，BGM 是 `xxx.mp3`，素材都在 `clips/` 目录里。」

AI 会自动读取 `SKILL.md` 规范，按七步法依次分析节奏、制定企划、扫描素材、对齐音效并渲染输出成片。

---

## 常用脚本命令示例

```bash
# 1. 分析 BGM 节拍与能量曲线
python scripts/analyze_bgm.py "bgm.mp3" --start 0 --end 70 --out "work/beats.json"

# 2. 扫描素材并生成接触表
python scripts/scan_clips.py "clips/" --out-json "work/clips.json" --sheets-dir "work/sheets"

# 3. 实测动作片段瞬态峰值秒数
python scripts/detect_sfx_peaks.py "clips/sword_draw.mp4"

# 4. 重新生成 8 枚离线打击音效
python scripts/gen_sfx.py --out-dir "sfx"

# 5. 按剪辑计划表渲染成片（含 BGM 自动闪避与 2.39:1 宽银幕黑边）
python scripts/render_edl.py "work/edit_plan.json" --work-dir "work/tmp" --out "output.mp4"

# 6. 合成透明矢量字幕与双语歌词（可选）
python scripts/compose_subtitles_template.py --base-video "output.mp4" --work-dir "work/subs" --out "output_SUB.mp4"
```

---

## License

[MIT License](LICENSE)
