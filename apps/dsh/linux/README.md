# DSH Desktop · Arch Linux

GTK 4 + WebKitGTK 6.0 原生桌面窗口，支持 Wayland 和 X11。此包延续 `dsh-app-v0.3.30` 的本地 WebView 壳用途，随包携带官方 `@deepseek-ai/dsh@0.1.7-rc.1`，不绑定 Hang DSH Plugins、额外功能插件或 macOS 桌面管理运行时。官方 DSH 自身的内置功能保留。

## 安装

从本 Release 下载 `dsh-desktop-0.3.30-1-x86_64.pkg.tar.zst`，在 Arch Linux 上运行：

```bash
sudo pacman -Syu
sudo pacman -U ./dsh-desktop-0.3.30-1-x86_64.pkg.tar.zst
```

然后从应用菜单打开 **DeepSeek Harness**，或执行 `dsh-desktop`。在官方页面中配置账号与模型。Node.js、GTK、WebKitGTK、Python GObject、npm 和 pnpm 由 pacman 安装；无需全局 npm 安装 DSH，首次打开无需下载 DSH。系统依赖安装需要访问 Arch 软件源。

## 数据与进程

数据：`${XDG_DATA_HOME:-~/.local/share}/dsh-desktop/`，其中 `dsh/` 是独立的 DSH_HOME，`webkit/` 保存 WebKit 会话。日志：`${XDG_STATE_HOME:-~/.local/state}/dsh-desktop/server.log`。网页缓存：`${XDG_CACHE_HOME:-~/.cache}/dsh-desktop/webkit/`。

每次启动使用系统分配的本机端口，通过官方一次性令牌进入页面。外部网页链接交给系统浏览器。关闭窗口会结束本壳持有的服务进程组。不会连接或更改已有 `~/.dsh` 的 profile。桌面包通过 pacman 更新，不提供 macOS 的 DMG 更新器。

## 从源码构建

Release 附带 `PKGBUILD`、`dsh-desktop-source.tar.gz` 和校验文件。将前两者放在同一目录，在 Arch Linux 中执行 `makepkg -si`。构建时通过 npm lockfile 下载官方运行时依赖。发布包针对 x86_64；其他发行版与架构未验收。

CI 在 Arch 容器中通过 makepkg 构建，安装产物后用 Xvfb 运行真实 GTK/WebKit 窗口，检查 DSH 鉴权、页面渲染及进程退出。CI 容器只在这次无凭据的隔离测试中关闭 WebKit 沙箱；正常启动保留默认沙箱。尚需真实桌面验证中文输入法、GPU 渲染及日常长会话。
