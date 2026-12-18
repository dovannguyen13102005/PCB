"""Capture real states of the local PCB Vision app at 2x, using a temporary Edge profile."""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / "demo" / "work"
OUT = WORK / "shots"
OUT.mkdir(exist_ok=True, parents=True)
FIRST = next((PROJECT / 'assets' / 'samples').glob("*1_E*.jpg"))
meta = {'dpr': 2}


def capture(page):
    q = page.locator
    wait = page.wait_for_timeout

    def park():
        page.mouse.move(17, 130)

    def box(key, node):
        b = (q(node) if isinstance(node, str) else node).bounding_box()
        meta[key] = [round(b[k], 2) for k in ('x','y','width','height')]

    def save(name, h=970, pause=250):
        wait(pause)
        page.screenshot(path=OUT / (name + '.png'), clip={'x':0,'y':0,'width':1440,'height':h})
        print(name,flush=True)

    def hero_at(ms):
        q('.studio').evaluate("""(app,ms) => {
            for (const node of app.querySelectorAll('.laser,.etch,.status i')) {
                for(const a of node.getAnimations()){a.pause(); a.currentTime=ms;}
            }
        }""",ms)

    page.set_default_timeout(15000)
    page.goto('http://127.0.0.1:8501/')
    q('#drop').wait_for(timeout=45000)
    page.evaluate("document.fonts.ready")
    for selector in ('#macro','#daylight'):
        q(selector).evaluate('e=>e.decode()')
    park()
    wait(1750)
    hero_at(1000)
    for s in ['#drop','.drop .cta','#daylight','.appearance','[data-theme-choice=light]','#conf','#whole','#tiled','.config','.samples','.hero','.optics']:
        box(s,s)
    save('home')
    q('[data-theme-choice=light]').click()
    page.wait_for_function("document.documentElement.dataset.pcbTheme === 'light' && !document.documentElement.hasAttribute('data-pcb-reveal')")
    park()
    hero_at(1000)
    save('light')
    q('.drop .cta').hover()
    save('hover',pause=490)
    with page.expect_file_chooser() as fc:
        q('.drop .cta').click()
    fc.value.set_files({'name':'E_005906.jpg','mimeType':'image/jpeg','buffer':FIRST.read_bytes()})
    park()
    q('#run').wait_for()
    viewer = page.frame_locator('iframe').first
    viewer.locator('#pcbCanvas').wait_for()
    for s in ['#run','.file','.file-head','#name','.threshold','.seg','.file-actions']:
        box(s,s)
    save('preview',pause=900)
    q('#tiled').click()
    park()
    q('.extra').wait_for()
    wait(950)
    for s in ['.extra','#size','#overlap','.mode']:
        box(s,s)
    save('tile')
    q('#whole').click()
    q('.extra').wait_for(state='hidden')
    park()
    wait(850)
    # The value changes by one 5% step in the recorded user journey.
    q('#conf').press('ArrowRight')
    park()
    wait(900)
    assert q('#score').inner_text() == '0.30'
    save('adjusted')
    q('#run').hover()
    save('run')
    q('#run').click()
    park()
    try:
        q('.busy').wait_for(timeout=1200)
        save('busy',pause=40)
    except Exception:
        print('Inference completed without a visible loading plateau.',flush=True)
    q('.metric-band').wait_for(timeout=120000)
    page.set_viewport_size({'width':1440,'height':1900})
    viewer.locator('.defect-item').first.wait_for()
    q('.coordinates').wait_for()
    park()
    wait(1250)
    page.evaluate("document.querySelector('[data-testid=stMain]').scrollTop=0")
    for s in ['.metric-band','.dist-panel','.coordinates','.filters','.section-head','.export-wrap','iframe']:
        box(s,s if s!='.section-head' else '.st-key-results .section-head')
    for i in range(4):
        box(f'metric{i}',q('.metric-cell').nth(i))
    for s in ['#pcbCanvas','#btnFit','#zoomReadout','#stageWrap','.defect-list','[data-mode=compare]','[data-mode=annotated]']:
        box(s,viewer.locator(s))
    for i in range(viewer.locator('.defect-item').count()):
        box(f'row{i}',viewer.locator('.defect-item').nth(i))
    for i in range(3):
        box(f'export{i}',q('[data-testid=stDownloadButton] button').nth(i))
    for code in ['CS','SH','BMFO']:
        box(code,page.get_by_role('button',name=code,exact=True))
    meta['text'] = q('.metric-band').inner_text()
    meta['rows'] = viewer.locator('.defect-list').inner_text()
    meta['table'] = q('.coordinates').inner_text()
    save('result',1900)
    viewer.locator('[data-mode=original]').click()
    park()
    save('original',1120)
    viewer.locator('[data-mode=compare]').click()
    park()
    wait(550)
    box('handle',viewer.locator('#splitHandle'))
    save('compare',1120)
    # Exercise the real comparison slider in both directions.
    b=meta['handle']
    page.mouse.move(b[0]+b[2]/2,b[1]+b[3]/2)
    page.mouse.down()
    for offset in (230,-280):
        page.mouse.move(b[0]+b[2]/2+offset,b[1]+b[3]/2,steps=10)
    page.mouse.up()
    park()
    save('dragged',1120)
    viewer.locator('[data-mode=annotated]').click()
    park()
    wait(350)
    # Sample the viewer's own zoom at 36 points by advancing its animation callback,
    # preserving the real model's boxes, labels and source pixels at each step.
    def animate(node, prefix):
        node.evaluate("""button => {
            const win=button.ownerDocument.defaultView;
            const original = win.requestAnimationFrame;
            let next;
            win.requestAnimationFrame = cb => {next=cb;return 0};
            const clock=win.performance.now();
            button.click();
            win.takeStep = t => {
              if(next) {const step=next;next=null;step(clock+t);}
              if(!next) win.requestAnimationFrame=original;
            };
        }""")
        x,y,w,h=meta['#stageWrap']
        clip={'x':int(x),'y':int(y),'width':round(w),'height':round(h)}
        meta['crop'] = list(clip.values())
        for i in range(1,37):
            node.evaluate('(button,t)=>button.ownerDocument.defaultView.takeStep(t)', i*7.5)
            page.screenshot(path=OUT / f'{prefix}{i:02}.png',clip=clip)
    animate(viewer.locator('.defect-item').nth(1),'focus')
    park()
    save('selected',1120)
    animate(viewer.locator('#btnFit'),'unfocus')
    park()
    save('fit',1120)
    for code,name in [('SH','without_sh'),('BMFO','only_cs')]:
        page.get_by_role('button',name=code,exact=True).click()
        park()
        save(name,1900)
    for i in range(3):
        box(f'filteredExport{i}',q('[data-testid=stDownloadButton] button').nth(i))
    q('[data-testid=stDownloadButton] button').first.hover()
    save('png',1900)
    for i in [0,2]:
        with page.expect_download() as received:
            q('[data-testid=stDownloadButton] button').nth(i).click()
        f=received.value
        meta[f'file{i}']={'name':f.suggested_filename,'size':f.path().stat().st_size}
        if i==2: meta['report']=json.loads(f.path().read_bytes())
        else: f.save_as(WORK / f.suggested_filename)
    (WORK/'scene.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Analysis and exports verified.',flush=True)
    # Revisit the home page and sample the actual animated scanner in each theme.
    page.set_viewport_size({'width':1440,'height':970})
    q('#remove').click()
    q('#drop').wait_for()
    wait(1800)
    for theme in ['light','dark']:
        q('[data-theme-choice='+theme+']').click()
        wait(900)
        park()
        hero_at(1000)
        wait(220)
        for i in range(61):
            hero_at(1000+55*i)
            page.screenshot(path=OUT/f'{theme}_scan_{i:02}.png',clip={'x':883,'y':75,'width':480,'height':292})
        print(theme, 'scan sequence complete',flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge',headless=True)
        page = browser.new_page(viewport={'width':1440,'height':970},device_scale_factor=2,color_scheme='dark')
        try:
            capture(page)
        except Exception:
            print(page.locator('body').inner_text()[:1200])
            page.screenshot(path=OUT/'error.png')
            raise
        finally:
            browser.close()
