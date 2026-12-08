# 小项目 3：Django 受保护博客系统（19-1 & 19-5）

基于 Django 5.2 实现的多用户博客应用，完成《Python Crash Course》练习 19-1（Blog）与 19-5（Protected Blog）的全部功能：公开按时间顺序浏览全部文章、Django Admin 后台管理、用户注册/登录/登出、发帖与编辑表单，以及表单处理前的作者所有权校验（HTTP 403 拦截）。

实验报告位于 [output/pdf/project3-report.pdf](output/pdf/project3-report.pdf)，LaTeX 源码见 [report/main.tex](report/main.tex)。

## 环境与依赖

实测运行环境为 Windows 11 (x64)、Python 3.12.10、Django 5.2.20（LTS）与内置 SQLite3 数据库，无需额外外部数据库或第三方前端 CDN。依赖清单见 [requirements.txt](requirements.txt)。

## 快速运行与复现

在项目根目录 `Blog/` 下依次执行：

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py test -v 2
python manage.py runserver
```

- `python manage.py migrate` 按迁移记录（`blogs/migrations/0001_initial.py`、`0002_blogpost_owner.py`）在本地生成 `db.sqlite3`。仓库不提交本地 `db.sqlite3`，以保证每次克隆都能从零复现。
- `python manage.py seed_demo` 是幂等初始化命令，仅用于本地演示，会创建 3 个测试账号与 4 篇按时间递增的短博文：
  - 管理员：`admin` / `AdminPass2026!`（可登录 `/admin/` 管理文章与用户）
  - 普通作者：`alice` / `AlicePass2026!`、`bob` / `BobPass2026!`
- 也可以不运行 `seed_demo`，直接执行标准流程 `python manage.py createsuperuser` 并在 `/admin/` 或 `/accounts/register/` 手动创建账号和博文。
- `python manage.py test -v 2` 运行全部 19 项自动化测试（覆盖模型、公开浏览与排序、注册/登录/登出、表单校验、XSS 自动转义、跨用户 GET/POST 403 拦截及 Admin 后台发帖）。

## 项目结构

| 文件 / 目录 | 说明 |
| --- | --- |
| `manage.py` | Django 命令行入口 |
| `Blog/settings.py`, `Blog/urls.py` | 项目配置（环境变量读取密钥、时区 `Asia/Shanghai`、认证跳转）与根路由 |
| `blogs/models.py` | `BlogPost` 模型（`title`, `text`, `date_added`, `date_updated`, `owner`） |
| `blogs/admin.py` | `BlogPostAdmin` 注册（列表展示、按作者/日期筛选、检索与默认作者预填） |
| `blogs/forms.py` | `BlogPostForm`（标题/正文非空及去首尾空白校验） |
| `blogs/views.py`, `blogs/urls.py` | 首页时间排序、详情页、发帖页与带前置所有权校验的编辑页 |
| `blogs/migrations/` | 增量数据库迁移（`0001_initial.py` 建表，`0002_blogpost_owner.py` 关联作者） |
| `blogs/management/commands/seed_demo.py` | 本地演示数据幂等初始化命令 |
| `blogs/tests.py`, `accounts/tests.py` | 19 项自动化功能与访问控制测试 |
| `accounts/` | 用户注册视图（`UserCreationForm` + 自动登录）与认证路由/模板 |
| `templates/`, `blogs/templates/`, `blogs/static/` | 公共基础模板、`403.html`、各业务模板与离线可用样式表 `style.css` |
| `docs/screenshots/` | 本地运行实测界面截图 |
| `report/main.tex`, `output/pdf/project3-report.pdf` | 深圳大学实验报告 LaTeX 源码与编译 PDF |

## 路由与访问控制矩阵

| 路由 | 视图 | 匿名访客 | 非作者已登录用户 | 文章作者 |
| --- | --- | --- | --- | --- |
| `/`（支持 `?order=desc\|asc`） | `blogs:index` | 200 公开浏览 | 200 公开浏览（仅本人文章显示编辑入口） | 200 公开浏览 + 显示编辑入口 |
| `/posts/<id>/` | `blogs:post_detail` | 200 公开阅读 | 200 只读 | 200 阅读 + 显示编辑入口 |
| `/new_post/` | `blogs:new_post` | 302 跳转登录页 | 200 表单 / POST 绑定当前用户 | 200 表单 / POST 绑定当前用户 |
| `/edit_post/<id>/` | `blogs:edit_post` | 302 跳转登录页 | **403 拦截（表单处理前拒绝 GET/POST）** | 200 预填表单 / POST 保存更新 |
| `/accounts/register/`, `login/`, `logout/` | `accounts:*` | 注册 / 登录 | 已登录访问注册跳回首页；POST 登出 | 同左 |
| `/admin/` | Django Admin | 跳转后台登录 | 拒绝进入后台 | 仅 `is_staff`/`is_superuser` 可进入 |

## 运行界面截图

| 匿名公开首页（按时间顺序展示全部文章） | 已登录用户 `@alice` 首页（仅本人文章可编辑） |
| :---: | :---: |
| ![Public home page](docs/screenshots/01_home_public.png) | ![Logged-in home page](docs/screenshots/02_home_alice.png) |

| `@alice` 编辑本人文章（表单预填） | `@alice` 越权访问 `@bob` 文章编辑页（HTTP 403 拦截） |
| :---: | :---: |
| ![Edit own post](docs/screenshots/03_edit_own_post.png) | ![403 Forbidden](docs/screenshots/04_forbidden_403.png) |

Django Admin 后台文章列表（超级用户 `admin` 登录）：

![Django Admin BlogPost changelist](docs/screenshots/05_admin_posts.png)
