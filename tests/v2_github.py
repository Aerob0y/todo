"""v2 GitHub area test: fakes the GitHub REST API (projects, issues, plans, STATUS.md with an image,
progress reports) and checks cards, the project page, trays, drag-to-relabel, Send to Codex,
pull from backlog, new tickets and the reports feed. Screenshots go to tests/out/.

    python tests/v2_github.py

No real repos are touched: every api.github.com request is answered here.
"""
import base64, hashlib, io, json, os, re, shutil, subprocess, sys, time
from urllib.parse import urlparse
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'out'); os.makedirs(OUT, exist_ok=True)
fixture = json.load(open(os.path.join(ROOT, 'tests', 'fixture.json')))
raw = json.dumps(fixture)
store = {'content': raw, 'sha': hashlib.sha1(raw.encode()).hexdigest()}

buf = io.BytesIO(); im = Image.new('RGB', (320, 140), '#1c1f33')
for x in range(20, 300):
    for y in range(30, 50): im.putpixel((x, y), (61, 186, 109))
im.save(buf, 'PNG'); PNG = base64.b64encode(buf.getvalue()).decode()

def b64(s): return base64.b64encode(s.encode()).decode()
STATUS = """# Todo status
_Last updated: 2026-12-04 by Claude_

## Goal
A calm dashboard for tasks and AI work.

## Plan
- [x] Version 2 layout ([plan](docs/plans/github-area.md))
- [ ] GitHub area, #9

## Done recently
- 2026-12-04: v2 shell

## Left to do
- Next: wire the GitHub area

## Screenshots
![Main view](docs/status/main.png)
"""
def issue(n, title, labels, created, pr=False):
    d = {'number': n, 'title': title, 'labels': [{'name': l} for l in labels], 'html_url': f'https://github.com/x/issues/{n}', 'created_at': created, 'updated_at': created}
    if pr: d['pull_request'] = {}
    return d
ISSUES = {
    'todo': [issue(9, 'GitHub area', ['ai:current'], '2026-12-01T00:00:00Z'), issue(12, 'Smoke test for v2', ['ai:review', 'agent:claude'], '2026-12-02T00:00:00Z'),
             issue(14, 'Phone menu polish', ['ai:backlog', 'priority:high'], '2026-12-03T00:00:00Z'), issue(15, 'Notes sidebar', ['ai:backlog'], '2026-11-20T00:00:00Z'),
             issue(16, 'Sort out icons', ['ai:inbox'], '2026-12-04T00:00:00Z'), issue(17, 'Not an AI issue', [], '2026-12-04T00:00:00Z'), issue(18, 'A PR', [], '2026-12-04T00:00:00Z', True)],
    'Altitude': [issue(252, 'Rework charts to the style guide', ['ai:doing', 'agent:codex'], '2026-11-01T00:00:00Z')],
}
REPORT = "### Progress report\n**Status:** done\n**What I did:** Added the v2 smoke test.\n**Result:** PR #13\n**Next:** screenshots\n**Needs Michael:** review the PR"
# Hours check fixture (fake clients): Acme is billed 4h a weekday, Beta has a 15h weekly cap
def _hours():
    import datetime as dt
    mo = lambda a, b: {'total': a + b, 'excluded': 1.5, 'flagged': 2, 'clients': {'Acme': {'hours': a, 'people': {'Ann': a}, 'projects': {'Ann / Model': a}, 'days': {}}, 'Beta': {'hours': b, 'people': {'Bo': b}, 'projects': {'Bo / Review': b}, 'days': {}}}}
    nov = mo(70, 20.5); acme = nov['clients']['Acme']; beta = nov['clients']['Beta']
    for k in range(1, 31):
        d = dt.date(2026, 11, k)
        if d.weekday() > 4 or k in (16, 18, 19): continue
        h = 2 if k == 17 else 4
        acme['days'][str(d)] = h
    acme['split'] = {d: [h - 1.5, 1.5] if h == 4 else [0, h] for d, h in acme['days'].items()}
    beta['days'] = {'2026-11-02': 8, '2026-11-03': 8, '2026-11-04': 4.5}
    beta['split'] = {'2026-11-02': [8, 0], '2026-11-03': [2, 6], '2026-11-04': [4.5, 0]}
    nov['excludedDays'] = {'Acme': {'2026-11-17': 3}}
    return {'generated': '2026-12-05 10:00', 'months': {'2026-10': mo(80, 12), '2026-11': nov},
            'rules': {'Acme': {'dailyTarget': 4}, 'Beta': {'weeklyCap': 15}, 'repos': {'model-repo': 'Acme'}},
            'blocks': [{'date': '2026-11-17', 'start': '09:00', 'end': '11:00', 'client': 'Acme', 'person': 'Ann', 'project': 'Model', 'hours': 2, 'confirmed': 0, 'how': 'auto 2', 'billable': True, 'issue': ''},
                       {'date': '2026-11-17', 'start': '02:00', 'end': '05:00', 'client': 'Acme', 'person': 'Ann', 'project': 'Model', 'hours': 3, 'confirmed': 0, 'how': 'auto 3', 'billable': False, 'issue': 'Unconfirmed 2am-7am'}],
            'evidence': {'2026-11-18': {'pc': [['08:30', 'Sign in'], ['17:10', 'Sleep']], 'git': [['10:15', 'model-repo', 'Tune the model']]}},
            'days': [{'date': f'2026-12-0{k}', 'work': 6, 'clicked': 2, 'kept': 1, 'auto': 2.5, 'gap': 0.5, 'overnight': 0, 'idleDaytime': 0, 'first': '09:00', 'last': '17:00', 'switches': 2} for k in range(1, 6)],
            'lastEntry': '2026-12-05 09:00'}
