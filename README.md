# 圣杯满溢之夜 · 自动更新源

这个仓库是 Android 客户端「圣杯满溢之夜」的更新源，不是游戏源码。

## 它做什么

- 每天北京时间 01:00（也可在 Actions 页手动点 Run workflow）抓取线上站点
  `https://holygrailwargame.cupnight.workers.dev/`，抓完按文件内容算一个版本号（12 位哈希）
- 版本号变了就打 `bundle.zip` 发 Release，并更新 `dist/manifest.json`
- App 启动后读 `dist/manifest.json`，发现版本不同就下载、校验 sha256、解包替换，下次打开即新版

## 清单格式

```json
{
  "version": "8f04845ff8da",
  "zip": "https://github.com/用户/仓库/releases/download/v<版本>/bundle.zip",
  "sha256": "<zip 的校验值>",
  "note": "圣杯满溢之夜 资源包",
  "updated_at": "..."
}
```

## 抓取为什么需要 seeds.txt

立绘、音效是运行时用模板拼路径的（`assets/portraits/${id}.webp`），普通爬虫看不到，
所以 `tools/mirror_site.py` 用了两份线索：`tools/seeds.txt` 里的历史文件清单，
加上从 `index.html` 反推从者 id 后按命名规则探测。站点结构变化大时更新 seeds.txt 即可。

## 手动跑一次

Actions → 抓取版本并发布资源包 → Run workflow。

## 注意事项

- 仓库必须保持 **public**，否则 jsdelivr / raw.githubusercontent 读不到清单。
- 游戏素材版权归原作者（cupnight / jeonghun9206），本仓库仅作个人备份与更新分发用。
