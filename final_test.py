import sys, threading, http.server, socketserver, json, time
from playwright.sync_api import sync_playwright
DIR='/workspace/hisaab'; PORT=8903
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=DIR,**kw)
    def log_message(self,*a): pass
socketserver.TCPServer.allow_reuse_address=True
httpd=socketserver.TCPServer(('127.0.0.1',PORT),H)
threading.Thread(target=httpd.serve_forever,daemon=True).start()
R=[]
def check(n,ok,x=''):
    R.append(ok); print(('PASS ' if ok else 'FAIL ')+n+((' | '+str(x)[:140]) if x else ''))
def S(pg): return pg.evaluate("S")

with sync_playwright() as p:
    b=p.chromium.launch(args=['--no-sandbox'])
    ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True)
    pg=ctx.new_page()
    errs=[]
    pg.on('pageerror',lambda e:errs.append('PAGE:'+str(e)[:120]))
    pg.on('console',lambda m:errs.append('CON:'+m.text[:120]) if m.type=='error' else None)
    pg.goto(f'http://127.0.0.1:{PORT}/index.html',wait_until='networkidle')

    # T0 language gate on first open
    check('T0 lang gate shows first', pg.locator('#langGate').is_visible(), '')
    pg.click('#gUr'); pg.wait_for_timeout(400)
    check('T0b urdu welcome after gate', pg.locator('#w_name').count()==1 and pg.evaluate("document.documentElement.dir")=='rtl', 'dir='+str(pg.evaluate("document.documentElement.dir")))
    pg.evaluate("closeSheet()"); pg.wait_for_timeout(200)
    pg.click('#langBtn'); pg.wait_for_timeout(400)
    check('T0c back to english, ltr', pg.evaluate("document.documentElement.dir")=='ltr', 'dir='+str(pg.evaluate("document.documentElement.dir")))
    pg.evaluate("openWelcome()"); pg.wait_for_timeout(300)
    # T1 welcome has NO pin field, nothing stored
    check('T1 welcome has no pin field', pg.locator('#w_pin').count()==0 and pg.evaluate("S.pin") in (None,'',False), 'pin='+str(pg.evaluate("S.pin")))
    pg.fill('#w_name','Boss')
    pg.get_by_role('button',name='Start with my real money').click(); pg.wait_for_timeout(600)
    st=S(pg)
    check('T2 signup ok, no pin yet', st.get('onboarded') and st.get('pin') in (None,'',False) and st.get('name')=='Boss', json.dumps({k:st.get(k) for k in ('name','pin','onboarded')}))
    # T2b PIN now lives in More, not on the welcome screen
    pg.locator('nav.tabs button[data-tab="more"]').click(); pg.wait_for_timeout(300)
    pg.get_by_role('button',name='Add a PIN').first.click(); pg.wait_for_timeout(300)
    pg.fill('#p1','1234'); pg.get_by_role('button',name='Apply').first.click(); pg.wait_for_timeout(400)
    h12=pg.evaluate("hash4('1234')")
    check('T2b pin hashed+stored via More', pg.evaluate("S.pin")==h12, str(pg.evaluate("S.pin")))

    # T3 money validation via UI
    def close_any():
        pg.evaluate("if(document.getElementById('sheet').classList.contains('on'))closeSheet()")
        pg.wait_for_timeout(150)
    def add_money(btn, amount, date=None, note=None):
        pg.evaluate("if(document.getElementById('sheet').classList.contains('on'))closeSheet()")
        pg.wait_for_timeout(200)
        home=pg.get_by_role('button',name='Home').first
        if home.is_visible(): home.click(); pg.wait_for_timeout(300)
        pg.get_by_role('button',name=btn).first.click(); pg.wait_for_timeout(350)
        print('  sheet fields:', pg.evaluate("[...document.querySelectorAll('#panel input')].filter(i=>i.offsetWidth||i.offsetHeight).map(i=>i.id+':'+i.type)"))
        fields=pg.locator('#panel input:visible')
        n=fields.count()
        kinds=pg.evaluate("[...document.querySelectorAll('#panel input')].filter(i=>i.offsetWidth||i.offsetHeight).map(i=>({id:i.id,t:i.type}))")
        for i in range(n):
            f=fields.nth(i); ty=kinds[i]['t']
            if ty in ('number','tel','text') and 'date' not in kinds[i]['id'] and 'note' not in kinds[i]['id'] and 'name' not in kinds[i]['id']:
                f.fill(str(amount))
            elif ty=='date' and date: f.fill(date)
            elif ty in ('text','textarea') and 'note' in kinds[i]['id'] and note is not None: f.fill(note)
        sub=pg.locator('#panel button:visible').last
        sub.click(); pg.wait_for_timeout(450)
    v0=S(pg)['vault']
    add_money('Money came in','1e999')
    check('T3a 1e999 refused', S(pg)['vault']==v0, f"vault={S(pg)['vault']}")
    add_money('Money came in','-500')
    check('T3b negative refused', S(pg)['vault']==v0, f"vault={S(pg)['vault']}")
    add_money('Money came in','Infinity')
    check('T3c Infinity refused', S(pg)['vault']==v0, f"vault={S(pg)['vault']}")

    # T4 date clamps
    import datetime
    today=datetime.date.today()
    fut=(today+datetime.timedelta(days=3)).isoformat(); old=(today-datetime.timedelta(days=90)).isoformat(); d60=(today-datetime.timedelta(days=60)).isoformat()
    add_money('Money came in','2000',fut)
    st=S(pg); pays=st['payments']
    check('T4a future date clamped', all(p['date']<=today.isoformat() for p in pays) and len(pays)==1, json.dumps([p['date'] for p in pays]))
    add_money('Money came in','1000',old)
    pays=S(pg)['payments']
    check('T4b 90d-old clamped to -60d', len(pays)==2 and pays[1]['date']==d60, json.dumps([p['date'] for p in pays]))

    # T5 salary engine: add second-week income
    wk=(today-datetime.timedelta(days=10)).isoformat()
    add_money('Money came in','3000',wk)
    pg.wait_for_timeout(200)
    pg.get_by_role('button',name='Salary').first.click(); pg.wait_for_timeout(500)
    sal=pg.inner_text('#salBig').replace(',','').replace('Rs','').strip()
    eng=pg.evaluate("salarySug(new Date()).salary")
    wks=pg.evaluate("weeklyIncome(S.payments,S.paydayDow,new Date(),8).weeks")
    nz=sum(1 for x in wks if x>0); exp=(round(sum(wks)/8*0.8/10)*10) if nz>=2 else 0
    check('T5 weekly salary = engine = manual', abs(float(sal)-exp)<0.51 and float(sal)==float(eng), f'{sal} vs engine {eng} exp {exp}')
    t1=pg.evaluate("(function(){var now=new Date();var p=[];for(var i=1;i<=4;i++){var d=new Date(now);d.setDate(d.getDate()-7*i);p.push({date:d.toISOString().slice(0,10),amount:400,src:'Cash',note:''});}return suggestSalary(p,'week',5,1,now,80).salary;})()")
    check('T5b weekly synthetic 4x400 = 160', abs(float(t1)-160)<0.51, str(t1))
    jars=S(pg); tot=jars['spend']+jars['vault']+jars['emergency']+jars['reinvest']+jars['fun']
    check('T6 jars sum to income', abs(tot-6000)<0.51, f"sum={tot}")
    sw=jars['sweep']; check('T6b sweep 25/15/10 intact', sw.get('emergency')==25 and sw.get('reinvest')==15 and sw.get('fun')==10, json.dumps(sw))

    # T6c MONTHLY payday engine
    m1=pg.evaluate("""(function(){var p=[];var now=new Date();var d=new Date(now.getFullYear(),now.getMonth()-1,1);p.push({date:d.toISOString().slice(0,10),amount:3000,src:'Cash',note:''});d=new Date(now.getFullYear(),now.getMonth()-2,1);p.push({date:d.toISOString().slice(0,10),amount:3000,src:'Cash',note:''});d=new Date(now.getFullYear(),now.getMonth()-3,1);p.push({date:d.toISOString().slice(0,10),amount:3000,src:'Cash',note:''});var sg=suggestSalary(p,'month',5,1,now,80);return sg.salary;})()""")
    check('T6c monthly salary = 80% of 3mo avg', abs(float(m1)-2400)<0.51, str(m1))
    m2=pg.evaluate("""(function(){var st=JSON.parse(JSON.stringify(S));st.payments=S.payments.concat([{date:new Date(new Date().getFullYear(),new Date().getMonth()-1,3).toISOString().slice(0,10),amount:3000,src:'Cash',note:''}]);st.startDate=new Date(new Date().getFullYear(),new Date().getMonth()-2,1).toISOString().slice(0,10);st.vault=100000;st.salaries=[];st.payCycle='month';st.paydayDom=1;processPaydays(st,new Date());return st.salaries.map(function(s){return s.date;}).join('|');})()""")
    md=m2.split('|') if m2 else []
    check('T6d monthly paydays land on the 1st', len(md)>=1 and all(x.endswith('-01') for x in md), m2)
    pg.evaluate("S.payCycle='week';save()")

    # T6e quick amount chips
    pg.locator('nav.tabs button[data-tab="home"]').click(); pg.wait_for_timeout(300)
    pg.get_by_role('button',name='Money came in').first.click(); pg.wait_for_timeout(400)
    pg.fill('#f_amt','200'); pg.locator('#f_chips button').nth(2).click()
    check('T6e chip adds 1000', pg.input_value('#f_amt')=='1200', pg.input_value('#f_amt'))
    pg.get_by_role('button',name='Save').first.click(); pg.wait_for_timeout(400)
    check('T6f chip-typed amount saved', S(pg)['payments'][-1]['amount']==1200, '')
    # T6g split sliders show rupee preview
    pg.locator('nav.tabs button[data-tab="salary"]').click(); pg.wait_for_timeout(300)
    swtxt=pg.evaluate("document.getElementById('swr_emergency').textContent")
    estg=pg.evaluate("(function(){var s=salarySug(new Date());return Math.round(s.avg*(100-S.safetyPct)/100*S.sweep.emergency/100/10)*10;})()")
    check('T6g split rupee preview', pg.locator('#swr_emergency').count()==1 and 'Rs' in swtxt and str(estg) in swtxt, swtxt+' vs engine '+str(estg))

    # T7 XSS: hostile name + note rendered safe
    pg.evaluate("S.name=\"<img src=x onerror=window.__pwn=1>\";renderAll()")
    pg.get_by_role('button',name='Home').first.click(); pg.wait_for_timeout(300)
    check('T7a name html not executed', not pg.evaluate("window.__pwn"))
    pg.evaluate("S.name='Boss';renderAll()")
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1500)
    nvis=pg.evaluate("[...document.querySelectorAll('input')].filter(i=>i.offsetWidth>0).length")
    print('  after reload: inputs=',nvis,' body=',pg.inner_text('body')[:120].replace(chr(10),' | '))
    lp=pg.locator('#lock_pin')
    if lp.count() and lp.is_visible():
        lp.fill('1234'); pg.keyboard.press('Enter'); pg.wait_for_timeout(600)
    else:
        print('  DIAG: sheet=',pg.evaluate("document.getElementById('sheet').className"),' unlocked=',pg.evaluate("window.__unlocked"),' onb=',pg.evaluate("S.onboarded"))
        pg.screenshot(path='shots/diag-reload.png')
    print('  spend before expense:', pg.evaluate("S.spend"))
    add_money('Money spent','100',None,"<svg onload=window.__pwn2=1>bad</svg>")
    print('  toast after save:', pg.evaluate("document.getElementById('toast').textContent"))
    check('T7b note html not executed', not pg.evaluate("window.__pwn2"))
    raw=pg.evaluate("[...document.querySelectorAll('*')].some(e=>[...(e.attributes||[])].some(a=>a.value.includes('__pwn2')))")
    check('T7c note never injected as markup', raw==False, 'attr-injections: '+str(raw))

    # T8 demo: load, tag shows, real save clears
    close_any()
    pg.get_by_role('button',name='More',exact=True).first.click(); pg.wait_for_timeout(400)
    close_any()
    pg.get_by_role('button',name='Load demo data').first.click(); pg.wait_for_timeout(400)
    cf=pg.locator('#panel button[onclick*="__cfRun"]')
    if cf.count() and cf.first.is_visible(): cf.first.click()
    pg.wait_for_timeout(700)
    check('T8a demo loads with tag', pg.evaluate("S.demo") and pg.locator('#demoTag').is_visible(), 'demo='+str(pg.evaluate("S.demo")))
    add_money('Money came in','500')
    check('T8b real save exits demo', not pg.evaluate("S.demo") and not pg.locator('#demoTag').is_visible(), '')

    # T9 hostile import
    hostile={"v":9,"lang":"en","onboarded":True,"demo":False,"currency":"PKR","paydayDow":5,"payCycle":"@@@","paydayDom":99,"safetyPct":80,
             "sweep":{"emergency":25,"reinvest":15,"fun":10},"vault":-1000000000,"spend":"<img src=x onerror=1>",
             "emergency":{}, "reinvest":None,"fun":-5,
             "payments":[{"amount":-9e99,"date":"not-a-date","note":"<script>alert(1)</script>"},{}]+[{"amount":"abc"} for _ in range(3000)],
             "expenses":[{"amount":None,"date":"2026-13-45","note":"x"} for _ in range(9000)],
             "salaries":"hacked","startDate":"1999-01-01","name":"<b>evil</b>","pin":""+h12+"","v":1}
    open('hostile.json','w').write(json.dumps(hostile))
    pg.locator('#impFile').set_input_files('hostile.json'); pg.wait_for_timeout(900)
    st=S(pg)
    finite=all(isinstance(st.get(k),(int,float)) and st.get(k)>=0 and st.get(k)<10**10 for k in ('vault','spend','emergency','reinvest','fun'))
    check('T9a hostile import sanitized', finite, json.dumps({k:st.get(k) for k in ('vault','spend','emergency','reinvest','fun')}))
    check('T9f payCycle/paydayDom sanitized', st.get('payCycle')=='week' and st.get('paydayDom')==1, str((st.get('payCycle'),st.get('paydayDom'))))
    check('T9b arrays capped', len(st.get('payments',[]))<=2000 and len(st.get('expenses',[]))<=2000, f"p={len(st.get('payments',[]))} e={len(st.get('expenses',[]))}")
    check('T9c pin survives import', st.get('pin')==h12, str(st.get('pin')))
    escd=pg.evaluate("document.body.innerHTML.includes('&lt;b&gt;evil')")
    check('T9d hostile name renders escaped', escd==True, 'escaped-in-dom='+str(escd))
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    check('T9e app boots after hostile import', 'PIN' in pg.inner_text('body').upper() or 'Boss' in pg.inner_text('body'))

    # T10 PIN lockout
    lf=pg.locator('input:visible').last
    for i in range(3):
        lf.fill('0000'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    body=pg.inner_text('body').lower()
    lockout=('wait' in body) or ('try again in' in body) or ('locked' in body) or ('seconds' in body)
    lockout=lockout or pg.evaluate("!!(window.__lockUntil&&Date.now()<window.__lockUntil)")
    check('T10 lockout after 3 wrong', lockout, body[:80].replace('\n',' '))
    lf.fill('1234'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    still=pg.evaluate("(()=>{const b=document.body.innerText.toLowerCase();return b.includes('wait')||b.includes('try again in')||b.includes('locked');})()")
    check('T10b lockout holds during cooldown', still)
    pg.wait_for_timeout(31000)
    lf=pg.locator('input:visible').last; lf.fill('1234'); pg.keyboard.press('Enter'); pg.wait_for_timeout(700)
    check('T10c correct pin unlocks after cooldown', 'Boss' in pg.inner_text('body') or not pg.locator('input[type=password]:visible').count())

    # T11 change pin: wrong current refused, right current + new works
    pg.get_by_role('button',name='More',exact=True).first.click(); pg.wait_for_timeout(400)
    close_any()
    pg.get_by_role('button',name='Change PIN').first.click(); pg.wait_for_timeout(400)
    pg.fill('#p0','0000'); pg.fill('#p1','5678')
    pg.locator('#panel button:visible').last.click(); pg.wait_for_timeout(500)
    check('T11a wrong current pin refused', pg.evaluate("S.pin")==h12, str(pg.evaluate("S.pin")))
    close_any()
    pg.get_by_role('button',name='Change PIN').first.click(); pg.wait_for_timeout(400)
    pg.fill('#p0','1234'); pg.fill('#p1','5678')
    pg.locator('#panel button:visible').last.click(); pg.wait_for_timeout(500)
    h56=pg.evaluate("hash4('5678')")
    check('T11b pin changed to 5678', pg.evaluate("S.pin")==h56, str(pg.evaluate("S.pin")))
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    lf=pg.locator('input:visible').last; lf.fill('1234'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    check('T11c old pin fails', 'PIN' in pg.inner_text('body').upper())
    lf.fill('5678'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    pg.wait_for_timeout(200)
    check('T11d new pin unlocks', pg.evaluate("window.__unlocked===true") and not pg.locator('#lock_pin').is_visible())

    # T12 remove pin
    pg.get_by_role('button',name='More',exact=True).first.click(); pg.wait_for_timeout(400)
    close_any()
    pg.get_by_role('button',name='Remove PIN').first.click(); pg.wait_for_timeout(400)
    cf=pg.locator('#panel button[onclick*="__cfRun"]')
    if cf.count() and cf.first.is_visible(): cf.first.click()
    pg.wait_for_timeout(500)
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    check('T12 remove pin -> no lock', 'PIN' not in pg.inner_text('body').upper() or pg.evaluate("S.pin") in (None,'',False), 'pin='+str(pg.evaluate("S.pin")))

    # T13 pin survives demo load
    pg.get_by_role('button',name='More',exact=True).first.click(); pg.wait_for_timeout(400)
    close_any()
    pg.get_by_role('button',name='Add a PIN').first.click(); pg.wait_for_timeout(400)
    pg.fill('#p1','4321')
    pg.locator('#panel button:visible').last.click(); pg.wait_for_timeout(400)
    h43=pg.evaluate("hash4('4321')")
    pg.get_by_role('button',name='Load demo data').first.click(); pg.wait_for_timeout(600)
    check('T13 pin survives demo load', pg.evaluate("S.pin")==h43, str(pg.evaluate("S.pin")))

    # T14 i18n Urdu + RTL
    close_any()
    pg.locator('#langBtn').click(); pg.wait_for_timeout(500)
    d=pg.evaluate("document.documentElement.dir")
    check('T14 urdu switches rtl', d=='rtl', d)
    pg.screenshot(path='shots/final-urdu.png')
    pg.locator('#langBtn').click(); pg.wait_for_timeout(300)

    # T15 export valid json
    raw=pg.evaluate("localStorage.getItem('hisaab_v1')")
    ok=False
    try:
        json.loads(raw); ok=True
    except Exception: ok=False
    check('T15 saved state is valid json', ok, str(raw)[:60])

    # T16 PWA: sw + offline
    sw=pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!r)")
    check('T16a sw registered', bool(sw))
    ctx.route('**/*', lambda route: route.abort())
    try:
        pg.reload(wait_until='domcontentloaded', timeout=8000); pg.wait_for_timeout(700)
        check('T16b offline reload renders', len(pg.inner_text('body'))>20)
    except Exception as e:
        check('T16b offline reload renders', False, str(e)[:80])
    ctx.unroute('**/*')

    check('T17 zero js/console errors whole run', not errs, '; '.join(errs[:4]))
    b.close()
httpd.shutdown()
fails=[i for i,ok in enumerate(R) if not ok]
print('====',f'{len(R)-len(fails)}/{len(R)} PASS', ('FAILS: '+','.join(str(i) for i in fails)) if fails else '')