HOURS = _hours()
DAY = {'date': '2026-12-05', 'generated': '2026-12-05 09:55', 'tz': 'UTC', 'blocks': [
    {'start': '08:00', 'end': '09:30', 'hours': 1.5, 'client': 'Acme', 'project': 'Model', 'cat': 'client', 'why': [['doc:Acme model.xlsx', 80]], 'filled': 1},
    {'start': '09:30', 'end': '10:00', 'hours': 0.5, 'client': None, 'project': '', 'cat': 'unclear', 'why': [['web:mail.example.com', 25], ['app:notepad.exe', 4]], 'filled': 0},
    {'start': '10:00', 'end': '10:15', 'hours': 0.25, 'client': 'Personal', 'project': '', 'cat': 'personal', 'why': [['web:video.example', 15]], 'filled': 0}]}
RULES = {'categories': {'Acme': 'client', 'Beta': 'client', 'CSV': 'csv', 'Personal': 'personal'}, 'rules': [], 'learned': []}
puts = {}
calls = []

def api(route, req):
    u = urlparse(req.url); path = u.path
    if path.endswith('/contents/tasks.json'):
        if req.method == 'GET':
            return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': b64(store['content']), 'sha': store['sha']}))
        body = json.loads(req.post_data); store['content'] = base64.b64decode(body['content']).decode(); store['sha'] = hashlib.sha1(store['content'].encode()).hexdigest()
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': {'sha': store['sha']}}))
    if '/contents/time/days/' in path or path.endswith('/contents/time/rules.json'):
        name = path.split('/contents/')[1]
        if req.method == 'PUT':
            body = json.loads(req.post_data); puts[name] = json.loads(base64.b64decode(body['content']).decode())
            return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': {'sha': 'new'}}))
        doc = RULES if name.endswith('rules.json') else DAY if name.endswith('2026-12-05.json') else None
        if doc is None: return route.fulfill(status=404, body='{}')
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': b64(json.dumps(doc)), 'sha': 'old'}))
    if path.endswith('/contents/time/hours.json') and HOURS:
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': b64(json.dumps(HOURS))}))
    if path.endswith('/contents/time/hours.json'):
        mo = lambda a, b: {'total': a + b, 'excluded': 1.5, 'flagged': 2, 'clients': {'Acme': {'hours': a, 'people': {'Ann': a}, 'projects': {'Ann / Model': a}, 'days': {}}, 'Beta': {'hours': b, 'people': {'Bo': b}, 'projects': {'Bo / Review': b}, 'days': {}}}}
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': b64(json.dumps({'generated': '2026-12-05 10:00', 'months': {'2026-10': mo(80, 12), '2026-11': mo(70, 20.5)}}))}))
    if path.endswith('/contents/time/invoices.json'):
        inv = {'invoices': [{'number': '000001', 'client': 'Acme', 'period': '2026-08', 'issued': '2026-09-01', 'due': '2026-09-20', 'net': 900.0, 'status': 'paid', 'lines': ['Aug 9h']},
                            {'number': '000002', 'client': 'Beta', 'period': '2026-09', 'issued': '2026-10-01', 'due': '2026-10-20', 'net': 1200.0, 'status': 'paid', 'lines': ['Sep 12h']},
                            {'number': '000003', 'client': 'Acme', 'period': '2026-09', 'issued': '2026-10-01', 'due': '2026-11-01', 'net': 1000.0, 'status': 'overdue', 'amountDue': 1150.0, 'lines': ['Sep 10h']},
                            {'number': '000004', 'client': 'Acme', 'period': '2026-10', 'issued': '2026-11-02', 'due': '2026-11-20', 'net': 800.0, 'status': 'sent', 'lines': ['Oct 8h']},
                            {'number': '', 'client': 'Acme', 'period': '2026-10', 'net': 500.0, 'status': 'check hours', 'lines': ['October 5h']},
                            {'number': '', 'client': 'Beta', 'period': '2026-11', 'net': 3075.0, 'status': 'draft', 'lines': ['November 20.5h @ $150'], 'notes': 'Check hours'}]}
        return route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': b64(json.dumps(inv))}))
    m = re.match(r'/repos/Aerob0y/([^/]+)(/.*)?$', path)
    if not m: return route.fulfill(status=404, body='{}')
    repo, rest = m.group(1), m.group(2) or ''
    ok = lambda d, s=200: route.fulfill(status=s, content_type='application/json', body=json.dumps(d))
    if repo == 'Pricing': return route.fulfill(status=404, body='{}')
    if req.method in ('PUT', 'POST', 'PATCH'):
        body = json.loads(req.post_data or '{}'); calls.append((req.method, repo, rest, body))
        n = re.search(r'/issues/(\d+)', rest)
        if rest.endswith('/labels'):
            for i in ISSUES.get(repo, []):
                if i['number'] == int(n.group(1)): i['labels'] = [{'name': l} for l in body['labels']]
            return ok([{'name': l} for l in body['labels']])
        if rest.endswith('/comments'): return ok({'id': 1}, 201)
        if req.method == 'PATCH' and n:
            ISSUES[repo] = [i for i in ISSUES.get(repo, []) if i['number'] != int(n.group(1))]; return ok({'number': int(n.group(1)), 'state': 'closed'})
        if rest == '/issues':
            d = issue(99 + sum(c[2] == '/issues' for c in calls), body['title'], body['labels'], '2026-12-05T00:00:00Z'); ISSUES.setdefault(repo, []).append(d); return ok(d, 201)
    if rest == '': return ok({'pushed_at': '2026-12-04T12:00:00Z', 'html_url': f'https://github.com/Aerob0y/{repo}', 'private': repo != 'todo'})
    if rest == '/issues': return ok(ISSUES.get(repo, []))
    if rest == '/issues/comments': return ok([{'body': REPORT, 'created_at': '2026-12-04T14:00:00Z', 'html_url': 'https://github.com/x#c1', 'issue_url': 'https://api.github.com/repos/Aerob0y/todo/issues/12'}, {'body': '### Progress report\n**Status:** partly done', 'created_at': '2026-12-04T13:00:00Z', 'html_url': 'https://github.com/x#c2', 'issue_url': 'https://api.github.com/repos/Aerob0y/todo/issues/15'}, {'body': '### Progress report\n**Status:** blocked', 'created_at': '2026-12-03T13:00:00Z', 'html_url': 'https://github.com/x#c1old', 'issue_url': 'https://api.github.com/repos/Aerob0y/todo/issues/15'}, {'body': '### Progress report\n**Status:** done', 'created_at': '2026-12-04T12:00:00Z', 'html_url': 'https://github.com/x#c3', 'issue_url': 'https://api.github.com/repos/Aerob0y/todo/issues/77'}] if repo == 'todo' else [])
    if repo != 'todo': return route.fulfill(status=404, body='{}')
    if rest == '/contents/docs/plans': return ok([{'type': 'file', 'name': 'github-area.md', 'path': 'docs/plans/github-area.md'}])
    if rest == '/contents/': return ok([{'type': 'file', 'name': n, 'path': n} for n in ('README.md', 'STATUS.md', 'AI-WORKFLOW.md')] + [{'type': 'dir', 'name': 'docs', 'path': 'docs'}])
    if rest == '/contents/STATUS.md': return ok({'content': b64(STATUS)})
    if rest == '/contents/docs/plans/github-area.md': return ok({'content': b64('# GitHub area plan\n\n- Cards\n- Trays')})
    if rest == '/contents/docs/status/main.png': return ok({'content': PNG})
    return route.fulfill(status=404, body='{}')

