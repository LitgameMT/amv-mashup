---
name: amv-mashup
description: 动漫/影视高燃卡点混剪（AMV）本地全离线工作流。先分析 BGM 的歌词、情感与叙事弧线并制定导演企划（景别演进 + 主题逻辑），再基于 librosa 提取节拍/强拍/能量曲线与 Drop，结合 FFmpeg 帧级精确硬切、动作 Match Cut、原声/替换打击音效突出（含 BGM 自动闪避 Ducking）与克制的黑白反差/白闪/缩放冲击/震动特效。当用户要求做动漫混剪、AMV、燃剪、卡点混剪、拔刀/打响指踩点时触发。
---

# AMV 叙事卡点混剪 Skill（`amv-mashup`）

> 适配本机 D 盘离线环境：`D:\tools\venvs\amv\Scripts\python.exe`（`librosa` / `soundfile` / `scipy` / `numpy` / `pillow`）+ `FFmpeg 9.1`（已在 `PATH`）。
> 禁止升级 `D:\tools\venvs\funasr` 中的 PyTorch；本 skill 独立使用 `D:\tools\venvs\amv`。

## 核心铁律（先灵魂，后卡点）

1. **禁止“为卡点而切刀”的无逻辑拼接**：动手选镜前**必须先听完 BGM 并拆解歌词、情感走向与叙事主题**，先写一份简明的「导演企划书」（每段讲什么、从什么景别演进到什么景别、为什么放这个镜头）。
2. **景别与情绪同步呼吸**：
   - 缓前奏 / 寂静段 → **广角大远景、宏观环境、孤立背影、缓慢推镜、交代世界观与故事氛围**
   - 主歌 / 情感段 → 中景、双人羁绊、眼神特写、情绪递进
   - 急停 / 蓄势段 → 停顿留白（合刀、低头、握拳、打响指），**声音抽空再破局**
   - 高潮 / 爆发段 → 激烈打斗、正面对撞、大招爆发、动作 Match Cut + 克制冲击特效
   - 尾奏 / 余韵段 → 归鞘收刀、广阔远景/回眸定格，与开篇形成**首尾闭环**
3. **音画严格匹配 + 突出人物原声与动作音效**：
   - **禁止“画面没动作却硬配刀声/轰鸣”**！对峙、凝望、环境空镜只保留自然环境声/呼吸/台词，**绝不为了凑鼓点强塞刀剑音效**；如果某个重拍确实需要一记刀响或响指，**直接换上有该动作的镜头**。
   - **实测瞬态峰值零误差对齐**：叠加或替换强化音效前，必须先跑 `scripts/detect_sfx_peaks.py` 测出原视频自身音轨的精确动作爆发秒数 `peak`，并用 `offset = (peak - in) / speed` 严格对齐（**同时确保 `in <= peak <= in + out_dur * speed`，绝不能把动作本身剪掉！**）。
   - **融入人物原声，且必须让人物把话讲完**：角色台词、呼唤、独白、喘息与嘶吼是燃剪的灵魂。**禁止在人物说话或喊叫中途硬切走、再切回来续播**——必须先听清完整台词的起止秒数（留出句首起音和句尾余韵），完整放完一句再切镜；如节奏实在放不下，宁可换用无台词的纯动作镜头。
   - **禁止 `A→B→A` 回跳割裂剪辑**：不能在 A 画面中途插入 B 画面后又切回 A 继续播同一段动作或场景。要么把 A 截断直接切到 B（不再回到 A），要么把 A 的完整动作放完再切到 B；同一源视频的不同镜头优先按章回式连续推进、避免反复打断和重复片段。
   - **禁止残留 1–3 帧闪切尾帧**：切镜边界务必核对源视频原生切点，绝不让下一个原片镜头只露出 1–几帧就立刻切走（观众会以为没剪干净）。
   - **动作语义符合逻辑**：开启战斗/高潮的转场必须用**「拔刀 / 握刀 / 蓄势」**，战后收尾才用**「合刀 / 归鞘」**，禁止在没有拔刀铺垫且即将开打前莫名放收刀。
   - 在强 SFX/原声台词触发瞬间**主动对 BGM 做瞬时闪避（Sidechain / Ducking）**，人声唱段进入后应适度收低 BGM（如 `0.70–0.76`）并大胆提拉原声与打击音效（`sfx_vol` 可至 `1.25–1.65`），确保音效穿透力十足。

## 标准工作流（七步法）

