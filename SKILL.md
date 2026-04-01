# Publish Skill — 文章发布流程

> 文章写完了 → 总结核心思想 → 出标题 → 生成配图 prompt → (可选) 生成配图 → 排版推送到微信草稿箱

## Trigger

- `/publish`
- 用户发来一篇完整文章并表示想发布（"帮我出标题"、"准备发了"、"走发布流程"）
- 从 `/write` 流程衔接过来

## 输入

用户发来的文章全文。可以是：
- 直接粘贴在对话里的文章内容
- 指定文件路径（如 `草稿/2026-03-07.md`）
- 从 `/write` 流程传递过来的定稿内容

如果用户指定了文件路径，先用 Read 工具读取文件内容。

## 流程

Step 1-3 为核心流程（必走），Step 4-6 为可选的微信发布流程。
Step 3 完成后询问用户是否继续推送微信，不需要的话 Step 3 结束即可。

---

### Step 1: 总结核心思想

读完全文，用 **1-3 句话**提炼核心思想。

注意：这不是摘要/概要，而是回答"这篇文章到底在说什么"——作者真正想表达的那个点。

输出格式：
```
**核心思想：**
[1-3句话]
```

输出后等用户确认或调整，再进入下一步。

---

### Step 2: 出标题

基于核心思想，生成 **3-5 个标题候选**，用 AskUserQuestion 让用户选。

**标题风格要求：**
- 4-6 个字
- 短、有梗、略带自嘲或反差感
- 不要太正经、不要标题党
- 参考风格：`ai时代`、`格局需要打开`、`汇率对冲的魔法时刻`、`甲方体质觉醒`

用 AskUserQuestion 工具呈现选项，让用户选择或自己输入。

---

### Step 3: 生成配图 prompt

用户选定标题后，根据**核心思想 + 选定标题**，生成英文配图 prompt。

使用以下模板，只需填写 Content 部分的场景描述：

```
A cinematic wide-angle illustration with an ultra-wide 2.35:1 aspect ratio,
horizontal composition only, no vertical cropping, no zoom, no framing cut-off.

The scene is composed like a movie still, with strong left-to-right visual flow,
clear foreground, midground, and background separation,
and wide environmental storytelling space.

Style: exaggerated cartoon illustration, clean lines, rich lighting, soft shadows, cinematic color grading.

Content:
<根据文章核心思想 + 标题生成的一句话场景描述>

Camera & framing:
Wide lens, eye-level perspective, panoramic composition, subject centered horizontally,
ample negative space on both sides.

Constraints:
– No text, no letters, no subtitles
– No logos, no UI overlays
– No borders or frames
– No cropping or zooming
– Entire scene must fit naturally within a 2.35:1 widescreen frame
```

**Content 场景描述要求：**
- 一句英文，具体、有画面感
- 要能传达文章的情绪/氛围
- 不要太抽象，要有具体的视觉元素

---

### 输出汇总（Step 3 完成后）

给出最终汇总，方便用户复制：

```
---
**标题：** [选定的标题]

**配图 prompt：**
[完整 prompt]
---
```

然后询问：

```
要推送到微信公众号草稿箱吗？如果需要，继续往下走：
1. 你先用上面的 prompt 生成配图
2. 把图片发给我（会作为封面图）
3. 我帮你排版 + 推送草稿
```

用户不需要推送微信的话，到这里就结束了。

---

### Step 4: 生成配图（用户操作）

用户拿 Step 3 的 prompt 去生成图片，然后在对话里贴图。

收到图片后，用以下命令按时间排序找到最新的图片：

```bash
find ~/.claude/image-cache/ -type f \( -name "*.png" -o -name "*.jpg" -o -name "*.jpeg" -o -name "*.webp" \) 2>/dev/null | xargs ls -lt 2>/dev/null | head -5
```

取时间最新的那个文件，用 Read 工具确认是用户刚发的配图（而不是之前的截图等），然后进入下一步。

**注意**：
- 不要问用户图片保存在哪里，直接去 `~/.claude/image-cache/` 找
- **不要用 Glob 工具**（Glob 有时找不到隐藏目录下的文件），用 Bash + find 命令
- 图片按 session ID 分子文件夹存放，最新的图片不一定在当前 session 的文件夹里，所以必须跨所有子文件夹按时间排序
- 用 Read 工具打开图片确认内容（Claude Code 支持读取图片），避免拿错

---

### Step 5: CTA + 排版 + 推送

**5a. CTA 确认**

使用默认 CTA 文案，让用户确认或修改：

```
**默认 CTA：**
对 AI 感兴趣的朋友，欢迎加入我的交流群「AI元年」，200+ 人在里面聊工具、聊玩法、聊实战，氛围很好。群满了没法扫码，加我微信 _xueyuanhuang，备注「AI元年」+ 自我介绍，我拉你～
```