INIT = ("localStorage.setItem('todo.conn', JSON.stringify({owner:'test',repo:'test-data',path:'tasks.json',branch:'main',token:'x'}));"
        "if(!sessionStorage.x){sessionStorage.x=1; localStorage.removeItem('todo.gh'); localStorage.setItem('todo.ui', JSON.stringify({v:2,v2home:1,tab:'home',v2view:'github'}))}")
errs, fails = [], []
def check(cond, msg):
    if not cond: fails.append(msg)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766', '-d', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        chromium = shutil.which('chromium') or shutil.which('chromium-browser')
        b = p.chromium.launch(executable_path=chromium) if chromium else p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 900}, timezone_id='UTC'); ctx.route('https://api.github.com/**', api); ctx.add_init_script(INIT)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
        pg.clock.set_fixed_time('2026-12-05T10:00:00Z')
        pg.goto('http://localhost:8766/v2/'); pg.wait_for_timeout(2000)
        # Desktop opens on Home: tasks on the left, panels (with the GitHub columns) on the right
        check(pg.locator('.v2:not(.v2full) .v2right .v2gh').count() == 1 and pg.locator('.v2main .area').count() == 1, 'home shows tasks + right column')
        check(pg.locator('.ghcard').count() == 0, 'home main is tasks, not GitHub')
        check(pg.locator('.v2gh [data-ghdoc="Aerob0y/todo|docs/plans/github-area.md"]').count() == 1, 'plan in right column')
        check(pg.locator('.v2gh > div:nth-child(2) .ghchip').count() == 3, 'backlog column holds inbox + backlog')
        check(pg.locator('.v2gh > div:nth-child(3) .ghchip:has-text("Rework charts")').count() == 1, 'doing in Current column')
        check(pg.locator('.v2gh > div:nth-child(4) .ghchip:not(.ghrep)').count() == 1 and pg.locator('.v2gh > div:nth-child(4) .ghrep').count() == 1, 'review issue in Responses (its report not repeated, closed issue report hidden)')
        check(pg.locator('.ghchip:has-text("Not an AI issue")').count() == 0, 'non-AI issues hidden')
        pg.screenshot(path=os.path.join(OUT, 'v2-home.png'))
        # GitHub tab opens full width with the tab bar across the top
        pg.click('.v2nav[data-v2view="github"]'); pg.wait_for_timeout(500)
        check(pg.locator('.v2full > .v2navs .v2nav[data-v2view="home"]').count() == 1 and pg.locator('.v2right').count() == 0, 'full-width GitHub with Home tab')
        check(pg.locator('.v2nav.on[data-v2view="github"]').count() == 1, 'GitHub tab marked on')
        nav_w = pg.evaluate("document.querySelector('.v2full > .v2navs').getBoundingClientRect().width")
        check(nav_w > 1500, f'tab bar spans the page ({nav_w})')
        check(pg.locator('.ghcard').count() == 7, 'seven project cards')
        check(pg.locator('.ghcard.noacc:has-text("Pricing") .ghflag:has-text("no access")').count() == 1, 'Pricing flagged no access')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-projects.png'))
        # Project page with STATUS and image
        pg.click('.ghcard:has-text("todo")'); pg.wait_for_timeout(800)
        check(pg.locator('.ghdoc h2:has-text("Left to do")').count() == 1, 'STATUS rendered')
        check(pg.locator('.ghdoc img.ghimg[src^="data:image/png"]').count() == 1, 'STATUS image loaded via contents API')
        check(pg.locator('.ghdocs .linkbtn:has-text("docs/plans/github-area.md")').count() == 1, 'plan in docs list')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-project.png'))
        pg.click('.ghdocs .linkbtn:has-text("github-area")'); pg.wait_for_timeout(600)
        check(pg.locator('.ghdoc h1:has-text("GitHub area plan")').count() == 1, 'plan doc opens')
        # Trays and drag
        pg.click('[data-ghtab="trays"]'); pg.wait_for_timeout(300)
        check(pg.locator('[data-ghtray="ai:backlog"] .ghchip').first.inner_text().find('Phone menu') >= 0, 'priority:high first in backlog')
        pg.evaluate("""()=>{const a=document.querySelector('[data-ghissue="Aerob0y/todo#16"]'),c=document.querySelector('[data-ghtray="ai:current"]'),dt=new DataTransfer();
          a.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt}));c.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:dt}));
          c.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));}""")
        pg.wait_for_timeout(500)
        check(any(c[2] == '/issues/16/labels' and c[3]['labels'] == ['ai:current'] for c in calls), 'drag relabels #16 to ai:current')
        check(pg.locator('[data-ghtray="ai:current"] [data-ghissue="Aerob0y/todo#16"]').count() == 1, '#16 shown in Current')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-trays.png'))
        # Send to Codex
        pg.click('[data-ghtray="ai:current"] [data-ghissue="Aerob0y/todo#9"]'); pg.wait_for_timeout(200)
        pg.click('.ghmodal [data-ghact="codex"]'); pg.wait_for_timeout(500)
        check(not any(c[2].endswith('/comments') for c in calls), 'Send to Codex posts no comment')
        check(any(c[2] == '/issues/9/labels' and 'ai:current' in c[3]['labels'] and 'agent:codex' in c[3]['labels'] for c in calls), 'Send to Codex queues in Current for Codex')
        pg.click('.ghmodal [data-ghact="prio"]'); pg.wait_for_timeout(300)
        check(any(c[2] == '/issues/9/labels' and 'priority:high' in c[3]['labels'] for c in calls), 'priority toggle')
        pg.click('.ghmodal [data-ghact="close"]')
        # Pull from backlog
        pg.select_option('#ghpulln', '2'); pg.click('[data-ghact="pull"]'); pg.wait_for_timeout(500)
        check(pg.locator('[data-ghtray="ai:backlog"] .ghchip').count() == 0, 'pull 2 empties backlog')
        # New ticket
        pg.click('[data-ghact="new"]'); pg.fill('.ghmodal [name=title]', 'Try the new ticket form'); pg.click('.ghmodal .btn.primary'); pg.wait_for_timeout(500)
        check(any(c[2] == '/issues' and c[3]['labels'] == ['ai:inbox'] for c in calls), 'new ticket created in inbox')
        check(pg.locator('[data-ghtray="ai:inbox"] .ghchip:has-text("Try the new ticket")').count() == 1, 'new ticket shown')
        pg.click('[data-ghact="new"]'); pg.fill('.ghmodal [name=title]', 'Codex ticket with model')
        check(pg.locator('.ghmodal .ghmodel').is_hidden(), 'model hidden until Codex chosen')
        pg.select_option('.ghmodal [name=agent]', 'agent:codex'); pg.select_option('.ghmodal [name=model]', 'model:gpt-6.2-astra'); pg.select_option('.ghmodal [name=tray]', 'ai:backlog'); pg.check('.ghmodal [name=prio]')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-newticket.png'))
        pg.click('.ghmodal .btn.primary'); pg.wait_for_timeout(500)
        check(any(c[2] == '/issues' and c[3]['labels'] == ['ai:backlog', 'agent:codex', 'model:gpt-6.2-astra', 'priority:high'] for c in calls), 'new ticket with agent, model, tray and priority')
        check(pg.locator('[data-ghtray="ai:backlog"] .ghchip:has-text("Codex ticket") .ghmeta:has-text("Astra")').count() == 1, 'model shown on chip')
        pg.click('[data-ghtray="ai:backlog"] .ghchip:has-text("Codex ticket")'); pg.wait_for_timeout(200)
        pg.click('.ghmodal [data-ghmodel="model:gpt-6-luna"]'); pg.wait_for_timeout(300)
        check(any(c[2].endswith('/labels') and 'model:gpt-6-luna' in c[3]['labels'] and 'model:gpt-6.2-astra' not in c[3]['labels'] for c in calls), 'card swaps model')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-card-model.png'))
        pg.click('.ghmodal [data-ghact="close"]')
        # Reports
        pg.click('[data-ghtab="reports"]'); pg.wait_for_timeout(300)
        check(pg.locator('.ghreport.need:has-text("Smoke test for v2") .ghbadge.done').count() == 1, 'report feed entry with badge and needs flag')
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-reports.png'))
        # Responses (Home's GitHub panel): reports for closed issues hidden, dismiss with x, Done closes issue
        pg.click('.v2nav[data-v2view="home"]'); pg.wait_for_timeout(400)
        check(pg.locator('.v2right .v2gh').count() == 1, 'Home tab returns to the split layout')
        check(pg.locator('.ghrep[href="https://github.com/x#c3"]').count() == 0, 'report for closed issue hidden')
        check(pg.locator('.ghrep[href="https://github.com/x#c1old"]').count() == 0, 'only latest report per issue')
        if pg.locator('.ghrep[href="https://github.com/x#c2"]').count():
            pg.click('.ghrep[href="https://github.com/x#c2"] [data-ghdismiss]'); pg.wait_for_timeout(300)
            check(pg.locator('.ghrep[href="https://github.com/x#c2"]').count() == 0, 'report dismissed with x')
            check(len(pg.context.pages) == 1, 'dismiss does not open link')
            check(pg.locator('.ghrep[href="https://github.com/x#c1old"]').count() == 0, 'older report stays hidden after dismissing latest')
        else: check(False, 'report chip for open issue shown in Responses')
        pg.click('.v2nav[data-v2view="github"]'); pg.wait_for_timeout(400)
        pg.click('[data-ghtab="trays"]'); pg.wait_for_timeout(300); pg.click('[data-ghtray="ai:review"] [data-ghissue="Aerob0y/todo#12"]'); pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(OUT, 'v2-gh-card-done.png'))
        pg.click('.ghmodal [data-ghact="done"]'); pg.wait_for_timeout(400)
        check(any(c[0] == 'PATCH' and c[2] == '/issues/12' and c[3].get('state') == 'closed' for c in calls), 'Done closes issue')
        check(pg.locator('[data-ghissue="Aerob0y/todo#12"]').count() == 0, 'closed issue leaves Responses')
        # Time Tracker
        pg.click('.v2nav[data-v2view="home"]'); pg.wait_for_timeout(400)
        check(pg.locator('.ttside .ttrow').count() == 2, 'time side panel bars')
        check(pg.locator('.ttside .ttdue.late:has-text("2 overdue")').count() == 1, 'home side panel counts overdue (incl. sent past due)')
        pg.click('.v2nav[data-v2view="time"]'); pg.wait_for_timeout(500)
        check(pg.locator('.tttable tr.tot td.num.on:has-text("90.5h")').count() == 1, 'time table total for November')
        check(pg.locator('.ttinv.draft:has-text("November 20.5h")').count() == 1, 'draft invoice shown')
        check(pg.locator('.ttinvtabs .ghtab.on[data-ttinv="draft"]').count() == 1, 'invoices open on Draft')
        check(pg.locator('.ttinvs .ttinv').count() == 2 and pg.locator('.ttinvs .ttinv').first.inner_text().startswith('Beta · Nov'), 'drafts only, newest first')
        pg.click('[data-ttinv="overdue"]'); pg.wait_for_timeout(200)
        ov = pg.locator('.ttinvs .ttinv').all_inner_texts()
        check(len(ov) == 2 and '#000004' in ov[0] and '#000003' in ov[1] and '$1,150.00 owing' in ov[1], 'overdue tab, newest first: ' + repr(ov))
        pg.click('[data-ttinv="paid"]'); pg.wait_for_timeout(200)
        pd = pg.locator('.ttinvs .ttinv').all_inner_texts()
        check(len(pd) == 2 and '#000002' in pd[0] and '#000001' in pd[1], 'paid tab, newest first')
        pg.click('[data-ttinv="all"]'); pg.wait_for_timeout(200)
        check(pg.locator('.ttinvs .ttinv').count() == 6, 'all tab shows everything')
        pg.click('[data-ttinv="draft"]'); pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(OUT, 'v2-time.png'), full_page=True)
        # Day view (ActivityWatch blocks): unclear first, pick a client, confirm, learn the rule
        check(pg.locator('.ttday .ttdline i').count() == 3 and pg.locator('.ttdline i.unc').count() == 1, 'day timeline blocks')
        check(pg.locator('.ttdq:has-text("1 block needs you")').count() == 1 and pg.locator('.ttdblk').first.locator('.t').inner_text() == '09:30–10:00', 'unclear block listed first')
        check('Acme 1.5h' in pg.locator('.ttdtot').inner_text(), 'day totals')
        pg.locator('.ttdblk.unc select').select_option('Beta'); pg.wait_for_timeout(200)
        check(pg.locator('.ttdblk.picked').count() == 1 and pg.locator('.ttdq').count() == 0, 'picked block')
        pg.locator('.ttday').screenshot(path=os.path.join(OUT, 'v2-day.png'))
        pg.click('[data-ttdact="confirm"]'); pg.wait_for_timeout(500)
        cd = puts.get('time/days/2026-12-05.json', {}).get('confirmed', {})
        check([b['client'] for b in cd.get('blocks', [])] == ['Acme', 'Beta', 'Personal'], 'day confirmed: ' + repr(cd))
        check(puts.get('time/rules.json', {}).get('learned', [{}])[0].get('key') == 'web:mail.example.com', 'rule learned from picked block')
        check(pg.locator('[data-ttdact="confirm"]:has-text("Confirmed")').count() == 1 and pg.locator('.ttdhead .ttpaid').count() == 1, 'shows confirmed')
        pg.click('.ttdhead [data-ttdgo="2026-12-04"]'); pg.wait_for_timeout(400)
        check('No ActivityWatch data' in pg.locator('.ttday').inner_text(), 'missing day message')
        pg.click('.ttdhead [data-ttdgo="2026-12-05"]'); pg.wait_for_timeout(200)
        # Hours check: Acme against 4h a weekday, then Beta's weekly cap and a day's blocks
        chk = pg.locator('.ttsum').inner_text()
        check('21 weekdays × 4h = 84h' in chk and '14h short' in chk and '3 weekdays with nothing logged' in chk and '1 under 4h' in chk, 'Acme target summary: ' + chk)
        check('1 of the short weekdays show PC or git activity (18)' in chk, 'short day with evidence: ' + chk)
        check('42.5h confirmed' in chk and '27.5h auto-filled' in chk, 'confirmed vs auto split: ' + chk)
        check(pg.locator('.ttd.none').count() == 3 and pg.locator('.ttd.short').count() == 1 and pg.locator('.ttd.ok').count() == 17, 'day cells coloured by target')
        check(pg.locator('[data-ttday="2026-11-18"] .ev.mine').count() == 1, 'client repo commit marked')
        pg.click('[data-ttday="2026-11-17"]'); pg.wait_for_timeout(200)
        check(pg.locator('.ttblk').count() == 2 and pg.locator('.ttblk.drop').count() == 1 and pg.locator('.ttblk.isauto').count() == 2, 'day blocks shown')
        pg.click('[data-ttday="2026-11-18"]'); pg.wait_for_timeout(200)
        check(pg.locator('.ttev:has-text("08:30 Sign in"):has-text("Tune the model")').count() == 1, 'day evidence shown')
        pg.click('[data-ttclient="Beta"]'); pg.wait_for_timeout(200)
        check('1 week over the 15h cap' in pg.locator('.ttsum').inner_text() and pg.locator('.ttwk.over:has-text("20.5h")').count() == 1, 'Beta weekly cap')
        check(pg.locator('.ttchk .ghtab').count() == 2, 'only client tabs')
        check(pg.locator('.ttlog > div').count() == 5 and 'Last entry 1h ago' in pg.locator('.ttlast').inner_text(), 'logging strip')
        pg.locator('.ttchk').screenshot(path=os.path.join(OUT, 'v2-hours-check.png'))
        pg.click('[data-ttclient="Acme"]'); pg.wait_for_timeout(200)
        pg.click('.v2nav[data-v2view="tasks"]'); pg.wait_for_timeout(400)
        check(pg.locator('.v2full .v2main .area').count() == 1 and pg.locator('.v2full .v2top .v2add').count() == 1, 'full-width Tasks keeps filters and Add')
        pg.screenshot(path=os.path.join(OUT, 'v2-tasks-full.png'))
        pg.click('.v2nav[data-v2view="home"]'); pg.wait_for_timeout(300)
        # Phone
        ph = b.new_context(viewport={'width': 390, 'height': 844}, timezone_id='UTC', is_mobile=True, has_touch=True); ph.route('https://api.github.com/**', api); ph.add_init_script(INIT)
        pp = ph.new_page(); pp.on('pageerror', lambda e: errs.append('phone: ' + str(e)))
        pp.goto('http://localhost:8766/v2/'); pp.wait_for_timeout(2000)
        check(pp.locator('.ghcard').count() == 7, 'phone project cards')
        sw = pp.evaluate('document.documentElement.scrollWidth')
        check(sw <= 392, f'phone no sideways scroll ({sw})')
        pp.screenshot(path=os.path.join(OUT, 'v2-gh-phone.png'), full_page=True)
        b.close()
finally:
    srv.terminate()
for e in errs: print('PAGE ERROR:', e)
for f in fails: print('FAIL:', f)
print('OK' if not errs and not fails else 'FAILED')
sys.exit(1 if errs or fails else 0)
