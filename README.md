# ch1y1z1 LiveContainer Source

个人自研 iOS 应用的 **LiveContainer / SideStore / AltStore** 聚合软件源，由 GitHub Actions 自动从各应用仓库的 GitHub Releases 聚合 `.ipa` 资产并发布到 GitHub Pages。

## 订阅地址

- **Source JSON**：`https://ch1y1z1.github.io/livecontainer-source/apps.json`
- **引导页**：`https://ch1y1z1.github.io/livecontainer-source/`
- **一键添加到 LiveContainer**：`livecontainer://source?url=https://ch1y1z1.github.io/livecontainer-source/apps.json`

## 如何在 LiveContainer 中更新软件

1. 打开 **LiveContainer → Sources**，下拉或点击右上角刷新按钮；
2. 展开 **ch1y1z1 Apps**，确认卡片已显示最新 `version (buildNumber)`；
3. 点击 **Install**，在系统弹窗中选择 **Replace（覆盖安装）** 对应已安装条目；
4. LiveContainer 会自动下载最新 `.ipa`、重新签名，并通过 `LCAppModel.copy` 完整保留容器内数据目录与隔离 Keychain 凭据。

## 同步触发机制

- **定时同步（免密钥）**：每 6 小时自动扫描 [`sources.config.json`](sources.config.json) 中各仓库的 GitHub Releases。
- **手动触发**：在 GitHub Actions 中点击 **Update Source & Deploy Pages → Run workflow** 即可立即刷新。
- **发版秒级推送（可选）**：在应用仓库（如 `ch1y1z1/luci-shell`）的 Secrets 中配置 `SOURCE_REPO_DISPATCH_TOKEN`（仅授予本仓库 `Contents: Write` 权限的 Fine-grained PAT），发版完成后会立刻发送 `repository_dispatch` 触发刷新。

## 纳入更多自研 iOS 应用

在 [`sources.config.json`](sources.config.json) 的 `apps` 数组中追加一条配置即可：

```json
{
  "repo": "ch1y1z1/<your-ios-app>",
  "name": "App Name",
  "bundleIdentifier": "dev.ch1y1z1.yourapp",
  "developerName": "ch1y1z1",
  "subtitle": "一句话介绍",
  "iconURL": "https://raw.githubusercontent.com/ch1y1z1/<your-ios-app>/main/icon.png",
  "tintColor": "#1A56DB",
  "ipaAssetPattern": "\\.ipa$",
  "minOSVersion": "17.0"
}
```
