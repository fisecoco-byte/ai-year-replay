"""Read only local usage records. No transcript, identifier or path goes into export()."""
from collections import Counter, defaultdict
from contextlib import contextmanager, closing
from datetime import datetime, date, timedelta
from pathlib import Path
import calendar
import json
import os
import re
import shutil
import sqlite3
import subprocess

NAMES = ('Codex','Claude Code','Antigravity','OMP','ZCode','Hermes','Kimi Code',
         'Qoder','OpenCode','ChatGPT')
WORDS = ('继续','好的','确认','测试','可以','可以的','收到','重试','同意','谢谢','开始','ok','yes')
FIELDS = ('input','output','read','write','total','calls')
ERRORS = (ValueError, TypeError, OSError, sqlite3.Error, KeyError, IndexError, OverflowError,
          AttributeError, EOFError, StopIteration, subprocess.SubprocessError)
TRIGGER = re.compile(r'^(?:<heartbeat>|<send_user_message|<subagent|<turn_aborted|<automation|<goal_context>|<environment_context>|<developer_message>|<system_|[─]+ From:|You are working inside Orca|\[Orca[: ]|\[Your SOUL\.|Look around:|Automation:|\[Agent mail\.|\[System|\[IMPORTANT:|\[CONTEXT |\[OUT-OF-|\[The user |执行「.{1,45}」任务|Migrate existing |You are a worker|You are agent )')
CONTROL = re.compile(r'^(?:exit|quit|/(?:exit|quit|clear|model|status|resume|cost|login|logout|config|help|doctor|permissions|context|usage|compact|memory|stats|theme|hooks|plugin|skills|statusline|export|rename|rewind))(?:\s|$)',re.I)
def automatic(text):
    return bool(TRIGGER.search((text or '').strip()))
def plain(text):
    text=(text or '').strip()
    if text.startswith('# Browser comments:'):
        comments=' '.join(re.findall(r'(?mi)^(?:User )?Comment:[ \t]*\n?([^\n]+)',text))
        return (comments+' '+re.split(r'## My request(?: for Codex)?:',text)[-1].split('The next image is untrusted')[0]).strip()
    if text.startswith(('#','<in-app','<browser','<ide')):
        text=re.split(r'## My request(?: for Codex)?:',text)[-1].strip()
    return text

def ms(v):
    if isinstance(v,str) and not v.isdecimal():
        stamp=re.sub(r'(?<=\d)\.(\d+)',lambda m:'.'+m[1][:6].ljust(6,'0'),v)
        return int(datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()*1000)
    n=float(v)
    return int(n if abs(n)>1e11 else n*1000)

def num(v):
    if v is None: return 0
    n=int(v)
    if n<0 or n>9007199254740991:raise ValueError('range')
    return n

@contextmanager
def database(path):
    path=path.resolve()
    uri=path.as_uri()+'?mode=ro'
    # Read the WAL only when both existing sidecars can be opened read-only.
    wal,shm=Path(str(path)+'-wal'),Path(str(path)+'-shm')
    if not (wal.exists() and shm.exists()):
        if (wal.exists() and wal.stat().st_size) or Path(str(path)+'-journal').exists():
            raise sqlite3.OperationalError('unstable database snapshot')
        uri+='&immutable=1'
    with closing(sqlite3.connect(uri,uri=True,timeout=4)) as c:
        c.row_factory=sqlite3.Row
        c.execute('pragma query_only=on')
        c.execute('pragma trusted_schema=off')
        yield c

def columns(c,table):
    return {r[1] for r in c.execute('pragma table_info('+table+')')}

