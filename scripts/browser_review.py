"""Browser acceptance on a new, temporary SQLite database."""
from contextlib import closing
from pathlib import Path
import json, os, secrets, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
os.chdir(root)
shots = root / "docs/screenshots"
out = root / "docs/verification"
out.mkdir(exist_ok=True)
shots.mkdir(exist_ok=True)
(root/"tmp/accept").mkdir(parents=True,exist_ok=True)
events = []
def record(label, **result):
    print(label, result, flush=True)
    events.append(dict(step=label, **result))

def exercise(port, db, pwd):
    base = f'http://127.0.0.1:{port}'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("BLOG_CHROMIUM"),headless=True)
        record("browser",version=browser.version)
        def session():
            p=browser.new_page(viewport={"width":920,"height":820},device_scale_factor=1.5)
            p.set_default_timeout(6000)
            return p
        def snap(p,name,selector=None):
            dest=shots/(name+".png")
            if selector: p.locator(selector).screenshot(path=dest)
            else: p.screenshot(path=dest,full_page=True)
        def send(p,button):
            with p.expect_response(lambda r:r.request.method=="POST") as req:
                p.locator(button).click()
            assert req.value.status==302,(req.value.status,p.locator('body').inner_text())
            p.wait_for_load_state('load')
            return req.value.status
        admin=session()
        admin.set_viewport_size({"width":1550,"height":620})
        admin.goto(base+"/admin/")
        admin.fill("#id_username","editor")
        admin.fill("#id_password",pwd)
        send(admin,'input[type=submit]')
        for title,body in [("Morning at the library","The reading room opens at eight."),("Afternoon by the lake","Two egrets landed near the bridge.")]:
            admin.goto(base+"/admin/blogs/blogpost/add/")
            admin.fill("#id_title",title)
            admin.fill("#id_text",body)
            assert admin.locator("#id_owner").input_value()=="1"
            status=send(admin,'input[name=_save]')
            assert "was added successfully" in admin.locator("body").inner_text()
            record("admin add",title=title,post_status=status,rows=admin.locator('#result_list tbody tr').count())
        assert admin.locator('#result_list tbody tr').count()==2
        snap(admin,"06_admin_created_success")
        snap(admin,"admin_result","#result_list")
        public=session()
        assert public.goto(base).status==200
        assert public.locator(".post-title").all_inner_texts()==["Morning at the library","Afternoon by the lake"]
        assert public.locator('a[href*="/edit_post/"]').count()==0
        snap(public,"01_home_public")
        snap(public,"public_list",".post-list")
        record("anonymous home",status=200,titles=public.locator(".post-title").all_inner_texts(),edit_links=0)
        assert public.goto(base+"/new_post/").url.endswith("login/?next=/new_post/")
        alice=session()
        alice.goto(base+"/accounts/register/")
        alice.fill("#id_username","alice")
        alice.fill("#id_password1",pwd)
        alice.fill("#id_password2",pwd)
        record("register alice",post_status=send(alice,'button[type=submit]'))
        alice.goto(base+"/new_post/")
        alice.fill("#id_title","Evening on campus")
        alice.fill("#id_text","The east gate was quiet.")
        snap(alice,"new_post",".form-card")
        record("new post",post_status=send(alice,'.form-actions button'))
        assert alice.locator('.post-title').last.inner_text()=="Evening on campus"
        assert alice.locator('a[href*="/edit_post/"]').count()==1
        snap(alice,"02_home_alice")
        alice.locator('a[href="/edit_post/3/"]').click()
        assert alice.input_value("#id_title")=="Evening on campus"
        snap(alice,"03_edit_own_post",".form-card")
        alice.fill("#id_title","Evening at the east gate")
        alice.fill("#id_text","The east gate was quiet after the rain.")
        time.sleep(1.05)
        record("edit own post",post_status=send(alice,'.form-actions button'))
        assert "Your changes have been saved." in alice.locator("body").inner_text()
        snap(alice,"07_frontend_create_edit_saved")
        snap(alice,"edited_card","article:last-child")
        assert public.goto(base+"/posts/3/").status==200
        assert public.locator("h1").inner_text()=="Evening at the east gate"
        assert "after the rain" in public.inner_text("body")
        snap(public,"public_detail","article")
        record("anonymous read",status=200,title=public.locator("h1").inner_text())
        bob=session()
        bob.goto(base+"/accounts/register/")
        bob.fill("#id_username","bob")
        bob.fill("#id_password1",pwd)
        bob.fill("#id_password2",pwd)
        send(bob,'button[type=submit]')
        target=base+"/edit_post/3/"
        status=bob.goto(target).status
        assert status==403 and bob.locator('#id_title').count()==0
        snap(bob,"04_forbidden_403")
        snap(bob,"forbidden_card",".error-card")
        record("bob GET /edit_post/3/",status=status,form_fields=0)
        token=bob.locator('[name=csrfmiddlewaretoken]').first.input_value()
        response=bob.request.post(target,form={"title":"Changed","text":"Changed","csrfmiddlewaretoken":token})
        assert response.status==403 and "only @alice" in response.text()
        with closing(sqlite3.connect(db)) as sql:
            row=sql.execute("select p.title,p.text,u.username from blogs_blogpost p join auth_user u on u.id=p.owner_id where p.id=3").fetchone()
            assert row==("Evening at the east gate","The east gate was quiet after the rain.","alice")
            assert sql.execute("select count(*) from django_admin_log where action_flag=1").fetchone()[0]==2
        record("bob POST /edit_post/3/",status=response.status,db_after=list(row),admin_add_entries=2)
        admin.goto(base+"/admin/blogs/blogpost/")
        snap(admin,"05_admin_posts")
        for path in ["/","/posts/3/","/edit_post/3/","/new_post/"]:
            alice.set_viewport_size({"width":375,"height":812})
            assert alice.goto(base+path).status==200
            assert alice.evaluate("document.documentElement.scrollWidth <= innerWidth"),path
        record("mobile width",width=375,pages_without_overflow=4)
        browser.close()
    (out/"browser.json").write_text(json.dumps(events,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/"web.sqlite3"
    env=dict(os.environ,DJANGO_DB_PATH=str(db))
    pw=secrets.token_urlsafe(20)
    def manage(*args,env=env):
        subprocess.run([sys.executable,"manage.py",*args],env=env,check=True)
    manage("migrate","--noinput","--verbosity","0")
    manage("createsuperuser","--noinput","--username","editor","--email","editor@example.com",env=dict(env,DJANGO_SUPERUSER_PASSWORD=pw))
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port=s.getsockname()[1]
    with (root/"tmp/accept/server.log").open("w") as log:
        server=subprocess.Popen([sys.executable,"manage.py","runserver",f"127.0.0.1:{port}","--noreload"],env=env,stdout=log,stderr=log)
        try:
            for i in range(70):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/",timeout=1):break
                except OSError:time.sleep(.15)
            exercise(port, db, pw)
        finally:
            server.terminate()
            server.wait(timeout=8)
