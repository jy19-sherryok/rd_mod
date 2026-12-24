# 压缩分发与一键启动

支持 Windows 10/11 x64（Intel/AMD）。完整解压 `modern data` 后双击 `Brainstorm.cmd`。启动器优先使用 `runtime/python/python.exe`，通过系统自带的 Windows PowerShell 重启本地服务并弹出地址框。点击“复制地址”，在浏览器中粘贴打开。关闭弹窗后服务仍会运行。

必须保留`runtime/`、`references/retail.json`、`data/`与`brainstorm/`。不要在ZIP预览窗口内直接运行，先解压至有写权限的文件夹。服务日志、端口记录、历史保存都在本副本`.local/`内。

每次双击都会停止该目录的旧服务。请先保存编辑，重启后用新地址打开页面。其他目录的副本独立运行，首选端口被占用时自动换端口。`--no-browser` 静默复用已启动的服务，配合 `--restart` 可静默重启。

0.54.2 使用 `data/brainstorm_0542.json`。升级请另解压到新目录，先保留原有草案。独立版的机制刷新读取随包参考快照；开发目录存在对应来源时仍可刷新项目参考。数据编辑、Compare、矩阵验算、保存和备份均可离线使用。生成全新名录、重取游戏原版参考等开发脚本仍需要项目环境，普通使用不调用它们。

## 制作干净的发送包

```powershell
python -B "modern data/tools/package_brainstorm.py"
```

输出 `.local/distribution/modern-data-brainstorm-windows-x64.zip`。追加 `--dist` 同时写入项目 `dist/Brainstorm0542.zip` 和 SHA-256 文件。仅包含当前草案、编辑器、参考、运行时、说明和检查记录。排除开发工具、原构建器输入、历史日志与缓存。

运行时采用[Python官方Windows嵌入式分发](https://www.python.org/downloads/release/python-31316/)，随包保留许可证。运行时和生成ZIP不加入Git。开发者从Git重新准备分发时先运行`tools/prepare_runtime.py`；该脚本下载固定官方包并核验发布页SHA256，不是接收方的启动步骤。

## 已验证

真实生成ZIP后解压至中文和空格目录，移除系统Python路径并设置无效PYTHONHOME/PYTHONPATH，使用随包CMD/嵌入式Python启动。在没有development或游戏目录的环境中检查 1,227 项载入、验算、参考刷新、保存与重复启动，验证端口占用时自动回退；原草案保持不变。

测试记录：[PORTABLE_VALIDATION.json](PORTABLE_VALIDATION.json)。命令：`python -B "modern data/tools/test_portable.py"`。这是解压副本的离线测试，不是另一台物理电脑上的观察。
