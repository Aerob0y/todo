"""Smoke test: serves the app locally, fakes the GitHub contents API with tests/fixture.json,
and drives the main flows in Chromium at desktop and phone sizes.

    pip install playwright && playwright install chromium
    python tests/smoke.py            # screenshots go to tests/out/

Fails (exit 1) on any page error or failed check. Never point this at the real data repo.
"""
import base64, hashlib, json, os, shutil, subprocess, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'out'); os.makedirs(OUT, exist_ok=True)
raw = open(os.path.join(ROOT, 'tests', 'fixture.json')).read()
store = {'content': raw, 'sha': hashlib.sha1(raw.encode()).hexdigest(), 'puts': 0}

def api(route, req):
    if req.method == 'GET':
        return route.fulfill(status=200, content_type='application/json',
            body=json.dumps({'content': base64.b64encode(store['content'].encode()).decode(), 'sha': store['sha']}))
    body = json.loads(req.post_data)
    if body.get('sha') != store['sha']:
        return route.fulfill(status=409, body='{}')
    store['content'] = base64.b64decode(body['content']).decode()
    store['sha'] = hashlib.sha1(store['content'].encode()).hexdigest(); store['puts'] += 1
    route.fulfill(status=200, content_type='application/json', body=json.dumps({'content': {'sha': store['sha']}}))

def drag(pg, src, dst):
    # src/dst are Playwright selectors (may use :has-text); HTML5 drag events are dispatched by hand
    pg.evaluate("""([a,b])=>{const dt=new DataTransfer();
      a.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt})); b.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:dt}));
      b.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt})); a.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:dt}));}""",
                [pg.locator(src).first.element_handle(), pg.locator(dst).first.element_handle()])

INIT = ("localStorage.setItem('todo.conn', JSON.stringify({owner:'test',repo:'test-data',path:'tasks.json',branch:'main',token:'x'}));"
        "if(!sessionStorage.x){sessionStorage.x=1; localStorage.setItem('todo.ui', JSON.stringify({v:2,v2home:1,tab:'home'}))}")
