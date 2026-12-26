#!/usr/bin/env python3
import os,re,time,json,asyncio,tempfile,statistics
from collections import Counter,defaultdict
from . import engine as E
from .i18n import tr, label, alert, model, group_name, plan_name
from .engine import G,CFG,clean


def span(s):
    if s is None:
        return '—'
    s=int(max(0,s))
    return f'{s//3600}h{s//60%60:02}' if s>=3600 else f'{s//60}m{s%60:02}'


def finish(s):
    return time.strftime('%d/%m %H:%M',time.localtime(time.time()+s)) if s is not None and 0<=s<315360000 else '—'


def clock(t):
    return time.strftime('%d/%m %H:%M:%S',time.localtime(t))


def size(n):
    return '—' if n is None else f'{n/G:.1f}G' if n>G else f'{n/2**20:.1f}M'


def bar(x,n=10):
    if x is None:
        return '·'*n+'   — '
    x=min(1,max(0,x))
    k=int(x*n)
    return '━'*k+'┄'*(n-k)+f' {int(x*100):3}%'


def spark(xs):
    xs=[x for x in xs if x is not None]
    if not xs:
        return '—'
    step=max(1,(len(xs)+19)//20)
    vals=[statistics.mean(xs[i:i+step]) for i in range(0,len(xs),step)]
    return ''.join('▁▂▃▄▅▆▇█'[int(7*x/(max(vals) or 1))] for x in vals)


def speed(e):
    if e['speed'] is not None:
        return f"{e['speed']:.1f}r/m"
    if e['rate'] is not None:
        return f"{e['rate']:.1f}%/h"
    return '—'


def fit(text,n):
    """Shorten in the middle, so that names differing only in their suffix stay distinct."""
    return text if len(text)<=n else text[:(n-1)//2]+'…'+text[-(n//2):]


def restarted(e):
    return f" ↻{e['restarts']}" if e.get('restarts') else ''


def web_badge(web):
    """Short form for the header, which has to fit 80 columns."""
    if not web:
        return ''
    text=f"Web {web['ms']}ms" if web['ok'] else 'Web '+tr('DOWN','KO')
    return text+(f" {web['failures']}✗" if web.get('failures') else '')


def web_status(web):
    if not web:
        return ''
    text=f"Web {web['ms']} ms" if web['ok'] else 'Web '+tr('DOWN','NON RISPONDE')+(f" ({web['code']})" if web['code'] else '')
    return text+(f" · {web['failures']} {tr('failed in 1h','falliti in 1h')}" if web.get('failures') else '')


def avg(rows):
    v=[e['frac'] for e in rows]
    return statistics.mean(v) if v and None not in v else None


def usage(pair):
    return f'{size(pair[0])}/{size(pair[1])}' if pair else 'offline'


def summary(s):
    r=s['res']
    st=s['st']
    rows=s['rows']
    cnt=Counter(e['cat'] for e in rows)
    gpu=r['gpu'][0] if r['gpu'] else []
    web=web_badge(r.get('web'))
    return [f" CPU {r['cpu']:.0f}%   RAM {usage(r['ram'])}   GPU "+(f"{gpu[1]}%  {gpu[4]}°C  {gpu[5]}W" if len(gpu)>=6 else '—')+f"   {tr('Local free','Spazio libero')} {size(r['local'][2])}",
            f" LIVE {cnt['Live']}   {tr('QUEUED','PIANO')} {cnt['Piano']}   {tr('DONE','FINITI')} {cnt['Finiti']}   {tr('STOPPED','FERMI')} {cnt['Fermi']}   {tr('FAILED','FALLITI')} {cnt['Falliti']}   ALERT {len(s['alerts'])}"+(f"   {web}" if web else ''),
            f" Scheduler {'ON' if st['on'] else 'OFF'}   {st['hour']} {tr('completed in 1h','finiti in 1h')}   ETA {span(st['eta'])}   {tr('finish ~','fine ~')}{finish(st['eta'])}   Ray {r['ray']} {tr('estimated workers','worker stimati')}"]


def detail(e):
    s=e['stats']
    yield f"#{e['id']}  {e['name']}   ·   {label(e['health'])}"
    yield f"{group_name(e)}   /   "+'  '.join(f'#{g[1]} {g[2]}' for g in e['groups'])
    yield f"{bar(e['frac'],20)}  {tr('source','fonte')} {label(e['source'])}   round {clean(e['rounds'])}/{clean(e['target'])}"
    yield f"{tr('Speed','Velocità')} {speed(e)}   {spark(e['trend'])}   ETA {span(e['eta'])}   {tr('finish ~','fine ~')}{finish(e['eta'])}"
    yield f"{tr('Observed since','Osservato da')} {clock(e['start']) if e.get('start') else '—'}   {tr('observed duration','durata osservata')} {span(e['age'])}   {tr('unchanged','invariato')} {span(e['idle'])}"
    if e.get('restarts'):
        yield f"{tr('Restarts observed','Riavvii osservati')} {e['restarts']}   {tr('in the last hour','nell’ultima ora')} {e['restarts_hour']}   {tr('latest','ultimo')} {clock(e['last_restart'])}"
    yield '    '.join(label(k)+' '+clean(s.get(k)) for k in ('agents','posts','reactions','mentions'))
    yield f"Storage {label(e['storage'])}   {size(e['bytes'])}   {tr('server PID','PID server')} {clean(e['server_pid'])}   {tr('DB status','stato DB')} {clean(e['exp_status'])}"
    yield clean(e['db_name'])
    for c in e['clients']:
        yield f"  Client #{c['id']}  {clean(c['name'])}   {label(c['llm'])}   {clean(c['terminal_state'])}"
        yield f"  PID {clean(c['pid'])} {label(c['pidstate'])}   {tr('day ','giorno ')}{clean(c['last_active_day'])}/{clean(c['days'])}{tr('  hour ','  ora ')}{clean(c['last_active_hour'])}   target {clean(c['expected_duration_rounds'])} round"


def resources(s):
    r=s['res']
    for ix,k in [(1,'CPU'),(2,'RAM'),(4,'GPU')]:
        yield f"{k:5} {tr('last hour','ultima ora')}  {spark([v[ix] for v in s['hist']])}"
    for g in r['gpu']:
        if len(g)>=6:
            yield f'{g[0]}   {g[1]}%   VRAM {g[2]}/{g[3]} MiB   {g[4]}°C   {g[5]} W'
    if not r['gpu']:
        yield tr('GPU  ·  nvidia-smi unavailable','GPU  ·  nvidia-smi non disponibile')
    web=r.get('web')
    if web:
        yield f"{web_status(web)}   {tr('last hour','ultima ora')}  {spark(web.get('trend',[]))}   {web.get('checks',0)} {tr('checks','controlli')}"
    yield f"Ray  ~{r['ray']} worker   /dev/shm {usage(r['shm'])}   {tr('Ray disk usage','spazio Ray')} {size(r['ray_bytes'])}"
    yield 'Ollama   '+(tr('disabled','disattivato') if not CFG['ollama_url'] else tr('unreachable','non raggiungibile') if r['ollama'] is None else '  '.join(f'{name} VRAM {size(n)}' for name,n in r['ollama']) or tr('no models loaded','nessun modello'))
    yield tr('PID       CPU       RSS       PROCESS','PID       CPU       RSS       PROCESSO')
    for pid,name,cpu,mem in r['procs']:
        yield f'{pid:<9} {cpu:5.1f}%   {size(mem):>7}   {name}'


def storage(s):
    r=s['res']
    rows=s['rows']
    for name,p in [('Local',r['local']),('Archive',r['hdd'])]:
        yield f'{label(name):8} '+(f'{bar(p[0]/p[1])}   {usage(p)}   {tr("free","liberi")} {size(p[2])}' if p else ("OFFLINE" if E.ARCHIVE else tr('disabled','disattivato')))
    yield f"{tr('Retained originals','Originali trattenuti')} {size(r['retired'])}   {tr('local disk full in','esaurimento Local')} ~{span(r['full'])}   {tr('last scan','ultima scansione')} {clock(s['scan'])}"
    yield f"Timer {label(r['timer'])}   {tr('Archiver','Archiviatore')} {r['archive'] or '—'}   {tr('next run','prossimo ciclo')} {r['next'] or '—'}"
    yield '   '.join(f'{label(k)} {v}' for k,v in Counter(e['storage'] for e in rows).items())
TABS=['Overview','Live','Piano','Storico','Risorse','Dischi','Avvisi','Log']
HELP_IT=['1–8 viste   Tab avanti   frecce e PgUp/PgDn per scorrere   mouse: selezione e scorrimento',
      'Invio dettagli / gruppo   Spazio gruppo   c chiudi tutti   e espandi tutti',
      'g gruppi YSocial / scheduler / entrambi   s ordine   / ricerca + Invio   Esc torna',
      'f filtro anomalie   m compatta   t tema   p pausa vista   r aggiorna   q esci',
      'r/m = round stimati al minuto   %/h = punti percentuali/ora   — = dati insufficienti',
      'Piano mostra gruppi incompleti anche a scheduler OFF. ETA e ordine sono indicativi.',
      'Storico include fermi e falliti. Log = ultimi 60 eventi dello scheduler.',
      'Durata e velocità sono osservate dal collector. Nessun comando modifica le simulazioni.',
      '↻ = riavvii osservati (nuovo PID prima del termine). Invio su un avviso apre l’esperimento.']


HELP_EN = [
    "1–8 views   Tab next   arrows or PgUp/PgDn to scroll   mouse to select and scroll",
    "Enter details / group   Space toggle group   c collapse all   e expand all",
    "g group by YSocial / scheduler / both   s sort   / search + Enter   Esc back",
    "f issues only   m compact   t theme   p pause display   r refresh   q quit",
    "r/m = estimated rounds per minute   %/h = percentage points per hour   — = insufficient data",
    "Scheduled includes unfinished groups even when the scheduler is off. Queue times are estimates.",
    "History includes stopped and failed jobs. Logs show the 60 latest scheduler events when enabled.",
    "Timing and speed come from the collector. No action modifies a simulation.",
    "↻ = restarts observed (new PID before completion). Enter on an alert opens the experiment.",
]


def view(app,s,width):
    lines=[]

    def add(txt,key=None,color=''):
        lines.append((txt,key,color))
    rows=s['rows']
    st=s['st']
    tab=app.tab
    if app.help_open:
        for t in tr(HELP_EN, HELP_IT):
            add(t)
    elif app.selected_id is not None:
        e=next((x for x in rows if x['id']==app.selected_id),None)
        for t in detail(e) if e else [tr('Experiment unavailable','Esperimento assente')]:
            add(t)
    elif tab==7 and not CFG['scheduler_logs']:
        add(tr('Logs disabled · enable with scheduler_logs = true','Log disattivati · scheduler_logs = true'))
    elif tab==6:
        for message in s['alerts']:
            found=re.match(r'#(\d+)  ',message)
            add(alert(message),int(found[1]) if found else None)
    elif tab in (4,7):
        for t in (resources(s) if tab==4 else s['logs']):
            add(t)
    else:
        if tab==5:
            for t in storage(s):
                add(t)
        if tab==2:
            add(f"{tr('Group ','Gruppo ')}{clean(st.get('current_group_id'))}   slot {st.get('busy','—')}/{st['cap'] or '—'}   dynamic filling {'ON' if st.get('dynamic_filling_enabled') else 'OFF'}   {tr('typical duration','durata tipica')} {span(st['duration'])}")
            members_all=[e for e in rows if e['groups'] and e['cat'] in ('Live','Piano','Finiti')]
            add(f"{tr('Group progress','Progresso gruppi registrati')} {bar(avg(members_all),20)}    {tr('completed ','completati ')}{sum(e['cat']=='Finiti' for e in members_all)}/{len(members_all)}")
            for group in dict.fromkeys(e['schedule'] for e in sorted(rows,key=lambda x:
                x['order']) if e['groups']):
                members=[e for e in rows if e['schedule']==group]
                counts=Counter(e['cat'] for e in members)
                wait=min((e['wait'] for e in members if 'wait' in e),default=None)
                times=st.get('group_times',{}).get(group,[])
                mean=span(statistics.mean(times) if times else None)
                add(f"{group[:21]:21} {bar(avg(members))}   ✓ {counts['Finiti']}   ▶ {counts['Live']}   ◷ {counts['Piano']}   {tr('start ~','avvio ~')}{finish(wait)}  {tr('mean ','media ')}{mean}")
        cats={0:['Live','Piano','Finiti','Falliti','Fermi'],1:['Live'],2:['Live','Piano'],3:['Finiti','Falliti','Fermi'],5:['Live','Piano','Finiti','Falliti','Fermi']}[tab]
        # Names use the room they need, up to what still leaves state and ETA on screen.
        longest=max((len(e['name']) for e in rows),default=0)
        namew=max(14,min(longest,width-(57 if width<100 else 61)))
        for cat in cats:
            groups=defaultdict(list)
            for e in rows:
                if e['cat']!=cat or app.searchtext.casefold() not in f"{e['id']} {e['name']} {group_name(e)} {plan_name(e)} {model(e)} {label(e['storage'])} {label(e['health'])}".casefold():
                    continue
                if app.issues and not any(a.startswith(f"#{e['id']} ") for a in s['alerts']):
                    continue
                group=[group_name(e),plan_name(e),group_name(e)+' / '+plan_name(e)][app.grouping]
                groups[group].append(e)
            if not groups:
                continue
            add(f"━━ {label(cat).upper()}   {sum(map(len,groups.values()))}   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",None,{'Live':'bold green','Piano':'bold yellow','Finiti':'bold cyan','Falliti':'bold red'}.get(cat,'bold'))
            order=lambda e:[e['order'] if cat=='Piano' else (-e['id'] if cat=='Finiti' else e['id']),e['name'], -(e['frac'] or 0), e['eta'] if e['eta'] is not None else math.inf][app.sortby]
            for group,items in sorted(groups.items(),key=lambda z:
                min(order(x) for x in z[1])):
                key=cat+'|'+[items[0]['group'],items[0]['schedule'],items[0]['group']+' / '+items[0]['schedule']][app.grouping]
                # Apply the default once per section and group, including new arrivals.
                if key not in app.seen_groups:
                    app.seen_groups.add(key)
                    if cat != 'Live':
                        app.fold.add(key)
                add(('▸' if key in app.fold else '▾')+f' {len(items):3}  {bar(avg(items),6)}   {group}',key,'bold')
                if key in app.fold:
                    continue
                for e in sorted(items,key=order):
                    f=e['frac']
                    nm=e['name']
                    health=e['health']
                    if tab==5:
                        txt=f"{label(e['storage']):10} {size(e['bytes']):>7}   {nm}"
                    else:
                        tail=(f"{tr('start ~','avvio ~')}{finish(e.get('wait'))}" if cat=='Piano' else f"{label(health)}{restarted(e)}  {speed(e)}  ETA {span(e['eta'])}" if cat=='Live' else label(e['storage'])+restarted(e))
                        txt=f"{bar(f,6 if width<100 else 10)}  {fit(nm,namew):{namew}}  {tail}"
                        if not app.compact:
                            txt+=f"   {model(e)}   {spark(e['trend'])}"
                    style='bold red' if health in ('STALLED','FAILED','PID ASSENTE','INCONSISTENT','Falliti') else 'bold yellow' if health=='SLOW' else ''
                    add(f"   {e['id']:4}   "+txt,e['id'],style)
    return lines or [(tr('No items in this view','Nessun elemento in questa vista'),None,'')]
import math


def launch(test=None):
    from textual.app import App,ComposeResult
    from textual.widgets import DataTable,Static,Input
    from textual import events
    from rich.text import Text

    class Monitor(App):
        CSS="""
        Screen {background: $surface;}
        #summary {height: 3; color: $accent; text-style: bold;}
        #tabs {height: 1; background: $primary; color: $text; text-style: bold;}
        #status {height: 1; color: $warning;}
        #grid {height: 1fr; border: round $primary; scrollbar-size: 1 1;}
        #hint {height: 1; background: $panel; color: $text;}
        Input {height: 3;}
        """

        def compose(self)->ComposeResult:
            for name in ('summary','tabs','status'):
                yield Static('',id=name,markup=False)
            yield Input(placeholder=tr('Search ID, group, model, status…','Cerca ID, gruppo, modello, stato…'),id='search')
            yield DataTable(id='grid',cursor_type='row',show_header=False,zebra_stripes=True)
            yield Static(tr(' 1–8 views  Enter details  Space group  / search  ? help  q quit',' 1–8 viste  Invio dettagli  Spazio gruppo  / cerca  ? aiuto  q esci'),id='hint',markup=False)

        def on_mount(self):
            self.tab=self.sortby=0
            self.grouping=2
            self.fold=set()
            self.seen_groups=set()
            self.help_open=self.paused=self.compact=self.issues=False
            self.selected_id=None
            self.searchtext=''
            self.snap=None
            self.lines=[]
            self.last=None
            self.grid=self.query_one(DataTable)
            self.grid.add_column('YSocial')
            self.findbox=self.query_one(Input)
            self.findbox.display=False
            self.statefile=E.DATA/'state.json'
            try:
                state=json.loads(self.statefile.read_text()) if test is None else {}
                self.grouping=int(state.get('grouping',2))%3
                self.compact=bool(state.get('compact'))
                self.theme=state.get('theme',CFG['theme'])
            except Exception:
                pass
            self.grid.focus()
            self.tick()
            self.set_interval(3,self.tick)

        def save(self):
            if test is not None:
                return
            with tempfile.NamedTemporaryFile(mode='w',dir=E.DATA,delete=False) as f:
                json.dump(dict(grouping=self.grouping,theme=self.theme,compact=self.compact),f)
            os.replace(f.name,self.statefile)

        def put(self,k,v):
            self.query_one('#'+k,Static).update(v)

        def tick(self):
            if self.paused:
                return
            try:
                s=test if test is not None else E.read()
            except Exception as exc:
                self.put('status',tr(' Waiting for collector · ',' Attesa collector · ')+label(clean(exc)))
                return
            self.snap=s
            if self.last!=s['t']:
                self.last=s['t']
                self.paint()
            else:
                self.info()

        def info(self):
            if not self.snap:
                return
            t=self.snap['t']
            age=time.time()-t
            self.put('status',f" {label('PAUSA') if self.paused else label('DATI OBSOLETI') if age>3*E.PERIOD else '●'} {clock(t)}   "+label(['ordine','nome','progresso','ETA'][self.sortby])+'   '+label(['YSocial','scheduler','entrambi'][self.grouping])+(tr('   issues','   anomalie') if self.issues else '')+'   '+self.searchtext)

        def paint(self,reset=False):
            if not self.snap:
                return
            self.info()
            self.put('summary','\n'.join(summary(self.snap)))
            self.put('tabs',' '.join(('▸' if j==self.tab else '')+str(j+1)+' '+label(x) for j,x in enumerate(TABS)))
            old=self.grid.cursor_row
            key=self.lines[old][1] if old<len(self.lines) else None
            self.lines=view(self,self.snap,self.size.width)
            self.grid.clear(columns=True)
            self.grid.add_column('YSocial')
            for txt,_,style in self.lines:
                self.grid.add_row(Text(clean(txt),style=style))
            dest=next((j for j,z in enumerate(self.lines) if key is not None and z[1]==key),min(old,len(self.lines)-1))
            self.grid.move_cursor(row=0 if reset else dest,column=0,animate=False)

        def on_resize(self,event):
            if getattr(self,'snap',None):
                self.paint()

        def on_data_table_row_selected(self,event):
            if self.selected_id is not None or self.help_open:
                self.selected_id=None
                self.help_open=False
            elif event.cursor_row<len(self.lines):
                key=self.lines[event.cursor_row][1]
                if isinstance(key,int):
                    self.selected_id=key
                elif isinstance(key,str):
                    self.fold.symmetric_difference_update([key])
            self.paint()

        def on_input_submitted(self,event):
            self.searchtext=event.value
            self.findbox.display=False
            self.grid.focus()
            self.paint(True)

        def on_key(self,event:
            events.Key):
            k=event.key
            if self.findbox.display:
                if k=='escape':
                    self.findbox.display=False
                    self.grid.focus()
                return
            reset=False
            if k=='q':
                self.exit()
                return
            if k in list('12345678')+['tab']:
                self.tab=(self.tab+1)%8 if k=='tab' else int(k)-1
                self.selected_id=None
                self.help_open=False
                reset=True
            elif k=='escape':
                self.selected_id=None
                self.help_open=False
                self.searchtext=''
                self.issues=False
            elif k=='slash':
                self.findbox.value=self.searchtext
                self.findbox.display=True
                self.findbox.focus()
                return
            elif k=='question_mark':
                self.help_open=not self.help_open
                reset=True
            elif k=='p':
                self.paused=not self.paused
            elif k=='r':
                self.paused=False
                self.last=None
                self.tick()
                return
            elif k=='s':
                self.sortby=(self.sortby+1)%4
            elif k=='g':
                self.grouping=(self.grouping+1)%3
            elif k=='f':
                self.issues=not self.issues
            elif k=='t':
                self.theme='textual-light' if self.theme=='textual-dark' else 'textual-dark'
            elif k=='m':
                self.compact=not self.compact
            elif k=='c':
                self.fold.update(z[1] for z in self.lines if isinstance(z[1],str))
            elif k=='e':
                self.fold.clear()
            elif k=='space':
                for z in reversed(self.lines[:
                    self.grid.cursor_row+1]):
                    if isinstance(z[1],str):
                        self.fold.symmetric_difference_update([z[1]])
                        break
            else:
                return
            event.stop()
            if k in ('g','m','t'):
                self.save()
            self.paint(reset)
    if test is None:
        Monitor().run()
    else:
        async def smoke():
            app=Monitor()
            async with app.run_test(size=(120,32)) as pilot:
                for k in '12345678':
                    await pilot.press(k)
                await pilot.press('1','c','e','down','enter','escape','g','s','t','slash','a','enter','escape')
                await pilot.resize_terminal(78,22)
                assert app.lines
        asyncio.run(smoke())
