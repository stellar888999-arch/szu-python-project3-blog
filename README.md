# 小项目三 · Django 博客

练习 19-1 和 19-5。首页公开列出所有文章，默认从早到晚。注册后可以发帖，登录后只能在前台编辑自己的文章。

[实验报告 PDF](output/pdf/project3-report.pdf) · [LaTeX 源文件](report/main.tex) · [Django 测试输出](docs/verification/django-tests.txt) · [浏览器记录](docs/verification/browser.json)

## 本地运行

将仓库解压到可写目录，在含 `manage.py` 的项目根目录打开终端。推荐 Windows 11 x64 和 Python 3.12，启动脚本要求 Python 3.11 或更高版本。

```powershell
python run_local.py
```

打开 [首页](http://127.0.0.1:8000/)，用 Ctrl+C 停止。若 8000 已占用，可先关闭之前启动的博客服务，或使用下面的手动流程指定其他端口。

启动器先检查项目虚拟环境和当前 Python。已有可用的 Django 5.2.20 时直接复用。否则会通过标准库 venv 建立 `.venv/`，用 pip 的 `--no-index` 从 [vendor/wheels](vendor/wheels/) 安装 [requirements.txt](requirements.txt) 中的依赖。需要带 venv 和 ensurepip 的完整 Python 发行版。项目运行所需的样式、数据库迁移、演示数据和 4 个 wheel 已随仓提供，无需另行下载。浏览器自动化与 LaTeX 只用于重新生成证据和报告。

无参数启动使用独立的 `.demo/demo.sqlite3`。第一次运行自动迁移并创建下列账号和 4 篇样文。只在用户表和文章表都为空时初始化，重启会保留已编辑的标题。

| 本地演示账号 | 密码 | 操作 |
| --- | --- | --- |
| admin | `AdminPass2026!` | 登录 [Django Admin](http://127.0.0.1:8000/admin/)，查看或新增文章 |
| alice | `AlicePass2026!` | 登录后编辑第 3 篇，或发布新文章 |
| bob | `BobPass2026!` | 阅读 Alice 的文章，访问 `/edit_post/3/` 应收到 403 |

这些公开口令仅供本机演示。默认使用回环地址、开发密钥与调试模式。已有旧版演示库 `.venv/demo.sqlite3` 时不会自动覆盖或搬迁旧数据。

## 从空库重现报告

以下命令适用于 PowerShell。带参数的启动器把参数交给 Django 管理命令，使用 `DJANGO_DB_PATH` 指向的数据库，未指定时为根目录的 `db.sqlite3`。测试单独使用内存数据库。

```powershell
$env:DJANGO_DB_PATH = [IO.Path]::GetTempFileName()
python run_local.py migrate
python run_local.py createsuperuser
python run_local.py check
python run_local.py makemigrations --check --dry-run
python run_local.py test -v 2
python run_local.py test blogs.edit_experiment blogs.query_experiment
python run_local.py runserver 127.0.0.1:8000
```

1. 建立超级用户 `editor`，自行设置密码。服务启动后登录 `/admin/`，在 **Blog posts → Add** 依次发布 *Morning at the library* 和 *Afternoon by the lake*。默认作者为当前管理员。
2. 退出后台，在首页检查两篇文章从早到晚显示。切换 **Newest First** 可反向排列。点击标题打开公开详情。
3. 在 `/accounts/register/` 注册 `alice`，自动登录后打开 `/new_post/`。标题填 *Evening on campus*，正文填 *The east gate was quiet.*。发布后点击 **Edit Post**，修改为 *Evening at the east gate* 和 *The east gate was quiet after the rain.*，保存并从匿名窗口读取。
4. 退出后注册 `bob`，直接访问 `/edit_post/3/`。应看到 403 和只读入口。自动化测试还检查非作者提交有效内容时，表单构造次数为零、文章未变。
5. 结束实验后关闭此 PowerShell 会话，或运行 `Remove-Item Env:DJANGO_DB_PATH` 清除本会话的临时库设置。数据库文件不会随该命令删除。

## 代码结构

| 路径 | 职责 |
| --- | --- |
| `Blog/settings.py`、`Blog/urls.py` | SQLite、上海时区、会话、CSRF、中间件和路由。可覆盖 DJANGO_SECRET_KEY、DJANGO_DEBUG、DJANGO_ALLOWED_HOSTS、DJANGO_DB_PATH |
| `accounts/` | 注册并登录、登录回跳、POST 退出及账号测试 |
| `blogs/models.py`、`blogs/migrations/` | BlogPost 字段与用户外键。0002 先允许空作者，回填旧稿后再设为非空 |
| `blogs/admin.py` | 后台列表、筛选、搜索和作者预选 |
| `blogs/views.py`、`blogs/urls.py` | 首页、详情、新建、编辑。前台只允许作者进入编辑表单 |
| `blogs/forms.py` | 新建和编辑共用字段白名单，仅标题和正文，去首尾空白并校验 |
| `templates/`、`blogs/templates/`、`blogs/static/` | 导航、403 页面、文章和表单模板、本地 CSS |
| `blogs/management/commands/seed_demo.py` | 事务内初始化空库，避免重启时重复生成演示文章 |
| `blogs/tests.py`、`blogs/test_regressions.py`、`accounts/tests.py` | 33 项 Django 测试，包括权限顺序、数据迁移和边界输入 |
| `run_local.py`、`vendor/wheels/` | 运行环境选择、离线依赖、独立演示库与本地服务 |
| `scripts/browser_review.py`、`docs/` | 可选浏览器验证、截图与实测输出 |
| `report/`、`output/pdf/` | 课程模板改写的 LaTeX 源文件和最终报告 |

## 路由与权限

| 地址 | 访客 | 已登录非作者 | 作者 |
| --- | --- | --- | --- |
| `/`、`/posts/<id>/` | 公开，200 | 公开，200 | 200，显示编辑入口 |
| `/new_post/` | 302 到登录页 | 可以发帖 | 可以发帖 |
| `/edit_post/<id>/` | 302 到登录页 | GET 和 POST 均为 403 | GET 预填，合法 POST 更新后 302 回首页 |

前台编辑按登录、查文章、核对作者、构造表单的顺序执行。已登录用户访问不存在的文章返回 404。前台的超级用户也受作者检查约束。后台入口要求活跃员工身份，文章列表还需查看或修改权限，增改删由 Django Admin 分项鉴权。首页支持 `?order=asc` 和 `?order=desc`，非法值回退到升序，同时发布按主键排序。

## 验证与报告

正文第 2 至 3 页展示 19-1 的后台建稿、排序和表单操作，第 3 至 4 页展示 19-5 的作者核验与匿名回读，第 5 页分析权限判定、演示数据和 SQL 查询。另有两项[独立对照实验](docs/verification/experiments.txt)，运行 `python run_local.py test blogs.edit_experiment blogs.query_experiment`。前者记录四次编辑请求的作者检查、表单构造和数据库更新次数，后者对比两种读取作者的方式，并校验页面内容一致。

实测 Windows 11 x64、Python 3.12.10、Django 5.2.20、SQLite 3.49.1。检查没有发现系统问题或未生成的迁移。33 项测试全部通过。浏览器在新库完成两次后台建稿、注册、发布、编辑、匿名查看和非作者 GET/POST 拒绝，并以 375 像素宽度检查四个页面。

已有 Playwright 和 Chromium 的机器可选运行以下命令。脚本使用临时 SQLite 文件、随机端口和独立浏览器会话，会更新 `docs/screenshots/` 和 `docs/verification/browser.json`。若使用已有 Chromium，可先设置环境变量 `BLOG_CHROMIUM` 为浏览器可执行文件路径。本次使用 Playwright 1.65.3 与 Chromium 148.0.7778.96。

```powershell
python scripts/browser_review.py
```

| 后台建稿 | 匿名浏览 |
| --- | --- |
| ![管理员新增两篇短文](docs/screenshots/06_admin_created_success.png) | ![匿名首页](docs/screenshots/01_home_public.png) |

| 作者编辑后 | 非作者访问 |
| --- | --- |
| ![保存成功](docs/screenshots/07_frontend_create_edit_saved.png) | ![权限拒绝](docs/screenshots/04_forbidden_403.png) |

报告使用深圳大学 Python 课程 2026 版 LaTeX 模板，正文 5 页，封面和批阅页各 1 页。使用 Noto Serif CJK SC 或 Windows 宋体。可在根目录用以下命令重新编译，也可进入 report 目录用 XeLaTeX 编译两遍。保留 `docs/screenshots/` 相对路径。

```powershell
Push-Location report
New-Item -ItemType Directory -Force build | Out-Null
tectonic -X compile main.tex --outdir build
Pop-Location
New-Item -ItemType Directory -Force output/pdf | Out-Null
Copy-Item report/build/main.pdf output/pdf/project3-report.pdf -Force
```

本地仓库保留原开发历史，可用 `git log --oneline --reverse` 查看。普通源码 ZIP 只包含文件快照。
