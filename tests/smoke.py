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
fixture = json.load(open(os.path.join(ROOT, 'tests', 'fixture.json')))
fixture['settings']['resurface'] = {'date':'2026-12-04','id':'g1'}
raw = json.dumps(fixture)
store = {'content': raw, 'sha': hashlib.sha1(raw.encode()).hexdigest(), 'puts': 0}

def api(route, req):
    if req.method == 'GET':
        return route.fulfill(status=200, content_type='application/json',
            body=json.dumps({'content': base64.b64encode(store['content'].encode()).decode(), 'sha': store['sha']}))
    if store.pop('conflict_once', False):
        fresh = json.loads(store['content']); fresh['settings']['externalChange'] = 'kept'
        store['content'] = json.dumps(fresh); store['sha'] = hashlib.sha1(store['content'].encode()).hexdigest()
        return route.fulfill(status=409, body='{}')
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
FIXTURE_TIME = '2026-12-04T15:00:00Z'
FREEZE_BOWL = '.fishbowl * {animation-play-state:paused !important}'
errs, fails = [], []
def accept_dialog(d): d.accept()
def check(cond, msg):
    if not cond: fails.append(msg)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '-d', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        chromium = shutil.which('chromium') or shutil.which('chromium-browser')
        b = p.chromium.launch(executable_path=chromium) if chromium else p.chromium.launch()
        # ---- desktop ----
        ctx = b.new_context(viewport={'width': 1500, 'height': 880}, timezone_id='UTC'); ctx.route('https://api.github.com/**', api); ctx.add_init_script(INIT)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', accept_dialog)
        pg.clock.set_fixed_time(FIXTURE_TIME)
        pg.goto('http://localhost:8765/v1/'); pg.wait_for_timeout(1500)
        blank_snapshot = pg.evaluate('JSON.stringify(data)')
        pg.evaluate("data=emptyData();ui.focusArea='notes';ui.bookTab='scratch';render()")
        pg.click('[data-act=newnote]'); pg.click('#note_body'); pg.keyboard.type('First note in a new list'); pg.wait_for_timeout(800)
        check(pg.evaluate("data.notes.library.items.some(n=>n.kind==='scratch'&&n.body.includes('First note in a new list'))"), 'notebook works with a brand-new empty data file')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));ui.focusArea=null;saveUi();render()}",blank_snapshot)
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
        desk_bowl = '.scene-object[data-focus=done]'
        check(pg.locator(f'{desk_bowl} .bowl-fish').count() == 11, 'the desk bowl includes all 14-day completions, repeat occurrences and the Quick ones bonus')
        pg.click(desk_bowl)
        done = pg.locator('.area.focus[data-drop=done]')
        fish = done.locator('.bowl-fish')
        check(done.is_visible() and fish.count() == 11, 'clicking the desk bowl opens the larger Done bowl')
        check(fish.filter(has_text='Check meter').count() == 0, 'completions outside the window have swum off')
        check(fish.filter(has_text='File receipt').locator('.bowl-retire').count() == 1, 'the oldest visible fish fades and swims off')
        check(fish.filter(has_text='Weekly timesheet').count() == 3, 'each recent repeat completion gets a fish')
        check(fish.filter(has_text='Quick ones cleared').get_attribute('data-kind') == 'angelfish', 'a recorded Quick ones batch gets a rare fish')
        for title, size, kind, color in [('Reconcile accounts', 'large', 'golden', '#278565'),
                                          ('Review subscription', 'medium', 'striped', '#bb426e'),
                                          ('File receipt', 'small', 'regular', '#236bb0')]:
            entry = fish.filter(has_text=title)
            check(entry.get_attribute('data-size') == size and entry.get_attribute('data-kind') == kind
                  and entry.locator('.bowl-body').get_attribute('fill') == color, f'{title} fish has the expected size, type and company colour')
            check('2026' in entry.locator('title').text_content(), 'fish hover title includes the date')
        check(done.locator('.done-stats dd').all_text_contents() == ['1', '6'], 'Done counts include repeats but exclude Quick ones bonus fish')
        check(done.locator('.done-bar').count() == 14 and done.locator('.done-bar').last.get_attribute('data-count') == '1', '14-day strip includes today')
        check(done.locator('.bowl-decoration[data-date="2026-11-05"]').count() == 1
              and done.locator('.bowl-decoration[data-date="2026-10-31"]').count() == 0, 'decorations last 30 days')
        swim = fish.first.locator('.bowl-swim')
        check(swim.evaluate("el => getComputedStyle(el).animationName") == 'bowl-swim', 'motion is enabled by default')
        pg.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
        check(swim.evaluate("el => getComputedStyle(el).animationPlayState") == 'paused', 'fish pause while the tab is hidden')
        pg.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        check(swim.evaluate("el => getComputedStyle(el).animationPlayState") == 'running', 'fish resume when the tab is visible')
        pg.emulate_media(reduced_motion='reduce')
        check(done.locator('.fishbowl').evaluate("el => el.getAnimations({subtree:true}).length") == 0, 'reduced motion stops all bowl animations')
        pg.emulate_media(reduced_motion='no-preference')
        pg.clock.set_fixed_time('2026-12-05T00:01:00Z')
        pg.evaluate('refreshBowlDay()')
        check(fish.filter(has_text='File receipt').count() == 0, 'a fish retires when the local date rolls over')
        check(done.locator('.bowl-decoration[data-date="2026-11-05"]').count() == 0, 'a decoration expires on day 30')
        pg.clock.set_fixed_time('2027-01-05T15:00:00Z')
        pg.evaluate('refreshBowlDay()')
        check(done.locator('.bowl-snail').count() == 1 and fish.count() == 0, 'a calm bowl keeps its snail')
        pg.clock.set_fixed_time(FIXTURE_TIME)
        pg.evaluate('refreshBowlDay()')
        pg.keyboard.press('Escape')
        drag(pg, '[data-drop=tasks] .item:has-text("Finish pricing pack")', desk_bowl)
        check(pg.locator(f'{desk_bowl} .bowl-fish').count() == 12
              and pg.locator(f'{desk_bowl} .bowl-plop').count() == 1, 'dropping a task in the bowl adds a new fish with a plop')
        pg.get_by_role('button', name='Undo', exact=True).click()
        check(pg.locator(f'{desk_bowl} .bowl-fish').count() == 11, 'undo removes the completion fish')
        pg.wait_for_function("document.querySelector('#status').textContent === 'Saved'")
        for width,height in [(1500,880),(1250,760),(1920,960)]:
            pg.set_viewport_size({'width':width,'height':height})
            for theme in ['pixel','classic']:
                for mode in ['light','dark']:
                    pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;render();document.querySelectorAll('.abody').forEach(e=>e.scrollTop=0)}",theme)
                    check(pg.evaluate('document.documentElement.scrollHeight <= innerHeight && document.documentElement.scrollWidth <= innerWidth'), f'{theme} {mode} desk fits {width}x{height}')
                    check(pg.locator('[data-drop=tasks] .hsec .item').evaluate_all("rows=>rows.some(r=>{const b=r.getBoundingClientRect(),a=r.closest('.abody').getBoundingClientRect();return b.top>=a.top && b.bottom<=a.bottom})"), f'{theme} {mode} actual task row visible without scrolling at {width}x{height}')
                    pg.screenshot(path=os.path.join(OUT,f'review-desktop-{width}-{theme}-{mode}.png'))
                    if width == 1500:
                        pg.click(desk_bowl)
                        check(done.locator('.done-bar').last.bounding_box()['height'] > 20, '14-day strip draws a scaled bar')
                        pg.screenshot(path=os.path.join(OUT, f'fishbowl-{theme}-{mode}.png'), style=FREEZE_BOWL)
                        pg.keyboard.press('Escape')
        pg.set_viewport_size({'width':1500,'height':880}); pg.emulate_media(color_scheme='light'); pg.evaluate("ui.theme='pixel';render()")

        for key in ['notes','lists','holding','github','reminders','done']:
            pg.click(f'.scene-object[data-focus={key}]')
            target = 'notes' if key=='lists' else key
            check(pg.locator(f'.area.focus[data-drop={target}]').is_visible(), f'scene opens {key}')
            pg.keyboard.press('Escape')
        drop_snapshot = pg.evaluate('JSON.stringify(data)')
        for key in ['notes','lists','holding','github','reminders','done','bin']:
            drag(pg, '[data-drop=tasks] .item[data-id=t2]', f'.scene-object[data-drop={key}]')
            if key=='notes': check(pg.evaluate("data.notes.library.items.some(n=>n.kind==='scratch'&&n.body.includes('Reply to client email'))"), 'Notebook drop copies to Scratch')
            elif key=='bin': check(pg.evaluate("data.bin.some(i=>i.id==='t2')"), 'Bin object accepts drops')
            elif key=='done': check(pg.evaluate("byId('t2').done"), 'Fishbowl object accepts completion drops')
            elif key=='github': check(pg.evaluate("byId('t2').ai"), 'Monitor object accepts AI drops')
            else: check(pg.evaluate("([key,type])=>byId('t2').type===type", [key,{'lists':'list','holding':'holding','reminders':'reminder'}[key]]), f'{key} object accepts drops')
            pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}",drop_snapshot)
        check(pg.locator('[data-drop=reminders] .agenda-group h3').all_text_contents() == ['Today','Tomorrow','This week','Later'], 'agenda groups reminders in order')
        check(pg.locator('[data-drop=reminders] .agenda-entry:has(.item[data-id=r-today]) time').inner_text() == '14:30', 'agenda exposes time on collapsed reminders')
        check('Overdue' in pg.locator('[data-drop=reminders] .agenda-entry:has(.item[data-id=r-overdue]) time').inner_text(), 'overdue reminders remain visible in Today')
        check(pg.locator('.quick-strip .chk.co').count() == 3, 'quick tasks use company-coloured row checkboxes')
        check(pg.locator('.alternatives button').first.evaluate("e=>getComputedStyle(e).textTransform") == 'none', 'alternative task titles keep body case')
        check(pg.locator('.quick-strip [data-choose=start]').first.evaluate("e=>getComputedStyle(e).fontFamily.includes('VT323')"), 'quick task titles use body font')
        check(pg.locator('.hero').count() == 1, 'desk shows next-task hero')
        check(pg.locator('.alternatives button').count() == 2, 'hero has two alternatives')
        check(pg.locator('.quick-strip > div').count() == 3, 'three quick tasks on desk')
        check(pg.evaluate("companyBalance(byId('t1')).points > companyBalance(byId('t2')).points"), 'dated company completions change balance')
        check(pg.evaluate("(() => {const a={...byId('t1'),id:'balance-a',priority:'med',due:null,when:null,created:nowIso()},b={...a,id:'balance-b',company:'CSV'};return score(a)>score(b) && whyText(a).includes(\"hasn't had attention\");})()"), 'balance changes score ordering and reason for otherwise equal tasks')
        task_order = lambda: pg.locator('[data-drop=tasks] .hsec .item').evaluate_all('(rows)=>rows.map(r=>r.dataset.id)')
        check(task_order().index('q1') < task_order().index('q2'), 'neglected ZQN fixture task appears before Personal')
        balance_snapshot = pg.evaluate('JSON.stringify(data)')
        pg.evaluate("byId('dz').doneAt=nowIso(); data.items.filter(i=>i.type==='task' && (!i.company || i.company==='Personal')).forEach(i=>{i.touched='2026-11-20T09:00:00Z';if(i.doneAt)i.doneAt='2026-11-20T09:00:00Z'}); render()")
        check(task_order().index('q2') < task_order().index('q1'), 'changing company attention visibly reverses equal fixture tasks')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", balance_snapshot)
        check(pg.locator('.item[data-id=t2] .f-kind[title=email]').count() == 1, 'email kind guessed on collapsed row')
        pg.click('.hero [data-choose=start]'); check(pg.locator('.drawer').count() == 1, 'Start opens editor'); pg.click('[data-e=close]')
        original = pg.evaluate('JSON.stringify(data)')
        hero_id = pg.locator('.hero [data-choose=skip]').get_attribute('data-id')
        pg.click('.hero [data-choose=skip]')
        check(pg.evaluate("id => {const x=byId(id); return x.touched && x.nudge===-1 && !x.downs && !x.letgo}", hero_id), 'Skip soft nudges without Let go')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", original)
        hero_id = pg.locator('.hero [data-choose=tomorrow]').get_attribute('data-id'); pg.click('.hero [data-choose=tomorrow]')
        check(pg.evaluate("id=>byId(id).park.until===addDays(today(),1)", hero_id), 'Not today parks until tomorrow')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", original)
        hero_id = pg.locator('.hero [data-choose=done]').get_attribute('data-id'); pg.click('.hero [data-choose=done]')
        check(pg.evaluate('id=>byId(id).done', hero_id), 'hero Done completes task')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", original)
        for k in range(3): pg.locator('.quick-strip [data-choose=quickdone]').first.click()
        check(pg.locator('.toast').text_content() == '✦ Quick ones cleared! ✦', 'clearing quick batch celebrates')
        check(pg.evaluate('data.settings.quickRewards.length') == 2, 'quick batch records one new fishbowl reward')
        quick_fish = pg.locator(f'{desk_bowl} .bowl-fish[data-kind=angelfish]').filter(has_text='Quick ones cleared')
        check(quick_fish.count() == 2 and quick_fish.locator('.bowl-plop').count() == 1, 'completing the Quick ones batch adds a bonus fish with a plop')
        pg.evaluate("""() => {
          const x=byId('q1'); x.done=false;x.repeat={freq:'day',interval:1,from:'due'};x.due=today();x.history=Array(50).fill('2026-12-03');
          data.settings.quickBatch={id:'repeat-batch',date:today(),ids:['q1'],completedIds:[]};data.settings.quickRewards=[];
          completeItem('q1');completeItem('q1');
        }""")
        check(pg.evaluate("data.settings.quickRewards.length===1 && !byId('q1').done && byId('q1').history.length===50"), 'repeating quick task celebrates once even with capped history')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", original)
        pg.click('[data-act=settings]')
        # All existing dialogs accept by default; replace for a named area.
        pg.remove_listener('dialog', accept_dialog); pg.once('dialog', lambda d: d.accept('Test area'))
        pg.click('[data-s=addarea]'); pg.on('dialog', accept_dialog)
        pg.select_option('[data-s=areacompany][data-area="Test area"]', 'CSV')
        pg.locator('[data-s=areacolor][data-area="Test area"]').evaluate("e=>{e.value='#123456';e.dispatchEvent(new Event('change',{bubbles:true}))}")
        check(pg.evaluate("data.settings.areas.some(a=>a.name==='Test area' && a.company==='CSV' && a.color==='#123456')"), 'create area with company and colour')
        pg.click('[data-s=close]')
        pg.click('[data-act=add]:visible'); pg.fill('#a_title', 'Send test form @CSV !med ~2 &Pricing'); pg.click('[data-type=task]')
        pg.select_option('#a_kind', 'form'); pg.select_option('#a_area', 'Test area'); pg.click('[data-go=add]')
        added = pg.evaluate("data.items.find(i=>i.title==='Send test form').id")
        check(pg.evaluate("id=>byId(id).kind==='form' && byId(id).area==='Pricing'", added), 'Add kind override and area shorthand')
        pg.evaluate('id=>openEditor(id)', added); pg.select_option('#e_kind','call'); pg.select_option('#e_area','Test area'); pg.click('[data-e=save]')
        check(pg.locator(f'.item[data-id="{added}"] .f-kind[title=call]').count() == 1, 'editor overrides guessed kind')
        pg.wait_for_timeout(1200)
        store['conflict_once'] = True
        pg.evaluate('id=>openEditor(id)', added); pg.select_option('#e_kind','none'); pg.click('[data-e=save]')
        check(pg.locator(f'.item[data-id="{added}"] .f-kind').count() == 0, 'None disables guessed kind')
        pg.wait_for_timeout(2200)
        saved = json.loads(store['content'])
        check(saved['settings'].get('externalChange') == 'kept' and next(x for x in saved['items'] if x['id']==added)['kind']=='none', '409 replay preserves other-device changes and kind override')
        pg.select_option('#groupBy','area')
        check(pg.locator('.hsec:has-text("Test area") .item').count() == 1, 'Tasks groups assigned items by Area')
        check(pg.locator('.hsec:has-text("Noise") .area-summary').inner_text() == '0 open · stalled', 'empty area is stalled')
        check('Next:' in pg.locator('.hsec:has-text("Test area") .area-summary').inner_text(), 'active area shows next action')
        pg.evaluate("ui.focusArea='tasks';render()")
        pg.locator('.area[data-drop=tasks] .abody').evaluate('e=>e.scrollTop=500')
        pg.screenshot(path=os.path.join(OUT,'areas.png'), style='.toast{visibility:hidden}')
        pg.evaluate("ui.focusArea=null;render()")
        pg.evaluate("mutate(d=>{d.items.filter(i=>i.area==='Test area').forEach(i=>i.touched='2026-10-01')},'test stale area')")
        check('stalled' in pg.locator('.hsec:has-text("Test area") .area-summary').inner_text(), 'untouched area is stalled after 14 days')
        pg.click('[data-act=settings]')
        pg.remove_listener('dialog', accept_dialog); pg.once('dialog', lambda d: d.accept('Renamed area'))
        pg.click('[data-s=renarea][data-area="Test area"]'); pg.on('dialog', accept_dialog)
        check(pg.evaluate("id=>byId(id).area==='Renamed area'", added), 'rename updates area references')
        pg.click('[data-s=delarea][data-area="Renamed area"]')
        check(pg.evaluate("id=>!byId(id).area && !data.settings.areas.some(a=>a.name==='Renamed area')", added), 'remove clears area references')
        pg.click('[data-s=close]')
        pg.evaluate("raw=>{data=normalise(JSON.parse(raw));render()}", original)
        pg.select_option('#groupBy','none')
        for theme in ['pixel','classic']:
            for mode in ['light','dark']:
                pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;render();document.querySelectorAll('.abody').forEach(e=>e.scrollTop=0);document.querySelector('.toast')?.remove()}",theme)
                check(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'{theme} {mode} desktop has no horizontal overflow')
                pg.screenshot(path=os.path.join(OUT,f'desktop-{theme}-{mode}.png'))
        pg.emulate_media(color_scheme='light'); pg.evaluate("ui.theme='pixel';render()")
        for width in [1250,1920]:
            pg.set_viewport_size({'width':width,'height':880}); pg.wait_for_timeout(150)
            check(pg.evaluate('document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight'), f'desk fits at {width}px')
            pg.screenshot(path=os.path.join(OUT,f'desktop-{width}.png'))
        pg.set_viewport_size({'width':1500,'height':880})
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
        check(pg.locator('.book [data-book-tab=lists][aria-pressed=true]').count() == 1 and pg.locator('.book .item .chk').count() == 1, 'Books opens tickable Lists inside notebook')
        pg.click('[data-act=add]:visible'); pg.click('[data-type=list]'); pg.wait_for_timeout(100)
        check(pg.locator('#a_due, #a_time, #a_size, [data-ai]').count() == 0, 'Adding a list should omit task scheduling and status fields')
        pg.click('[data-go=cancel]')
        pg.click('.item .title'); pg.click('.item [data-act=open]'); pg.wait_for_timeout(100)
        check(pg.locator('#e_company, #e_prio, #e_size, #e_due, #e_time, #e_rfreq, #e_park, #e_pwait, #e_ai').count() == 0, 'Editing a list should omit task-only fields')
        pg.click('[data-e=close]')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        pg.click('.desk-scene [data-focus=notes]'); pg.wait_for_timeout(200)
        pg.evaluate("window.copied=[];Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{window.copied.push(text)}}})")
        pg.click('[data-book-tab=scratch]')
        check(pg.locator('.note-title-row:has-text("Scratch")').count()==1, 'legacy scratch migrated into a Scratch note')
        tools = lambda: pg.locator('.note-tools button').evaluate_all('bs=>bs.map(b=>b.dataset.act||b.dataset.noteFormat).join(",")')
        same = None
        for kind in ['scratch','snippets','details','docs']:
            pg.click(f'[data-book-tab={kind}]')
            if kind=='details': check(pg.locator('.details-warning').count()==1, 'details show plain-text warning once'); pg.click('[data-act=detailswarning]')
            pg.click('[data-act=newnote]'); pg.fill('#note_title', f'{kind} title'); pg.click('#note_body'); pg.keyboard.type(f'{kind} body'); pg.wait_for_timeout(800)
            check(pg.evaluate(f"data.notes.library.items.some(n=>n.kind==='{kind}'&&n.title==='{kind} title'&&n.body.includes('{kind} body'))"), f'{kind} new note saves into its own type')
            check(pg.locator('.note-title-row').evaluate_all('rs=>rs.map(r=>r.textContent)').count(f'docs title')==(1 if kind=='docs' else 0), f'{kind} list only shows its own type')
            t = tools(); check(same in (None, t), f'{kind} has the same tools as the other note types'); same = t
        # typing, pausing, typing must keep the caret where it was
        pg.click('[data-book-tab=snippets]'); pg.click('.note-title-row:has-text("snippets title")'); pg.click('#note_body'); pg.keyboard.press('End')
        pg.keyboard.type(' one'); pg.wait_for_timeout(1500); pg.keyboard.type(' two'); pg.wait_for_timeout(1500); pg.keyboard.type(' three'); pg.wait_for_timeout(900)
        check(pg.locator('#note_body').inner_text().strip()=='snippets body one two three', 'caret stays put when typing pauses: '+pg.locator('#note_body').inner_text())
        pg.keyboard.type('/'); check(pg.locator('#a_title').count()==0 and '/' in pg.locator('#note_body').inner_text(), 'typing / in a note does not open Add')
        pg.click('[data-act=copynote]'); check(pg.evaluate("copied.at(-1)").startswith('snippets body one two three'), 'Copy copies the open note as plain text')
        pg.click('.note-row:has-text("snippets title") [data-note-copy]'); check(pg.evaluate("copied.at(-1)").startswith('snippets body one'), 'list copy button copies a note')
        pg.click('[data-act=closenote]'); check(pg.locator('#note_body').count()==0 and pg.locator('.note-empty').count()==1, 'Close closes the open note')
        pg.click('[data-book-tab=docs]'); pg.click('[data-book-tab=snippets]'); check(pg.locator('#note_body').count()==0, 'closed note stays closed')
        pg.click('.note-title-row:has-text("snippets title")'); pg.click('[data-act=deletenote]')
        check(pg.evaluate("!data.notes.library.items.some(n=>n.title==='snippets title')"), 'Delete removes the note')
        pg.click('.toast button'); check(pg.evaluate("data.notes.library.items.some(n=>n.title==='snippets title')"), 'Undo restores a deleted note')
        pg.click('[data-act=noteside]'); check(pg.locator('.note-side').count()==0, 'notes list can be hidden')
        pg.click('[data-book-tab=docs]'); check(pg.locator('.note-side').count()==0, 'hidden list stays hidden across types')
        pg.click('[data-act=noteside]'); check(pg.locator('.note-side').count()==1, 'notes list can be shown again')
        pg.wait_for_timeout(1500)
        store['conflict_once']=True
        pg.click('[data-book-tab=snippets]'); pg.click('[data-act=newnote]'); pg.fill('#note_title','Replay snippet'); pg.wait_for_timeout(2400)
        check(sum(n['title']=='Replay snippet' for n in json.loads(store['content'])['notes']['library']['items'])==1, 'note creation survives 409 replay without duplicates')
        pg.screenshot(path=os.path.join(OUT,'notebook-snippets.png'))
        pg.click('[data-book-tab=scratch]'); pg.click('[data-book-tab=details]'); check(pg.locator('.details-warning').count()==0, 'acknowledged warning stays dismissed')
        pg.click('[data-book-tab=lists]'); pg.click('.book .item[data-id=l1] .chk'); check(pg.evaluate("byId('l1').done"), 'notebook Lists can tick items'); pg.click('.book .item[data-id=l1] .chk')
        pg.click('[data-act=addbooklist]'); pg.fill('#a_title','Packing example'); pg.click('[data-go=add]')
        check(pg.evaluate("data.items.some(i=>i.type==='list'&&i.title==='Packing example')"), 'Lists add creates unscheduled list item')
        pg.wait_for_timeout(1600); pg.reload(); pg.wait_for_timeout(1200)
        check(pg.locator('[data-book-tab=lists][aria-pressed=true]').count()==1, 'notebook tab persists across reload')
        check(pg.evaluate("['scratch','snippets','details','docs'].every(k=>data.notes.library.items.some(n=>n.kind===k&&n.title===k+' title'))"), 'new notebook data persists through mocked API reload')
        for tab in ['scratch','snippets','details','docs','lists']:
            pg.click(f'[data-book-tab={tab}]')
            check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth && document.documentElement.scrollHeight<=innerHeight'), f'notebook {tab} fits desktop')
            pg.screenshot(path=os.path.join(OUT,f'notebook-{tab}.png'))
        pg.click('[data-book-tab=docs]')
        pg.locator('.legacy-doc').first.locator('summary').click()
        check(pg.locator('.legacy-doc h1:has-text("Legacy long term")').count()==1, 'Docs retains and renders legacy Markdown')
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
        pg.set_viewport_size({'width':1250,'height':760})
        for theme in ['pixel','classic']:
            for mode in ['light','dark']:
                pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;ui.bookTab='snippets';render()}",theme)
                check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth && document.documentElement.scrollHeight<=innerHeight'), f'notebook {theme} {mode} fits 1250x760')
                pg.screenshot(path=os.path.join(OUT,f'notebook-{theme}-{mode}.png'))
        ctx.close()
        # ---- phone ----
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, timezone_id='UTC'); ctx.route('https://api.github.com/**', api); ctx.add_init_script(INIT)
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.clock.set_fixed_time(FIXTURE_TIME)
        pg.goto('http://localhost:8765/v1/'); pg.wait_for_timeout(1500)
        check(pg.locator('.abody').count() == 0, 'stacked layout starts collapsed')
        check(pg.locator('.desk .area').count() == 8, 'phone retains all eight stacked area headers')
        for area in ['notes','holding','github','done']:
            pg.click(f'.aname[data-focus={area}]')
            check(pg.locator(f'.area[data-drop={area}] .abody').is_visible(), f'phone can expand {area}')
            pg.click(f'.area[data-drop={area}] .expand')
            check(pg.locator(f'.area.focus[data-drop={area}]').is_visible(), f'phone can focus {area}')
            if area == 'done':
                check(pg.locator('.area.focus[data-drop=done] .fishbowl').is_visible(), 'phone Done shows its bowl')
                check(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Done fits the phone width')
                pg.screenshot(path=os.path.join(OUT, 'fishbowl-phone.png'), full_page=True, style=FREEZE_BOWL)
            pg.click('[data-act=unfocus]')
            pg.click(f'.aname[data-focus={area}]')
        check(pg.locator('.mobile-capture [data-capture]').count()==3, 'phone has three capture buttons')
        check(pg.locator('.mobile-glance>section').first.locator('.item').count()==3, 'phone shows next three tasks')
        check(pg.locator('.mobile-glance .item[data-id=r-today]').count()==1, 'phone shows today reminders')
        for kind,text in [('note','Phone note'),('holding','Phone holding'),('ai','Phone AI idea')]:
            pg.click(f'[data-capture={kind}]'); check(pg.locator('#capture_text').evaluate('e=>e===document.activeElement'), f'{kind} capture focuses text')
            pg.fill('#capture_text',text); pg.press('#capture_text','Enter')
            check(pg.locator('.capture-form').count()==0, f'{kind} saves on Enter')
        check(pg.evaluate("data.notes.library.items.filter(n=>n.kind==='scratch').some(n=>noteText(n.body)==='Phone note')"), 'Note capture appends Scratch')
        check(pg.evaluate("data.items.some(i=>i.title==='Phone holding'&&i.type==='holding'&&!i.ai)"), 'Holding capture creates Holding item')
        check(pg.evaluate("data.items.some(i=>i.title==='Phone AI idea'&&i.type==='holding'&&i.ai&&i.aiStatus==='ready')"), 'AI capture creates ready Holding ticket')
        pg.wait_for_timeout(1600); pg.reload(); pg.wait_for_timeout(1200)
        check(pg.evaluate("data.items.some(i=>i.title==='Phone AI idea') && data.notes.library.items.filter(n=>n.kind==='scratch').some(n=>noteText(n.body)==='Phone note')"), 'phone captures persist')
        for theme in ['pixel','classic']:
            for mode in ['light','dark']:
                pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;render()}",theme)
                check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'),f'mobile capture {theme} {mode} fits')
                pg.screenshot(path=os.path.join(OUT,f'mobile-capture-{theme}-{mode}.png'),full_page=True)
        pg.emulate_media(color_scheme='light');pg.evaluate("ui.theme='pixel';render()")
        pg.screenshot(path=os.path.join(OUT,'mobile-capture.png'),full_page=True)
        for key in ['notes','lists','holding','github','reminders','done']:
            pg.click(f'.mobile-launchers [data-focus={key}]'); target='notes' if key=='lists' else key
            check(pg.locator(f'.area.focus[data-drop={target}]').is_visible(), f'mobile launcher opens {key}')
            if key=='notes':
                pg.click('[data-book-tab=details]'); pg.screenshot(path=os.path.join(OUT,'phone-notebook.png'),full_page=True)
                check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'phone notebook fits width')
            pg.click('[data-act=unfocus]')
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
        check(pg.locator('.hero').count() == 1 and pg.locator('.quick-strip').count() == 1, 'phone shows hero and quick strip')
        for theme in ['pixel','classic']:
            for mode in ['light','dark']:
                pg.emulate_media(color_scheme=mode); pg.evaluate("theme=>{ui.theme=theme;render();document.querySelectorAll('.abody').forEach(e=>e.scrollTop=0);document.querySelector('.toast')?.remove()}",theme)
                check(pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'{theme} {mode} phone has no horizontal overflow')
                pg.screenshot(path=os.path.join(OUT,f'phone-{theme}-{mode}.png'), full_page=True)
        pg.screenshot(path=os.path.join(OUT, 'phone.png'))
        ctx.close(); b.close()
finally:
    srv.terminate()
json.loads(store['content'])  # saved file must still be valid JSON
print('saves:', store['puts'])
if errs or fails:
    print('PAGE ERRORS:', errs); print('FAILED:', fails); sys.exit(1)
print('OK')
