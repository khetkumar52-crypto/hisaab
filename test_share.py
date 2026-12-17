import sys, threading, http.server, socketserver, io, json
from playwright.sync_api import sync_playwright
DIR='/workspace/hisaab'; PORT=8907
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=DIR,**kw)
    def log_message(self,*a): pass
socketserver.TCPServer.allow_reuse_address=True
httpd=socketserver.TCPServer(('127.0.0.1',PORT),H)
threading.Thread(target=httpd.serve_forever,daemon=True).start()
R=[]
def check(n,ok,x=''):
    R.append(ok); print(('PASS ' if ok else 'FAIL ')+n+((' | '+str(x)[:140]) if x else ''))
with sync_playwright() as p:
    b=p.chromium.launch(args=['--no-sandbox'])
    ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,accept_downloads=True)
    pg=ctx.new_page()
    errs=[]
    pg.on('pageerror',lambda e:errs.append('PAGE:'+str(e)[:160]))
    pg.on('console',lambda m:errs.append('CON:'+m.text[:160]) if m.type=='error' else None)
    pg.goto(f'http://127.0.0.1:{PORT}/index.html',wait_until='networkidle')
    pg.get_by_role('button',name='Load demo data').first.click(); pg.wait_for_timeout(600)
    pg.locator('nav.tabs button[data-tab="jars"]').click(); pg.wait_for_timeout(400)
    check('S1 share button visible in Jars', pg.get_by_role('button',name='Share my jars').first.is_visible(), '')
    # both languages render
    check('S1b urdu label exists', pg.evaluate("I18N.ur.shareJars.length>0"), pg.evaluate("I18N.ur.shareJars"))
    with pg.expect_download() as dl:
        pg.get_by_role('button',name='Share my jars').first.click()
        pg.wait_for_timeout(500)
    d=dl.value
    path='/workspace/hisaab/shots/my-jars-test.png'
    d.save_as(path)
    check('S2 download fired + saved', True, path)
    check('S3 no js errors', not errs, errs[:3])
    b.close()
from PIL import Image
im=Image.open('/workspace/hisaab/shots/my-jars-test.png').convert('RGB')
px=list(im.getdata()); n=len(px)
bright=sum(1 for c in px if c!=(11,15,26))/n
teal=sum(1 for c in px if c[1]>140 and c[2]>120 and c[0]<120)/n
check('S4 card is 1080x1440', im.size==(1080,1440), im.size)
check('S5 card not blank', 0.05<bright<0.98, 'brightfrac=%.3f'%bright)
check('S6 teal accents present', teal>0.002, 'tealfrac=%.4f'%teal)
im.save('/workspace/hisaab/shots/my-jars-test.png')
print('DONE', all(R))
