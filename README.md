# 圣杯满溢之夜 · 更新源

一个纯更新源仓库：每天自动抓线上最新版本，打成资源包发 Release，并更新 `dist/manifest.json`。
App 启动时读清单，版本更高就自动热更新，不需要重装。

## 这个仓库为什么必须是公开的

App 是通过 jsdelivr / raw.githubusercontent 读清单和下载资源包的，这两个通道只能访问**公开**仓库。
私有仓库的资源包 App 没有凭证，读不到，自动更新就无从谈起。

所以这里只放「抓取脚本 + 工作流 + 版本号」，**不放 APK 源码、不放签名密钥**。
APK 我在本地打，密钥不外泄。

## 部署

1. GitHub 新建仓库，名字随意（如 `holygrail-fight`），**Public**
2. 把这个文件夹里的全部内容拖进仓库首页的 `uploading an existing file`，Commit
   - 提交后 Actions 会自动跑第一次（工作流监听了 push）
   - 如果没触发，去 Actions → `抓取版本并发布资源包` → Run workflow
3. 等 5–10 分钟，Releases 里出现 `bundle.zip` 和 `manifest.json` 就好了
4. 把 `用户名/仓库名` 发我，我写进安装包

## 目录

```
.github/workflows/feed.yml   每日抓取 + 发布
tools/mirror_site.py         整站抓取
tools/make_dist.py           打 zip + 生成 manifest.json
dist/version.txt             当前内容版本（哈希）
```

`dist/bundle/`（约 200MB 原始资源）和 `dist/bundle.zip` 已在 .gitignore 里，不进仓库，只作为 Release 附件。