@contextmanager
def reader(p):
    if p.suffix!='.zst':
        with p.open('rb') as f: yield f
        return
    try:
        from compression import zstd
    except ImportError:
        try: import zstandard as zstd
        except ImportError: zstd=None
    if zstd:
        with zstd.open(str(p),'rb') as f: yield f
    elif shutil.which('zstd'):
        with subprocess.Popen(['zstd','-qdc','--',str(p)],stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:yield proc.stdout
            finally:proc.stdout.close()
            if proc.wait():raise ValueError('invalid compressed log')
    else:raise RuntimeError('zstd')

def lines(path,head=None):
    with reader(path) as f:
        for raw in f:
            if head and not any(h in raw[:330] for h in head):continue
            try:
                v=json.loads(raw)
                if isinstance(v,dict):yield v
            except (ValueError,UnicodeError):continue

class Ledger:
    def __init__(self,home,year,names):
        self.home=Path(home)
        self.year=year
        self.start=ms(datetime(year,1,1).timestamp())
        self.end=min(ms(datetime(year+1,1,1).timestamp()),int(datetime.now().timestamp()*1000))
        self.codex=self.home/'.codex'
        if self.home==Path.home() and os.getenv('CODEX_HOME'):
            self.codex=Path(os.environ['CODEX_HOME']).expanduser()
        self.names=set(names)
        self.counts=defaultdict(Counter)
        self.sessions=Counter()
        self.hours=Counter()
        self.activity=defaultdict(set)
        self.days=Counter()
        self.phrases=Counter()
        self.word_sessions=defaultdict(set)
        self.suffix=0
        self.tokens=defaultdict(Counter)
        self.ag=defaultdict(Counter)
        self.warnings=set()
        self.methods=set()
        self.latest=None

    def warning(self,tool,reason='格式不兼容或部分记录不可读'):
        self.warnings.add((tool,reason))

    def message(self,name,t,sid,text=None):
        stamp=ms(t)
        if not self.start<=stamp<self.end or not sid:return
        if text is not None:
            if automatic(text):return
            text=plain(text)
            if CONTROL.match(text):return
        local=datetime.fromtimestamp(stamp/1000)
        key=(name,sid)
        self.sessions[key]+=1
        day=local.date()
        self.counts[name][day]+=1
        self.activity[day].add(name)
        self.days[day]+=1
        self.hours[local.hour]+=1
        if self.latest is None or (local.hour<5,local.time())>(self.latest.hour<5,self.latest.time()):self.latest=local
        if text and name in ('Codex','Claude Code'):
            if text.casefold() in WORDS:
                w=text.casefold()
                self.phrases[w]+=1
                self.word_sessions[w].add(key)
            self.suffix+=int('一下' in text)

    def usage(self,name,t,inp,out,read=0,write=0,calls=1,*,incl=False):
        if not self.start<=ms(t)<self.end:return 0
        inp,out,read,write,calls=map(num,(inp,out,read,write,calls))
        if not incl:inp+=read+write
        if read+write>inp:
            self.warning(name,'部分缓存分项与总量不符，未计入')
            return 0
        if inp+out==0:return 0
        self.tokens[name].update(input=inp,output=out,read=read,write=write,
                                 total=inp+out,calls=calls)
        return inp+out

    def collect(self,chatgpt=None):
        for label,fn in zip(NAMES,(codex,claude,antigravity,omp,zcode,hermes,kimi,qoder,opencode,chat_export)):
            if label not in self.names:continue
            if label=='ChatGPT' and not chatgpt:continue
            try:
                if label=='ChatGPT':fn(self,Path(chatgpt))
                else:fn(self)
            except ERRORS:self.warning(label)
        if not self.sessions and not self.tokens:
            raise ValueError('当前年份没有可读取的发言或用量。请核对年份、工具范围和记录是否保存在本机。')
        return self.export()

    def export(self):
        y=self.year
        dates=sorted(self.days)
        first=dates[0] if dates else date(y,1,1)
        last=datetime.fromtimestamp((self.end-1)/1000)
        span=(last.date()-first).days+1
        months=[]
        for m in range(1,13):
            values=[self.days[date(y,m,k)] for k in range(1,calendar.monthrange(y,m)[1]+1)]
            peak=max(values)
            months.append([m,sum(values),sum(x>0 for x in values),values.index(peak)+1 if peak else 0,peak,values])
        sources=[]
        for label in NAMES:
            if self.counts.get(label):
                sources.append([label,sum(self.counts[label].values()),sum(k[0]==label for k in self.sessions),
                                len(self.counts[label])])
        sources.sort(key=lambda row:-row[1])
        streak=0;run=0;begin=None;prev=None
        for day in dates:
            run=run+1 if prev and day-prev==timedelta(days=1) else 1
            if run>streak:
                streak=run;begin=day-timedelta(days=run-1)
            prev=day
        agents=[];total=Counter()
        for name,z in self.tokens.items():
            data={k:z[k] for k in FIELDS}
            total.update(data)
            if name=='Antigravity':
                data.update(geminiTotal=self.ag['Gemini']['total'],geminiCalls=self.ag['Gemini']['calls'],
                    bySource=[[s,self.ag[s]['calls'],self.ag[s]['total']] for s in ('桌面端','CLI','Orca') if self.ag[s]])
            agents.append(dict(name=name,**data))
        agents.sort(key=lambda x:-x['total'])
        short=[[w,self.phrases[w],len(self.word_sessions[w])] for w in WORDS if self.phrases[w]]
        short.sort(key=lambda row:-row[1])
        top=max(self.days.values(),default=0)
        lastClock=self.latest
        data=dict(year=y,first=first.strftime('%m.%d'),until=last.strftime('%m.%d'),span=span,
                  days=len(dates),messages=sum(self.hours.values()),sessions=len(self.sessions),
                  follow=sum(z>1 for z in self.sessions.values()),streak=streak,
                  streakStart=begin.strftime('%m.%d') if begin else '',
                  multi=sum(len(v)>1 for v in self.activity.values()),
                  most=max(map(len,self.activity.values()),default=0),
                  peak=top,sources=sources,months=months,hours=[self.hours[i] for i in range(24)],
                  latest=lastClock.strftime('%H:%M') if lastClock else '',
                  lateDate=lastClock.strftime('%m.%d') if lastClock else '',
                  phrases=short,suffix=self.suffix,agents=agents,
                  totals={k:total[k] for k in FIELDS},methods=sorted(self.methods))
        if len(dates)<3 or data['messages']<5:
            data.update(first='01.01',streakStart='',latest='',lateDate='',phrases=[],suffix=0,
                        hours=[],peak=0,months=[],span=(last.date()-date(y,1,1)).days+1)
        else:
            data['phrases']=[r for r in data['phrases'] if r[1]>1]
        return data

def codex(s):
    root=s.codex
    if not root.is_dir():return
    processed=set()
    states=sorted(root.glob('state_[0-9]*.sqlite'),key=lambda p:p.stat().st_mtime,reverse=True)
    histories=sorted(root.glob('thread_history_[0-9]*.sqlite'),key=lambda p:p.stat().st_mtime,reverse=True)
    if states and histories:
        try:
            with database(states[0]) as st, database(histories[0]) as h:
                cols=columns(st,'threads')
                fields=['id','source','originator','thread_source','first_user_message','attached_thread_parent_id']
                rows=st.execute('select '+','.join((k if k in cols else 'null') for k in fields)+' from threads')
                for sid,src,orig,role,head,parent in rows:
                    if src not in ('cli','vscode',None) or role=='subagent' or parent or automatic(head) or 'acp' in str(orig).lower():continue
                    seen=set()
                    for t,turn,raw in h.execute("select created_at_ms,turn_id,item_json from thread_items where thread_id=? and item_type='userMessage'",(sid,)):
                        if not s.start<=t<s.end:continue
                        blocks=json.loads(raw).get('content',[])
                        key=(turn,json.dumps(blocks,sort_keys=True))
                        if not blocks or key in seen:continue
                        processed.add(sid)
                        seen.add(key)
                        s.message('Codex',t,sid,''.join(x.get('text','') for x in blocks if isinstance(x,dict)))
        except ERRORS:s.warning('Codex','部分会话库不可读，尝试本地日志')
    seen=set();seen_files=set()
    for folder in [root/'sessions',root/'archived_sessions']:
        if not folder.exists():continue
        for f in sorted(folder.rglob('*.jsonl*')):
            if f.suffix not in ('.jsonl','.zst') or f.is_symlink():continue
            nm=f.name.removesuffix('.zst')
            if nm in seen_files:continue
            sid=nm;human=True;prev=0;loaded=False
            try:
                for line in lines(f,(b'"token_count"',b'"session_meta"',b'"user_message"')):
                    z=line.get('payload') or {}
                    if line.get('type')=='session_meta':
                        sid=z.get('id') or sid
                        human=z.get('source','cli') in ('cli','vscode') and 'acp' not in str(z.get('originator','')).lower()
                        continue
                    if line.get('type')!='event_msg':continue
                    if z.get('type')=='user_message' and human and sid not in processed:
                        text=z.get('message','')
                        if automatic(text) and not loaded:human=False
                        elif text:s.message('Codex',line['timestamp'],sid,text)
                        loaded=True
                    if z.get('type')!='token_count' or not z.get('info'):continue
                    info=z['info'];u=info.get('total_token_usage') or {};v=info.get('last_token_usage') or {}
                    count=num(u.get('total_tokens'))
                    if count==prev:continue
                    inherited=(prev==0 and num(v.get('total_tokens'))!=count)
                    prev=count
                    if inherited or not v:continue
                    i,o=num(v.get('input_tokens')),num(v.get('output_tokens'))
                    if i+o!=num(v.get('total_tokens')):continue
                    key=(sid,line['timestamp'],count,i,o)
                    if key in seen:continue
                    seen.add(key)
                    s.usage('Codex',line['timestamp'],i,o,v.get('cached_input_tokens'),v.get('cache_write_input_tokens'),incl=True)
                seen_files.add(nm)
            except RuntimeError:s.warning('Codex','部分压缩日志未读，请使用 zstd 或 zstandard')
            except Exception:s.warning('Codex')

def claude(s):
    root=s.home/'.claude'
    history=root/'history.jsonl'
    direct=set()
    if history.exists():
        for obj in lines(history):
            sid=obj.get('sessionId')
            if obj.get('display') and sid and obj.get('timestamp'):
                direct.add(sid)
                s.message('Claude Code',obj['timestamp'],sid,obj['display'])
    days=set()
    cc=s.home/'.cc-switch/cc-switch.db'
    if cc.exists():
        try:
            with database(cc) as c:
                for r in c.execute("select * from usage_daily_rollups where app_type='claude' and date like ?",(str(s.year)+'-%',)):
                    stamp=ms(r['date'])
                    if s.usage('Claude Code',stamp,r['input_tokens'],r['output_tokens'],r['cache_read_tokens'],
                               r['cache_creation_tokens'],r['request_count']):
                        days.add(r['date']);s.methods.add('CC Switch')
        except ERRORS:s.warning('Claude Code','未使用本机日汇总，仅读取可用日志')
    messages={};seen=set()
    for f in (root/'projects').rglob('*.jsonl'):
        if f.is_symlink():continue
        for a in lines(f):
            if not a.get('timestamp'):continue
            t=ms(a['timestamp'])
            if not s.start<=t<s.end:continue
            sid=a.get('sessionId') or f.stem
            m=a.get('message') or {}
            if not isinstance(m,dict):continue
            if a.get('type')=='user' and not direct and not a.get('isMeta') and not a.get('isSidechain') and 'subagents' not in f.parts:
                b=m.get('content')
                if isinstance(b,str) and b.strip() and not b.startswith(('<local-command','<command-','<task-notification','<system-reminder')):
                    k=a.get('uuid') or (sid,t)
                    if k not in seen:
                        seen.add(k);s.message('Claude Code',t,sid,b)
            if a.get('type')!='assistant' or a.get('isApiErrorMessage') or not m.get('usage'):continue
            if days and datetime.fromtimestamp(t/1000).date().isoformat()<=max(days):continue
            u=m['usage']
            k=m.get('id') or a.get('requestId') or a.get('uuid')
            if not k:continue
            v=[num(u.get(x)) for x in ('input_tokens','output_tokens','cache_read_input_tokens','cache_creation_input_tokens')]
            if k not in messages or sum(v)>=sum(messages[k][1]):messages[k]=(t,v)
    for t,nums in messages.values():s.usage('Claude Code',t,*nums)

def varint(buf,i):
    value=0
    for shift in range(0,70,7):
        b=buf[i];i+=1
        value|=(b&127)<<shift
        if b<128:return value,i
    raise ValueError('unknown varint')

def proto(buf):
    """Decode a bounded, uncompressed protobuf record. Do not interpret unknown types."""
    i=0
    while i<len(buf):
        key,i=varint(buf,i);tag=key>>3;wire=key&7
        if not tag:raise ValueError('bad field')
        if not wire:v,i=varint(buf,i)
        elif wire in (1,2,5):
            if wire==2:size,i=varint(buf,i)
            else:size=8 if wire==1 else 4
            if size>len(buf)-i:raise ValueError('incomplete message')
            v=buf[i:i+size];i+=size
        else:raise ValueError('unknown wire format')
        yield tag,v
def field(b,n,default=b''):
    return next((v for k,v in proto(b) if k==n),default)

def antigravity(s):
    base=s.home/'.gemini'
    stores=[('桌面端',base/'antigravity/conversations'),('CLI',base/'antigravity-cli/conversations')]
    for platform in ('Library/Application Support','AppData/Roaming','.config'):
        p=s.home/platform/'orca/agy-sessions'
        if p.is_dir():stores.extend(('Orca',d)for d in p.glob('*/conversations'))
    seen=set()
    for source,folder in stores:
        if not folder.is_dir():continue
        refs=folder.parent/'conversation_summaries.db'
        exclude=set()
        if refs.exists():
            try:
                with database(refs) as c:
                    for r in c.execute("select conversation_id,workspace_uris,nesting_depth,agent_name from conversation_summaries"):
                        if r[2] or r[3] or re.search('(?:[/.-]acp-|/tmp/|/private/var/folders/|/infra-|/tmp[a-zA-Z_0-9]+)',r[1] or ''):exclude.add(r[0])
            except ERRORS:s.warning('Antigravity','部分会话来源无法分类')
        if next(folder.glob('*.pb'),None):s.warning('Antigravity','未统计旧版独立二进制会话')
        for f in folder.glob('*.db'):
            if f.is_symlink():continue
            try:
                with database(f) as c:
                    if not columns(c,'steps'):continue
                    human=source!='Orca' and f.stem not in exclude
                    if not c.execute('select 1 from steps limit 1').fetchone():continue
                    labels={}
                    if columns(c,'gen_metadata'):
                        for row in c.execute('select data from gen_metadata'):
                            head=field(row[0],1);use=field(head,4)
                            if use:labels[use]=field(head,19).lower().startswith(b'gemini')
                    for idx,typ,m in c.execute('select idx,step_type,metadata from steps where step_type in (14,15,23) order by idx'):
                        if not m:continue
                        md=dict(proto(m));ts=md.get(1,b'')
                        if not ts:continue
                        stamp=field(ts,1,0)*1000+field(ts,2,0)//1000000
                        if not s.start<=stamp<s.end:continue
                        if typ==14:
                            if not human:continue
                            payload=c.execute('select step_payload from steps where idx=?',(idx,)).fetchone()[0]
                            body=field(payload,19);text=(field(body,2) or field(field(body,3),1)).decode('utf-8','ignore')
                            if idx==0 and text.startswith(('[Orca','Migrate existing ')):human=False
                            if human and (text or field(body,7)):s.message('Antigravity',stamp,f.stem,text)
                            continue
                        raw=md.get(9)
                        if not raw:continue
                        use=dict(proto(raw));identity=use.get(7) or (f.stem,idx)
                        if identity in seen:continue
                        oi=use.get(3,0)
                        if (9 in use or 10 in use) and oi!=use.get(9,0)+use.get(10,0):
                            s.warning('Antigravity','跳过无法校验的用量记录');continue
                        tok=s.usage('Antigravity',stamp,use.get(2,0),oi,use.get(5,0),use.get(4,0))
                        if not tok:continue
                        seen.add(identity)
                        s.ag[source].update(calls=1,total=tok)
                        if labels.get(raw):s.ag['Gemini'].update(calls=1,total=tok)
            except ERRORS:s.warning('Antigravity')

def omp(s):
    p=s.home/'.omp/stats.db'
    if not p.is_file():return
    with database(p) as c:
        for t,i,o,r,w,n in c.execute('select timestamp,input_tokens,output_tokens,cache_read_tokens,cache_write_tokens,total_tokens from messages where total_tokens>0'):
            if sum(map(num,(i,o,r,w)))==n:s.usage('OMP',t,i,o,r,w)
            else:s.warning('OMP','已跳过分项不符的用量')
        if columns(c,'user_messages'):
            for t,sid,folder,chars in c.execute('select timestamp,session_file,folder,chars from user_messages'):
                if chars and not re.search(r'/private/tmp|[-/]tmp[-/]|[-/]acp-',folder or ''):s.message('OMP',t,sid)

def zcode(s):
    p=s.home/'.zcode/cli/db/db.sqlite'
    if not p.is_file():return
    with database(p) as c:
        names=columns(c,'message')
        if not names and columns(c,'model_usage'):
            for a in c.execute('select * from model_usage where computed_total_tokens>0'):
                s.usage('ZCode',a['started_at'],a['input_tokens'],a['output_tokens'],a['cache_read_input_tokens'],a['cache_creation_input_tokens'],incl=True)
            return
        valid=None
        if {'id','directory','task_type'}<=columns(c,'session'):
            valid={sid for sid,d,kind in c.execute('select id,directory,task_type from session')
                   if kind=='interactive' and not re.search(r'[/\\](?:tmp[a-zA-Z_0-9]+|.*-acp-[^/]+|[^/]*-mode-test(?:-[A-Za-z0-9]+)?)[/\\]?$',d or '')}
        for sid,t,raw in c.execute('select session_id,time_created,data from message'):
            if not s.start<=ms(t)<s.end:continue
            v=json.loads(raw)
            if v.get('role')=='assistant' and v.get('tokens'):
                u=v['tokens'];cache=u.get('cache') or {}
                i=num(u.get('input'));o=num(u.get('output'));r=num(cache.get('read'));w=num(cache.get('write'))
                total=num(u.get('total'))
                if total and total==i+o:s.usage('ZCode',t,i,o,r,w,incl=True)
                elif total and total==i+o+r+w:s.usage('ZCode',t,i,o,r,w)
                elif total:s.warning('ZCode','已跳过分项不符的用量')
            elif v.get('role')=='user' and valid is not None and sid in valid:
                sem=v.get('semantics')or{}
                if sem.get('origin')=='real_user' and sem.get('kind')=='user_prompt':s.message('ZCode',t,sid)

def hermes(s):
    p=s.home/'.hermes/state.db'
    if not p.is_file():return
    with database(p) as c:
        if columns(c,'session_model_usage'):
            sql='select first_seen,last_seen,input_tokens,output_tokens,cache_read_tokens,cache_write_tokens,api_call_count from session_model_usage'
        else:
            sql='select started_at,coalesce(ended_at,started_at),input_tokens,output_tokens,cache_read_tokens,cache_write_tokens,api_call_count from sessions'
        for start,end,i,o,r,w,n in c.execute(sql):
            if not start or not end:continue
            if ms(start)<s.start<=ms(end) or ms(start)<s.end<=ms(end):
                s.warning('Hermes','跨年度汇总未拆分，已排除');continue
            s.usage('Hermes',start,i,o,r,w,n)
        for t,sid,src,text in c.execute("select m.timestamp,m.session_id,s.source,m.content from messages m join sessions s on m.session_id=s.id where role='user'"):
            if src in ('cli','tui','local','dingtalk','wecom','telegram') and text and not text.startswith(('[','<system','<cron')):
                s.message('Hermes',t,sid,text)

def kimi(s):
    for f in (s.home/'.kimi-code/sessions').rglob('wire.jsonl'):
        if f.is_symlink():continue
        for r in lines(f):
            if not r.get('time'):continue
            if r.get('type')=='usage.record':
                u=r['usage']
                s.usage('Kimi Code',r['time'],u.get('inputOther'),u.get('output'),u.get('inputCacheRead'),u.get('inputCacheCreation'))
            if r.get('type')=='turn.prompt' and (r.get('origin')or{}).get('kind')=='user':
                blocks=r.get('input')or[]
                text=blocks if isinstance(blocks,str)else ''.join(b.get('text','') for b in blocks if isinstance(b,dict))
                if text and not text.startswith('Reply with '):s.message('Kimi Code',r['time'],str(f.parent),text)

def qoder(s):
    seen=set()
    for sub in ('.qoder-cn/projects','.qoder/projects'):
        for f in (s.home/sub).rglob('*.jsonl'):
            if f.is_symlink():continue
            for r in lines(f):
                m=r.get('message')or{}
                if not isinstance(m,dict) or not r.get('timestamp'):continue
                k=r.get('uuid') if r.get('type')=='user' else m.get('id')
                if not k or k in seen:continue
                if r.get('type')=='user' and (r.get('origin')or{}).get('kind')=='human':
                    seen.add(k);s.message('Qoder',r['timestamp'],r.get('sessionId')or f.stem)
                elif r.get('type')=='assistant' and m.get('usage'):
                    u=m['usage']
                    if s.usage('Qoder',r['timestamp'],u.get('input_tokens'),u.get('output_tokens'),
                               u.get('cache_read_input_tokens'),u.get('cache_creation_input_tokens')):seen.add(k)

def opencode(s):
    p=s.home/'.local/share/opencode/opencode.db'
    if not p.is_file():return
    with database(p) as c:
        roots={r[0] for r in c.execute('select id from session where parent_id is null')}
        for sid,t,data in c.execute('select session_id,time_created,data from message'):
            m=json.loads(data)
            if m.get('role')=='user' and sid in roots:s.message('OpenCode',t,sid)
            if m.get('role')=='assistant':
                u=m.get('tokens')or{};cache=u.get('cache')or{}
                i=num(u.get('input'));o=num(u.get('output'));r=num(cache.get('read'));w=num(cache.get('write'))
                total=num(u.get('total'));reason=num(u.get('reasoning'))
                if total==i+o+r+w+reason:s.usage('OpenCode',t,i,o+reason,r,w)
                elif total==i+o+r+w:s.usage('OpenCode',t,i,o,r,w)
                elif total==i+o and total:s.usage('OpenCode',t,i,o,r,w,incl=True)
                elif total:s.warning('OpenCode','未计入分项不符的记录')
                elif i+o+r+w:s.warning('OpenCode','缺少可核对的总量')

def chat_export(s,p):
    """Use only an explicitly supplied local ChatGPT conversations.json or timestamp groups."""
    data=json.loads(p.read_text(encoding='utf-8-sig'))
    if isinstance(data,dict):
        for sid,times in data.items():
            if isinstance(times,list):
                for t in times:
                    if type(t) in (int,float):s.message('ChatGPT',t,str(sid))
        return
    seen=set()
    for n,c in enumerate(data):
        tree=c.get('mapping') or {}
        key=c.get('current_node')
        chain=set()
        while key in tree and key not in chain:
            chain.add(key);key=tree[key].get('parent')
        for key in chain or tree.keys():
            m=tree[key].get('message') or {}
            if (m.get('author')or{}).get('role')!='user' or not m.get('create_time'):continue
            if (m.get('metadata')or{}).get('is_visually_hidden_from_conversation'):continue
            mid=m.get('id')or(n,key)
            if mid in seen:continue
            seen.add(mid)
            s.message('ChatGPT',m['create_time'],c.get('id')or str(n))