### 1. 听审 BGM + 提取节拍与能量曲线
```powershell
D:\tools\venvs\amv\Scripts\python.exe "D:\tools\video-editing-skills\skills\amv-mashup\scripts\analyze_bgm.py" "<BGM路径>" --start 0 --end 70 --out "<工作目录>\beats.json"
```
并用 `read_file` 分段听音频，记录每句歌词、人声情绪转折、BPM、`beats`/`downbeats`/`drops`/`dips`。

### 2. 输出导演企划书（先定逻辑，再选镜头）
明确写出：
- 主题一句话
- 每一时间段对应的歌词含义 / 情绪 / 景别层次 / 关键音效设计

### 3. 扫描并抽帧打标素材（按景别分类）
```powershell
D:\tools\venvs\amv\Scripts\python.exe "D:\tools\video-editing-skills\skills\amv-mashup\scripts\scan_clips.py" "<素材目录>" --out-json "<工作目录>\clips.json" --sheets-dir "<工作目录>\sheets"
```
同时兼顾**远景环境/叙事素材**与**拆分动作/燃战素材**，用接触表确认分辨率、画质、有无水印及精确爆发帧。

### 4. 生成/准备强化打击音效（SFX）
可用 `scripts/gen_sfx.py` 离线合成高质感打击音效包（`snap_hit.wav` 清脆响指强化、`sword_draw.wav` 金属拔刀环鸣、`sheathe_click.wav` 合刀咔哒、`slash_whoosh.wav` 破风斩击、`sub_boom.wav` 电影级低频重击、`metal_clash.wav` 白刃撞铁火星、`black_flash_boom.wav` 黑闪爆发），与原视频高光音轨按需叠加或替换。

### 5. 编排 `edit_plan.json` 并渲染（支持 SFX 触发自动 BGM 闪避）
```powershell
D:\tools\venvs\amv\Scripts\python.exe "D:\tools\video-editing-skills\skills\amv-mashup\scripts\render_edl.py" "<edit_plan.json>" --work-dir "<工作目录>\work" --out "<成片.mp4>"
```
`edit_plan.json` 每个镜头支持：
- `sfx_vol`：原视频音效音量（默认 `0`）
- `sfx_override` / `extra_sfx`：附加或替换的强化音效数组（`[{"path": "...", "offset": 0.0, "vol": 0.9, "duck": 0.45}]`），其中 `duck` 指定在音效触发窗口把 BGM 瞬时压低多少（`0.0~0.7`）！
- `fx`：`fade_in` / `fade_out` / `flash_white` / `flash_black_in` / `bw_impact` / `punch_zoom` / `shake`
- `letterbox_ratio`：可选电影宽银幕黑边比例（如 `2.39`，`1920×1080` 下有效画面 `1920×804`，上下各 `138px` 纯黑边；在所有特效/白闪之后压黑边确保边缘纯净）。
- **文武分明 + 单向递增**：有台词的镜头保持完整不腰斩，无长台词的纯武戏可按鼓点跨番快切；编排完用脚本校验同一 `src` 的 `in` 时间戳严格单调递增、零重叠。

### 6. 音画双审与清理
- 用 `read_file` 或抽帧接触表 + `ffmpeg volumedetect` 核验画面衔接、零 1–3 帧尾帧、无削波破音及音效穿透度。
- 删除 `work/`、临时接触表及废弃中间产物。

### 7. 电影级字幕与人物台词动效（可选）
借鉴热门 AMV 极简风格，可复用 `scripts/render_overlay_template.mjs` + `scripts/compose_subtitles_template.py`（零额外下载，本机无头 Microsoft Edge + Node 24 原生 WebSocket CDP 渲染 Chromium 矢量透明图层，再由 FFmpeg `-c:a copy` 无损合成）：
- **下黑边双语歌词**：置于 `2.39:1` 下黑边内（`y=942..1080`），不遮挡打戏；英文宽字距大写 + 关键词发光高亮，下行细体中文，配微上浮淡入淡出。
- **人物台词（极简无框纯日文）**：不要偏框、不要多余角标或中文副标，直接让干净发光的日语台词悬浮在人物视线/暗空区，搭配轻微全屏氛围特效（如咆哮红暗脉冲 / 冷静肃杀降彩度扫描线）。
- **Drop 主标题 & 尾奏海报落版**：克制使用宽字距无衬线电影标题与光刃/淡出收尾。
- 完成后同样清理 `lyrics_png/`、`seq_png/` 与核验截图。
