# 微信公众号草稿导入

这里保存面向微信公众号重新编排的文章。仓库脚本通过微信公众号官方 API 上传封面和正文图片，并把文章直接写入草稿箱；它不会自动发布或群发。

## 长期排版基准：MiniMax M3

用户明确指定 **《八张 H20-3e 跑 MiniMax-M3：双引擎实测与部署取舍》** 为后续公众号正文排版与封面布局的默认参考。**2026-10-27 起，正文配图采用用户确认的 DeepSeek V4.1 / vLLM 升级实测第三版样式**：细字重、白底、灰绿纯色、简洁技术图表。

参考文件：

- 正文：[MiniMax M3 公众号稿](minimax-m3-h20-benchmark.md)。
- 正文配图：[已确认的第三版图表](assets/deepseek-v41-vllm032-upgrade/v3/)，生成实现为 [generate_dsv41_vllm032_research_assets.py](../../scripts/generate_dsv41_vllm032_research_assets.py)。
- 封面：[M3 品牌配色封面](assets/minimax-m3-h20/brand-cover/)，生成实现为 [generate_minimax_m3_brand_covers.py](../../scripts/generate_minimax_m3_brand_covers.py)。封面以此目录为准。
- 正文 HTML 样式：[publish_wechat.py](../../scripts/publish_wechat.py) 的 `STYLES`。

具体执行规则：

| 部分 | 默认规范 |
| --- | --- |
| 正文 | 16px、1.75 倍行高、左对齐；沿用 `-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif` 字体栈 |
| 标题 | 二级标题默认居中（`--h2-style centered`，20px + 底部 3px 蓝色装饰线，如需旧版蓝色左边线可传 `--h2-style left`）；三级标题沿用现有 18px 样式 |
| 强调 | 参考 M3 的克制加粗方式，突出关键结论和数字，避免大段加粗；留档约 2% 的加粗字符占比是观感参考，不是硬性配额 |
| 图表中文 | Hiragino Sans GB W3（TTC face 0），常规或细字重，标题与数字避免粗重 |
| 图表英文与数字 | Helvetica Neue Light（face 7）用于标题与数值，Regular 用于刻度和说明；不默认使用 Bold 或夸张的增幅大字 |
| 图表布局 | 白底、充分留白、纯色图形、轻量坐标轴和直接数值标注；不加渐变、发光、装饰卡片、说明框或品牌角标；默认 1200×675，检查手机端可读性 |
| 图表颜色 | 默认灰色与低饱和绿色，系列与颜色对应关系用图例说明；按主题调整时保持克制和一致 |
| 统计标注 | 默认不画标准差、置信区间或最小—最大范围等误差线；标清图中统计值，原始轮次和统计口径保留在正文或数据文件中 |
| 比例与刻度 | 柱形图从零开始；配对比较用相同刻度；不同刻度的子图需在轴与图注中明确说明 |
| 封面 | 保留 M3 已确认的简洁布局，主色随模型或公司品牌调整；MiniMax 使用已确认的红/橙色系。正文图表仍保持自己的比较配色 |
| 文章结构 | 模型文章先介绍模型，再说明实测条件、结果与证据，最后给出部署建议；按主题调整篇幅，保留来源及“阅读原文”公开文档链接 |

核对字体时同时检查正文 HTML 和图片生成代码。TTC 文件的 face index 不一定表示预期字重，必须确认实际字体名称与字重。交付前，正文排版与 M3 基准核对，图表与第三版样例核对；同时检查字号、强调密度及手机端布局。接口允许时回读草稿样式。真实监控截图保持原始证据，图片内部的中文不改写；仅修改正文配图时保持封面不变。

## 正文叙述

文章面向技术读者，围绕模型、配置、数据和部署经验展开。不要把任务执行和交付状态写进正文，例如“GPU 已释放”“不因补齐文章继续占卡”“按现有结果收尾”“接下来补测”。测试范围、失败率和缺失数据仍需如实说明，集中放在方法或结果中，用具体技术条件表达；减少重复的自我辩解、免责声明和“不能写成”“不代表全部通过”等编辑口吻。

## 首次配置

在公众号后台获取 AppID 和 AppSecret，并确认调用机器的出口 IP 已加入公众号 IP 白名单。凭据只保存在本地忽略目录中：

```bash
mkdir -p .deploy-secrets
$EDITOR .deploy-secrets/wechat.env
```

文件内容：

