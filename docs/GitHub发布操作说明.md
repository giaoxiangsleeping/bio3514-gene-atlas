# 发布到 GitHub：Windows 操作步骤

项目使用 Git 命令和 GitHub 网页完成发布，不要求安装 GitHub CLI。以下步骤假定项目尚未初始化 Git 仓库；如果 `git status` 显示已经在一个现有仓库中，请先确认仓库范围，再决定如何操作。

## 1. 在 GitHub 创建空仓库

1. 登录 GitHub，点击右上角 `+` → `New repository`。
2. 仓库名称可填写 `bio3514-gene-atlas`，也可以自行命名。
3. 选择 `Private` 或 `Public`。私人仓库不会让老师自动获得访问权限，需要单独邀请；公开前请核对 `data/README.md` 中尚需确认的数据条款以及课程要求。
4. 不勾选添加 README，不添加 `.gitignore` 或许可证。项目里已经有 README 和 `.gitignore`；空仓库可避免首次推送产生冲突。
5. 点击 `Create repository`。在随后页面选择 HTTPS，复制仓库地址，格式为 `https://github.com/你的用户名/仓库名.git`。

## 2. 初始化并检查文件

打开 PowerShell，进入项目目录，然后执行：

```powershell
cd "F:\study\课内\数据库\lab\bio3514-app"
git init -b main
git status --short
git check-ignore -v .env .backups/ frontend/node_modules/ .venv/
```

`git check-ignore` 应显示上述本机配置、备份和依赖目录被忽略。如果没有，请停止并检查 `.gitignore`。不要用 `git add -f` 强制添加这些文件。前端源码、数据库脚本、文档、依赖清单和 `data` 下的两个 `.json.gz` 快照需要包含在仓库中。

设置此仓库的提交者信息，将示例改为你希望公开显示的名称和邮箱。这里仅影响当前仓库；若不想公开个人邮箱，可使用 GitHub 设置中提供的 `noreply` 邮箱。

```powershell
git config --local user.name "高翔"
git config --local user.email "替换为你的GitHub邮箱或noreply邮箱"
git add .
git status --short
git diff --cached --name-only
```

检查待提交列表：应包含 `README.md`、`data/snapshot.json.gz`、`data/snapshot_audited.json.gz` 等项目文件；不应出现 `.env`、`.backups/`、`.venv/`、`node_modules/` 和日志。确认无误后提交：

```powershell
git commit -m "Initial course project"
```

## 3. 连接并推送

将下面的地址完整替换为第 1 步复制的实际 HTTPS 仓库地址：

```powershell
git remote add origin https://github.com/你的用户名/仓库名.git
git remote -v
git push -u origin main
```

首次推送可能弹出 Git Credential Manager 登录窗口，按提示通过浏览器登录 GitHub；若系统直接要求 HTTPS 密码，则使用 GitHub 个人访问令牌，不是 GitHub 登录密码。不要把令牌放进命令、仓库 URL、截图或聊天消息。

推送完成后刷新 GitHub 仓库页面，检查 README、源码、`data` 中的两个快照和文档均可看到，且 `.env` 和本机备份没有出现。项目报告中填写仓库网页地址，如 `https://github.com/你的用户名/仓库名`。

## 4. 之后更新

在项目目录修改文件后，可执行：

```powershell
git status --short
git add .
git diff --cached --name-only
git commit -m "Update project"
git push
```

若提示没有变更则无需提交。若首次提交提示身份未设置，检查第 2 步的 `user.name` 和 `user.email`。如果推送失败，保留错误信息并检查仓库地址、登录账户与权限；不要用强制推送覆盖远程内容。

参考：[GitHub 官方说明：上传本地代码](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)、[GitHub 身份验证说明](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/about-authentication-to-github)。