等用户确认 CTA 文案。

**5b. 排版 + 推送**

用户确认后，调用发布脚本：

```bash
echo '<文章markdown内容>' | python3 ~/.claude/skills/publish/scripts/wechat_publish.py \
  --title "<标题>" \
  --cover "<~/.claude/image-cache/封面图路径>" \
  --author "<从.env读取>" \
  --digest "<文章前100字>" \
  --cta "<CTA文案>"
```

脚本会自动：markdown 转 HTML → 上传封面 → 创建草稿

如果推送成功，输出草稿 media_id。
如果失败，显示错误信息并提示排查方向。

**调试模式**: 如果用户还没填 .env 凭证，先用 `--dry-run` 生成 HTML 预览：

```bash
echo '<文章markdown内容>' | python3 ~/.claude/skills/publish/scripts/wechat_publish.py \
  --title "<标题>" \
  --cover "placeholder" \
  --dry-run
```

---

### Step 6: 预览 & 发布

草稿推送成功后，提示用户：

```
草稿已推送到微信公众号后台！

接下来：
1. 打开微信公众平台 → 内容与互动 → 草稿箱
2. 找到刚创建的草稿，预览确认排版
3. 没问题就点发布

草稿 ID: [media_id]
```

---

## Rules

1. **严格按步骤对话**：每一步只输出当前步骤的内容，然后停下来等用户回复。绝对不要在一次回复中同时输出多个步骤的内容（比如核心思想和标题选项不能出现在同一条消息里）
2. 用中文和用户交流，配图 prompt 用英文
3. 保持语气轻松，不要太正式
4. Step 4-6 是可选的，用户只要标题和 prompt 的话 Step 3 就停
5. 推送微信前确保 `~/.claude/skills/publish/.env` 中的凭证已填写
6. 封面图最大 2MB，如果图片太大需提示用户压缩
7. **微信不支持外链**：文章中的 markdown 链接 `[文字](URL)` 在微信里不会渲染成可点击的超链接，只会显示文字部分而丢失 URL。所以推送前必须把所有链接改成**完整 URL 明文显示**，让读者可以复制。例如 `[wechat-mcp](https://github.com/xxx)` 要改成 `wechat-mcp：https://github.com/xxx`
8. **封面图先复制到固定路径**：找到缓存图片后，立刻用 `cp` 复制到 `/tmp/` 下的固定路径（如 `/tmp/publish-cover.png`），再用该路径推送。避免推送过程中缓存被清理导致"封面图不存在"

---

## 已知问题 & 踩坑记录

### 1. SSL 连接问题（api.weixin.qq.com）

**现象**：封面上传成功，但创建草稿时报 `SSLEOFError: UNEXPECTED_EOF_WHILE_READING`

**原因**：本地代理/VPN 干扰了微信 API 的 HTTPS 连接。`get_token` 和 `upload_cover` 用的是 GET/上传，较轻量能通过；`create_draft` 的 POST 请求体较大，更容易被代理截断。

**解决方案**：推送命令前加环境变量绕过代理：
```bash
no_proxy=api.weixin.qq.com https_proxy="" http_proxy="" python3 wechat_publish.py ...
```

### 2. 图片缓存会过期

**现象**：之前上传的图片路径（如 `4.png`）在后续操作中报「封面图不存在」

**原因**：`~/.claude/image-cache/` 里的图片会在会话切换或上下文压缩时被清理。

**解决方案**：
- 找封面图时用 `find ~/.claude/image-cache/ -type f -exec ls -lt {} +` 按时间排序，取最新的
- 如果图片已被清理，让用户重新在对话里贴一次图片

### 3. 有序列表渲染成空行

**现象**：微信预览时 `<ol>` 列表的每个 `<li>` 之间多出空的编号项（如 1-4 变成 1-9）

**原因**：mistune 生成的 HTML 中 `<li>` 标签之间有换行符，微信渲染器把换行当成空列表项

**已修复**：`wechat_publish.py` 中增加了 Step 7 清理列表标签间空白的逻辑（`re.sub` 去除 `</li>` 和 `<li>` 之间的 `\s*`）

### 4. 重新推送前要删旧草稿

**注意**：多次推送同一篇文章会在草稿箱里产生多个副本。重新推送前应先删除旧草稿：
```python
requests.post(f'https://api.weixin.qq.com/cgi-bin/draft/delete?access_token={token}',
    data=json.dumps({'media_id': old_media_id}).encode('utf-8'),
    headers={'Content-Type': 'application/json; charset=utf-8'}, timeout=10)
```
记住每次推送成功后记录 `media_id`，方便后续删除。
