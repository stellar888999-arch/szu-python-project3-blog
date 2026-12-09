# 小项目 3：Django 受保护博客系统（19-1 & 19-5）

基于 Django 5.2 实现的多用户博客应用，完成《Python Crash Course》练习 19-1（Blog）与 19-5（Protected Blog）：公开按时间顺序浏览全部文章、Django Admin 后台建稿管理、用户注册/登录/登出、前台发帖与编辑表单，以及表单处理前的作者所有权校验（HTTP 403 拦截）。

实验报告位于 [output/pdf/project3-report.pdf](output/pdf/project3-report.pdf)，LaTeX 源码见 [report/main.tex](report/main.tex)。

## 下载后运行

在已安装 Python 3.11 或更新版本的电脑上，从 GitHub 下载 ZIP 后解压，在项目根目录运行以下命令。Django 及其依赖已随项目提供。

```powershell
python run_local.py
```

打开 [本地博客](http://127.0.0.1:8000/)。脚本在 `.venv/` 创建独立的 Python 环境，从 `vendor/wheels/` 安装依赖，再迁移 `.venv/demo.sqlite3` 并载入演示数据。退出服务请按 `Ctrl+C`。

## 环境与复现

实测环境为 Windows 11（x64）、Python 3.12.10、Django 5.2.20（LTS）与内置 SQLite。依赖清单见 [requirements.txt](requirements.txt)，页面样式随项目提供。

`Blog/settings.py` 支持通过环境变量 `DJANGO_SECRET_KEY`、`DJANGO_DEBUG`、`DJANGO_ALLOWED_HOSTS`、`DJANGO_DB_PATH` 覆盖本地开发配置。

- `migrate` 在本地按迁移记录（`blogs/migrations/0001_initial.py`、`0002_blogpost_owner.py`）创建表结构。仓库通过 `.gitignore` 排除本地 `db.sqlite3`；若需在不改动本地 `db.sqlite3` 的前提下单独验证，可先设置环境变量 `$env:DJANGO_DB_PATH="$env:TEMP\blog_verify.sqlite3"` 再执行迁移或造数。
- `seed_demo` 是幂等初始化命令，**仅用于本地演示**，会创建 3 个演示账号与 4 篇按时间递增的短博文（重复执行返回 `0 newly created`）：
  - 超级用户：`admin` / `AdminPass2026!`（用于本地登录 `/admin/`）
  - 普通作者：`alice` / `AlicePass2026!`、`bob` / `BobPass2026!`
- `python run_local.py test -v 2` 在独立内存测试库上运行全部 **23 项自动化测试**（涵盖模型、公开浏览与排序、注册/登录/POST 登出、表单去空白校验、XSS 转义、伪造 `owner` 防护、跨用户 GET/POST 403 拦截、后台创建两篇短文与 `active staff` 门禁，以及 3 项 19-1 旧数据迁移回归测试）。

### 按题面 19-1 / 19-5 手动建立管理员与博文

```powershell
python run_local.py migrate
python run_local.py createsuperuser
python run_local.py runserver
```

手动流程使用项目根目录的 `db.sqlite3`，与自动演示库分开。

1. 访问 `http://127.0.0.1:8000/admin/`，用刚创建的超级用户登录并在 `Blogs -> Blog posts -> Add blog post` 手动创建至少两篇短博文。
2. 访问 `http://127.0.0.1:8000/` 匿名确认全部文章公开按时间顺序展示（支持 `Newest First` / `Oldest First` 切换）。
3. 通过 `/accounts/register/` 注册普通用户并登录后，访问 `/new_post/` 发帖、`/edit_post/<id>/` 编辑本人文章，并测试直接访问他人文章编辑路由触发 HTTP 403 拦截。

### 实验报告编译

报告源码使用 `xeCJK` 排版，优先加载 `Noto Serif CJK SC` 字体，系统未安装时自动回退至 Windows 宋体 `SimSun`（见 `report/main.tex` 第 4–5 行）。以下两种方式均从项目根目录 `Blog/` 执行，且会自动创建输出目录（干净检出不包含被 `.gitignore` 忽略的 `report/build/`）：

**方式 1：使用 XeLaTeX（需编译两遍以稳定交叉引用）**

```powershell
Push-Location report
xelatex -interaction=nonstopmode main.tex
xelatex -interaction=nonstopmode main.tex
Pop-Location
New-Item -ItemType Directory -Force output\pdf | Out-Null
Copy-Item report\main.pdf output\pdf\project3-report.pdf -Force
```

**方式 2：使用 Tectonic**

```powershell
Push-Location report
New-Item -ItemType Directory -Force build | Out-Null
tectonic -X compile main.tex --outdir build
Pop-Location
New-Item -ItemType Directory -Force output\pdf | Out-Null
Copy-Item report\build\main.pdf output\pdf\project3-report.pdf -Force
```

## 项目结构

| 文件 / 目录 | 说明 |
| --- | --- |
| `run_local.py`, `vendor/wheels/` | 离线启动脚本与 Django 5.2.20、asgiref 3.13.0、sqlparse 0.6.1、tzdata 2026.6 的原始安装包，许可证随包提供 |
| `manage.py` | Django 命令行入口 |
| `Blog/settings.py`, `Blog/urls.py` | 项目配置（支持环境变量覆盖密钥/调试/主机/数据库路径、时区 `Asia/Shanghai`、认证跳转）与根路由 |
| `blogs/models.py` | `BlogPost` 模型（`title`, `text`, `date_added`, `date_updated`, `owner`） |
| `blogs/admin.py` | `BlogPostAdmin` 注册（列表展示、按作者/日期筛选、检索与默认作者预填） |
| `blogs/forms.py` | `BlogPostForm`（标题/正文非空及去首尾空白校验，字段白名单不含 `owner`） |
| `blogs/views.py`, `blogs/urls.py` | 首页时间排序（`select_related('owner')`）、详情页、发帖页与带前置 403 所有权校验的编辑页 |
| `blogs/migrations/` | 增量迁移：`0001_initial.py` 建表；`0002_blogpost_owner.py` 通过 `AddField(null=True)` → `RunPython` 确定性回填旧稿作者 → `AlterField(null=False)` 安全升级 |
| `blogs/management/commands/seed_demo.py` | 本地演示数据幂等初始化命令 |
| `blogs/tests.py`, `accounts/tests.py` | 23 项自动化功能、权限与旧稿迁移回归测试 |
| `accounts/` | 用户注册视图（`UserCreationForm` + 自动登录）与认证路由/模板 |
| `templates/`, `blogs/templates/`, `blogs/static/` | 公共基础模板、`403.html`、各业务模板与离线可用样式表 `style.css` |
| `docs/screenshots/` | 本地与临时库实测浏览器截图（7 张） |
| `report/main.tex`, `output/pdf/project3-report.pdf` | 深圳大学实验报告 LaTeX 源码与编译 PDF（正文 ≤ 5 页） |

## 路由与访问控制矩阵

| 路由 | 视图 | 匿名访客 | 非作者已登录用户 | 文章作者 |
| --- | --- | --- | --- | --- |
| `/`（支持 `?order=desc\|asc`） | `blogs:index` | 200 公开浏览 | 200 公开浏览（他人文章只读） | 200 公开浏览 + 显示编辑入口 |
| `/posts/<id>/` | `blogs:post_detail` | 200 公开阅读 | 200 只读 | 200 阅读 + 显示编辑入口 |
| `/new_post/` | `blogs:new_post` | 302 跳转登录页 | 200 表单 / POST 绑定当前用户 | 200 表单 / POST 绑定当前用户 |
| `/edit_post/<id>/` | `blogs:edit_post` | 302 跳转登录页 | **403 拦截（表单处理前拒绝 GET/POST）** | 200 预填表单 / POST 保存更新 |
| `/accounts/register/`, `login/`, `logout/` | `accounts:*` | 注册 / 登录 | 已登录访问注册跳回首页；POST 登出 | 同左 |
| `/admin/` | Django Admin 后台入口 | 302 跳转后台登录 | 普通用户与未激活员工（`!is_active`）302 跳转后台登录；已激活 `is_staff`（即使无模型权限）返回 **200** 进入后台首页 | 已激活且 `is_staff=True` 的员工或超级用户返回 200（超级用户同样需满足 `is_active` 与 `is_staff` 入口条件） |
| `/admin/blogs/blogpost/` | `BlogPostAdmin` 模型管理页 | 302 跳转后台登录 | 普通用户与未激活员工 302 跳转登录；无 `view`/`change` 权限的已激活 `is_staff` 列表返 **403** | 已激活 `is_staff` 具 `view_blogpost` 或 `change_blogpost` 权限可查看列表（200），新增/修改/删除分别校验对应 `add`/`change`/`delete` 权限；已激活且 `is_staff=True` 的超级用户具备全部模型权限 |

## 运行界面截图

| 匿名公开首页（按时间顺序展示全部文章） | 已登录用户 `@alice` 首页（仅本人文章可编辑） |
| :---: | :---: |
| ![Public home page](docs/screenshots/01_home_public.png) | ![Logged-in home page](docs/screenshots/02_home_alice.png) |

| Django Admin 后台新增两篇短文后的成功提示与列表（临时库实测） | 前台 `/new_post/` 发帖并 `/edit_post/` 编辑保存结果（临时库实测） |
| :---: | :---: |
| ![Admin created two short posts](docs/screenshots/06_admin_created_success.png) | ![Front-end create and edit saved](docs/screenshots/07_frontend_create_edit_saved.png) |

| `@alice` 编辑本人文章（预填表单） | `@alice` 越权访问 `@bob` 文章编辑页（HTTP 403 拦截） |
| :---: | :---: |
| ![Edit own post](docs/screenshots/03_edit_own_post.png) | ![403 Forbidden](docs/screenshots/04_forbidden_403.png) |