```dotenv
WECHAT_APP_ID=<公众号 AppID>
WECHAT_APP_SECRET=<公众号 AppSecret>
# 可选的默认“阅读原文”地址；也可以在 make 命令中逐篇覆盖
WECHAT_SOURCE_URL=https://aik8s.run/path/to/article/
```

不要把真实 AppSecret 提交到 Git，也不要粘贴到聊天记录中。

公众号图文作者在发布脚本中固定为 `runzhliu`，不再从环境变量覆盖，避免不同机器或旧配置
把作者写回公众号名称。

## 本地预览

```bash
make wechat-preview
open .wechat-output/deepseek-v4-flash-h20.html
```

也可以启动 Doocs Markdown Editor 做人工排版检查：

```bash
make wechat-editor
```

## 写入草稿箱

先准备与文章匹配的封面，再显式传入文章、封面和“阅读原文”地址：

```bash
make wechat-draft \
  WECHAT_ARTICLE=articles/wechat/gpu-notebook-storage.md \
  WECHAT_COVER=articles/wechat/assets/gpu-notebook-storage-cover.png \
  WECHAT_SOURCE_URL=https://aik8s.run/ai-k8s/practices/gpu-notebook-platform-evolution/
```

命令依次完成：

1. 将 Markdown 转换成带内联样式的微信正文 HTML（默认居中二级标题 `--h2-style centered`）；
2. 上传正文中的本地或远程图片；
3. 上传指定封面为永久素材，并自动计算 `pic_crop_235_1`（整图）与 `pic_crop_1_1`（贴最左侧 `0_0_0.425556_1`，保留左侧主标题区）；
4. 调用草稿接口创建/更新一篇图文草稿，默认开启留言（`need_open_comment=1`、`only_fans_can_comment=0`）。

> **微信 OpenAPI 能力边界与后台发布前检查清单**：腾讯官方 `draft/add` / `draft/update` 接口目前**未开放**「原创声明、赞赏、创作来源、广告/平台推荐」写入字段，每次草稿导入后需在微信公众号网页后台勾选确认：
> - **原创**：文字原创 · 作者 `AIK8S` · 开启快捷转载
> - **赞赏**：账户 `AIK8S`
> - **留言**：API 已自动开启（`need_open_comment=1`，后台显示“留言由作者精选公开”）
> - **创作来源**：个人观点，仅供参考
> - **平台推荐 / 广告**：按账号默认策略保持开启

`wechat-draft` 不会自动重新生成封面，避免用默认参数覆盖已经设计好的文章头图。需要生成默认封面时单独执行 `make wechat-cover`，自定义封面则直接运行 `scripts/generate_wechat_cover.py` 并传入标题参数。

## 双封面规范

每篇微信公众号文章应同时准备两个独立排版的封面：

- 横向主封面：`900×383`，文件名建议为 `<slug>-cover.png`，通过 `WECHAT_COVER` 上传到图文草稿；
- 方形分享封面：`900×900`，文件名建议为 `<slug>-cover-square.png`，用于方形分享位、头像流或后续渠道复用。

两个版本应使用相同的主张、配色和视觉母题，但要分别安排文字和主体安全区；不得把横版简单拉伸或盲裁成方形。生成后分别检查尺寸、文件大小、手机端字号、文字重叠和数据准确性。草稿 API 当前只接收一个主封面，方形版本作为同篇文章的配套素材保存。

参考资料统一使用“标题：明文 URL”，不强求正文超链接。例如：

```text
SGLang Cookbook：https://docs.sglang.io/
```

这样即使微信草稿 API 清洗正文外链，读者仍能看到和复制完整地址。“阅读原文”继续指向公开版页面。

```bash
.venv/wechat/bin/python scripts/publish_wechat.py inspect \
  --media-id <draft-media-id> \
  --env-file .deploy-secrets/wechat.env
```

如果回读结果为 `anchors: 0`，说明该账号或当前草稿接口清洗掉了正文外链；明文 URL 和“阅读原文”的公开落地页仍应保留。

成功后终端会输出草稿的 `media_id`。如遇 `invalid ip`，检查公众号 IP 白名单；如遇接口权限错误，检查公众号类型、认证状态和接口权限。

可以用变量覆盖默认文章或封面：

```bash
make wechat-draft \
  WECHAT_ARTICLE=articles/wechat/another-article.md \
  WECHAT_COVER=articles/wechat/assets/another-cover.png \
  WECHAT_SOURCE_URL=https://aik8s.run/path/to/article/
```