errs, fails = [], []
def check(cond, msg):
    if not cond: fails.append(msg)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '-d', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        chromium = shutil.which('chromium') or shutil.which('chromium-browser')
        b = p.chromium.launch(executable_path=chromium) if chromium else p.chromium.launch()
        # ---- desktop ----
        ctx = b.new_context(viewport={'width': 1500, 'height': 880}); ctx.route('https://api.github.com/**', api); ctx.add_init_script(INIT)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
        pg.goto('http://localhost:8765/'); pg.wait_for_timeout(1500)
        check(pg.locator('.desk .area').count() == 3, 'desktop should mount only Tasks, Reminders and Back burner')
        check(pg.locator('.desk-scene .scene-object').count() == 7, 'desktop should show the desk scene objects')
        pg.click('.desk-scene [data-focus=holding]'); pg.wait_for_timeout(100)
        check(pg.locator('.area.focus[data-drop=holding]').count() == 1, 'desk scene objects should open their matching area')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
        check(pg.locator('header .tabs').count() == 0, 'single-page Home should not show the top page menu')
        check(pg.locator('.scene-object[data-focus=lists]').count() == 1, 'desktop scene should open Lists')
        check(pg.evaluate('document.documentElement.scrollHeight') <= 880, 'desk should fit the window height')
        check(pg.locator('.ndcard').count() == 0, 'needs-detail card should not occupy the desk')
        check(pg.locator('[data-act=gofix]').count() == 0, 'description alone should not create a needs-detail shortcut')
        check(pg.locator('header [data-drop=bin]').count() == 0 and pg.locator('[data-drop=bin]').count() == 1, 'desktop should have one scene bin')
        pg.click('.scene-bin'); check(pg.locator('.binmodal').count() == 1, 'scene bin opens the bin'); pg.click('[data-b=close]')
        check(pg.locator('.homebar [data-filter=all]').count() == 1, 'Home should include one Filter control')
        pg.click('.homebar [data-filter=all]')
        check(pg.locator('.menu [data-filter=priority]').count() == 1, 'Filter should reveal filter categories')
        pg.click('.menu [data-filter=time]')
        check(pg.locator('.menu[data-menu=time] input[type=checkbox]').count() > 0, 'Time should reveal its filter options')
        pg.keyboard.press('Escape')
        check(pg.locator('.homebar #groupBy, .homebar #sortBy').count() == 2, 'Home should include Group and Sort controls')
        pg.fill('.homebar #search', 'Car insurance renewal'); pg.wait_for_timeout(300)
        check(pg.locator('[data-drop=reminders] .item:has-text("Car insurance renewal")').count() == 1, 'Home search should filter desk areas')
        pg.fill('.homebar #search', ''); pg.wait_for_timeout(300)
        # Reminders and Let go keep Tasks free for actual task rows.
        pg.evaluate("data.settings.resurface={date:today(),id:'g1'};render()")
        check(pg.locator('[data-drop=tasks] .rscard, [data-drop=tasks] .banner').count() == 0, 'reminder and Let go should not fill Tasks')
        pg.click('[data-act=dailyreminder]')
        check(pg.locator('.daily-reminder .rscard[data-id=g1]').count() == 1, 'wall note opens daily reminder')
        pg.click('[data-act=closedaily]')
        check(pg.locator('.desk-scene .letgo-badge').count() == 1, 'scene bin carries Let go badge')
        pg.click('[data-act=reviewletgo]')
        check(pg.locator('.letgomodal .item[data-id=g1]').count() == 1, 'bin badge opens Let go review')
        pg.click('[data-lg=open]'); check(pg.locator('.drawer').count() == 1, 'Let go review can open an item'); pg.click('[data-e=close]')
        for width,height in [(1500,880),(1250,760)]:
            pg.set_viewport_size({'width':width,'height':height})
            for theme in ['pixel','classic']:
                for mode in ['light','dark']:
                    pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;render();document.querySelectorAll('.abody').forEach(e=>e.scrollTop=0)}",theme)
                    check(pg.evaluate('document.documentElement.scrollHeight <= innerHeight && document.documentElement.scrollWidth <= innerWidth'), f'{theme} {mode} desk fits {width}x{height}')
                    check(pg.locator('[data-drop=tasks] .hsec .item').evaluate_all("rows=>rows.some(r=>{const b=r.getBoundingClientRect(),a=r.closest('.abody').getBoundingClientRect();return b.top>=a.top && b.bottom<=a.bottom})"), f'{theme} {mode} actual task row visible without scrolling at {width}x{height}')
                    pg.screenshot(path=os.path.join(OUT,f'review-desktop-{width}-{theme}-{mode}.png'))
        pg.set_viewport_size({'width':1500,'height':880}); pg.emulate_media(color_scheme='light'); pg.evaluate("ui.theme='pixel';render()")
        pg.screenshot(path=os.path.join(OUT, 'desk.png'))
        pg.click('[data-act=add]:visible'); pg.fill('#a_title', 'New idea from smoke test'); pg.click('[data-go=add]'); pg.wait_for_timeout(300)
        pg.click('.scene-object[data-focus=holding]'); pg.wait_for_timeout(100)
        check(pg.locator('[data-drop=holding] .item:has-text("New idea from smoke test")').count() == 1, 'Add should default to Holding')
        drag(pg, '[data-drop=holding] .item:has-text("New idea")', '[data-drop=tasks]'); pg.wait_for_timeout(200)
        check(pg.locator('[data-drop=holding] .item:has-text("New idea")').count() == 1, 'Tasks without company, priority and size should stay in Holding')
        drag(pg, '[data-drop=holding] .item:has-text("New idea")', '.bin'); pg.wait_for_timeout(200)
        check(pg.locator('.item:has-text("New idea")').count() == 0, 'drag -> Bin removes item')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
        pg.click('.area[data-drop=tasks] .ahead', position={'x': 330, 'y': 15}); pg.wait_for_timeout(200)
        xs = {round(pg.locator('.area.focus .hsec').nth(k).bounding_box()['x']) for k in range(pg.locator('.area.focus .hsec').count())}
        check(len(xs) <= 2, 'full-screen Tasks must be at most 2 columns')
        pg.screenshot(path=os.path.join(OUT, 'focus.png'))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        pg.click('[data-drop=tasks] .item:has-text("Finish pricing pack") .title'); pg.click('[data-drop=tasks] .item:has-text("Finish pricing pack") [data-act=open]'); pg.wait_for_timeout(200)
        pg.mouse.click(5, 300); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        check(pg.locator('.drawer').count() == 1, 'edit panel closes only from its buttons')
        pg.click('[data-e=save]'); pg.wait_for_timeout(2000)
        pg.click('.desk-scene [data-focus=lists]'); pg.wait_for_timeout(200)
        check(pg.locator('.item .chk').count() == 0, 'Lists should not show completion checkboxes')
        pg.click('[data-act=add]:visible'); pg.click('[data-type=list]'); pg.wait_for_timeout(100)
        check(pg.locator('#a_due, #a_time, #a_size, [data-ai]').count() == 0, 'Adding a list should omit task scheduling and status fields')
        pg.click('[data-go=cancel]')
        pg.click('.item .title'); pg.click('.item [data-act=open]'); pg.wait_for_timeout(100)
        check(pg.locator('#e_company, #e_prio, #e_size, #e_due, #e_time, #e_rfreq, #e_park, #e_pwait, #e_ai').count() == 0, 'Editing a list should omit task-only fields')
        pg.click('[data-e=close]')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        pg.click('.desk-scene [data-focus=notes]'); pg.wait_for_timeout(200)
        check(pg.locator('.noteapp').count() == 1, 'Notes should open as a note library')
        pg.click('[data-act=newnote]'); pg.fill('#note_title', 'Smoke note'); pg.click('#note_body'); pg.keyboard.type('First note body'); pg.wait_for_timeout(800)
        pg.click('[data-act=newnote]'); pg.wait_for_timeout(100)
        check(pg.locator('.note-title-row:has-text("Smoke note")').count() == 1, 'New note should keep the prior note in the title list')
        check(pg.locator('[data-note-format=bold], [data-note-format=underline], [data-note-format=insertUnorderedList]').count() == 3, 'Notes should provide basic formatting controls')
        pg.click('#note_body'); pg.keyboard.type('Bold smoke'); pg.keyboard.press('Control+A'); pg.click('[data-note-format=bold]')
        check('<b>' in pg.locator('#note_body').inner_html() or '<strong>' in pg.locator('#note_body').inner_html(), 'Bold control should format note text')
        pg.evaluate("mutate(d => d.notes.library.folders.push({id:'work',name:'Work'}), 'Test folder')"); pg.wait_for_timeout(100)
        drag(pg, '.note-title-row:has-text("Smoke note")', '[data-note-drop]')
        pg.wait_for_timeout(100)
        check(pg.locator('[data-note-folder]:has-text("Work")').count() == 1, 'Notes should support folders')
        pg.screenshot(path=os.path.join(OUT, 'notes-app.png'))
        pg.click('[data-act=notebook]'); pg.click('[data-act=mdnew]'); pg.fill('#md_file', '# Smoke heading\n\n- one')
        check(pg.locator('[data-act=notesave]:has-text("Save new note")').count() == 1, 'New notes should have an explicit save action')
        check(pg.locator('[data-act=savetxt]').count() == 1, 'Notebook should offer Save as .txt')
        pg.click('[data-act=mdpreview]'); pg.wait_for_timeout(100)
        check(pg.locator('.mdpreview h1:has-text("Smoke heading")').count() == 1, 'Notes should render Markdown headings')
        check(pg.locator('.mdpreview li:has-text("one")').count() == 1, 'Notes should render Markdown lists')
        pg.screenshot(path=os.path.join(OUT, 'notes.png'))
        ctx.close()
        # ---- phone ----
        ctx = b.new_context(viewport={'width': 390, 'height': 844}); ctx.route('https://api.github.com/**', api); ctx.add_init_script(INIT)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://localhost:8765/'); pg.wait_for_timeout(1500)
        check(pg.locator('.abody').count() == 0, 'stacked layout starts collapsed')
        check(pg.locator('.desk .area').count() == 8, 'phone retains all eight stacked area headers')
        for area in ['notes','holding','lists','github','done']:
            pg.click(f'.aname[data-focus={area}]')
            check(pg.locator(f'.area[data-drop={area}] .abody').is_visible(), f'phone can expand {area}')
            pg.click(f'.area[data-drop={area}] .expand')
            check(pg.locator(f'.area.focus[data-drop={area}]').is_visible(), f'phone can focus {area}')
            pg.click('[data-act=unfocus]')
            pg.click(f'.aname[data-focus={area}]')
        check(pg.locator('header [data-drop=bin]').is_visible(), 'phone retains header bin')
        pg.screenshot(path=os.path.join(OUT,'review-phone-headers.png'),full_page=True)

        check(pg.locator('[data-act=collapseall]').count() == 0, 'mobile layout should not show Collapse all')
        pg.evaluate("ui.filtersOpen = true; render()")
        toolbar_y = [pg.locator(s).bounding_box()['y'] for s in ['[data-filter=all]', '#groupBy', '#sortBy']]
        check(max(toolbar_y) - min(toolbar_y) < 2, 'Filter, Group and Sort should fit on one phone toolbar line')
        pg.screenshot(path=os.path.join(OUT, 'phone-toolbar.png'))
        pg.evaluate("data.bin.push({id:'b1',title:'A deleted item with a useful title',binnedAt:'2026-12-03T09:00:00Z'}); render()")
        pg.click('header [data-act=openbin]'); pg.wait_for_timeout(100)
        check(pg.locator('.binitem .body').first.bounding_box()['width'] > 250, 'Bin title should retain usable width on a phone')
        pg.screenshot(path=os.path.join(OUT, 'phone-bin.png'))
        pg.click('.binmodal [data-b=close]')
        pg.click('.aname[data-focus=tasks]'); pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(OUT, 'phone.png'))
        ctx.close(); b.close()
finally:
    srv.terminate()
json.loads(store['content'])  # saved file must still be valid JSON
print('saves:', store['puts'])
if errs or fails:
    print('PAGE ERRORS:', errs); print('FAILED:', fails); sys.exit(1)
print('OK')
