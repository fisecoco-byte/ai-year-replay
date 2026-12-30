#!/usr/bin/env python3
"""Create a one-file annual AI replay without uploading its inputs."""
import sys
sys.dont_write_bytecode = True
import argparse, base64, json, re, os, tempfile
from datetime import datetime
from pathlib import Path
from sources import Ledger, NAMES, WORDS, FIELDS

ASSETS=Path(__file__).resolve().parents[1]/'assets'
ART=('cover','train','night','day','tape','cinema','dawn','books')
TYPES={'webp':'image/webp','jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png',
       'mp3':'audio/mpeg','m4a':'audio/mp4','wav':'audio/wav','ogg':'audio/ogg'}

def media(p,kind):
    """Validate local media type, then embed bytes, never file names or URLs."""
    ext=p.suffix.lower().lstrip('.')
    if not p.is_file() or p.stat().st_size>80*1024*1024 or not TYPES.get(ext,'').startswith(kind+'/'):
        raise ValueError('素材不存在、超过 80 MB 或格式不支持')
    b=p.read_bytes()
    valid={'png':b.startswith(b'\x89PNG\r\n\x1a\n'),'jpeg':b.startswith(b'\xff\xd8\xff'),
           'jpg':b.startswith(b'\xff\xd8\xff'),'webp':b[:4]==b'RIFF' and b[8:12]==b'WEBP',
           'mp3':b[:3]==b'ID3' or (len(b)>1 and b[0]==255 and b[1]&224==224),
           'wav':b[:4]==b'RIFF' and b[8:12]==b'WAVE','ogg':b.startswith(b'OggS'),
           'm4a':b[4:8]==b'ftyp'}
    if len(b)<32 or not valid[ext]:raise ValueError('素材文件头与格式不符')
    return 'data:'+TYPES[ext]+';base64,'+base64.b64encode(b).decode('ascii')

def check(d):
    """An allowlist, not a filter on arbitrary prompts."""
    def must(ok):
        if not ok:raise ValueError('导出中止，未通过结构或一致性检查')
    def ints(x):
        if type(x) is list:
            for v in x:ints(v)
        else:must(type(x) is int and 0<=x<=9007199254740991)
    stats={'year','span','days','messages','sessions','follow','streak','multi','most','peak','suffix','months','hours'}
    datefields={'first','until','streakStart','latest','lateDate'}
    must(set(d)==stats|datefields|{'sources','agents','totals','phrases','methods'})
    for k in stats:ints(d[k])
    for k in datefields:must(d[k]=='' or re.fullmatch(r'\d{2}[.:]\d{2}',d[k]))
    must(d['methods']in ([],['CC Switch']))
    for row in d['sources']:must(len(row)==4 and row[0] in NAMES);ints(row[1:])
    for w,n,t in d['phrases']:must(w in WORDS);ints([n,t])
    must(sum(r[1] for r in d['sources'])==d['messages'])
    if d['months']:
        must(len(d['months'])==12 and len(d['hours'])==24)
        must(sum(d['hours'])==d['messages']==sum(sum(m[5]) for m in d['months']))
    else:must(not any(d[z] for z in ('hours','phrases','latest','lateDate','streakStart')))
    must(d['sessions']==sum(r[2]for r in d['sources']))
    must(set(d['totals'])==set(FIELDS))
    must(len(d['agents'])==len({a['name'] for a in d['agents']}))
    for a in d['agents']:
        extra={'bySource','geminiCalls','geminiTotal'} if a['name']=='Antigravity' else set()
        must(a['name'] in NAMES and set(a)==set(FIELDS)|{'name'}|extra)
        for k in (set(FIELDS)|extra)-{'bySource'}:ints(a[k])
        for row in a.get('bySource',[]):
            must(row[0]in ('桌面端','CLI','Orca') and len(row)==3);ints(row[1:])
        must(a['total']==a['input']+a['output'] and a['input']>=a['read']+a['write'])
    for k,v in d['totals'].items():ints(v);must(v==sum(a[k]for a in d['agents']))

def tok(n):
    return f'{n/1e8:.2f} 亿' if n>=1e8 else f'{n/1e4:.2f} 万' if n>=1e4 else f'{n:,}'

def story(d):
    check(d)
    n=d['messages'];v=d['sessions'];a=d['agents'];by={r['name']:r for r in a}
    stats=d['totals'];tools=len(a);h=d['hours'] or [0]*24;i=h.index(max(h));hrs=sum(h[:5])
    active=d['days'];span=d['span'];peak=d['peak']
    words=d['phrases'];chosen=words[0] if words and words[0][1]>1 else None
    lead=d['sources'][0] if n else None
    x={k:str(d[k]) for k in ['year','first','until','span','days']}
    x.update(messages=f'{n:,}',sessions=f'{v:,}',tools=str(tools),calls=f"{stats['calls']:,}")
    x['title']=chosen[0] if chosen else '再会'
    if chosen:
        w,c,ss=chosen
        x['teaser']=f'这一年，有句话，你单独发了 <em>{c:,}</em> 次。'
        x['closing']=f'在 <em>{ss:,} 段</em>对话中，<br>你有 <em>{c:,} 次</em>只发了这句话。'
    elif n:
        x['teaser']=f'这一年，<em>{n:,} 条</em>消息，留下了怎样的节奏？'
        x['closing']=f'这一年，有 <em>{active} 天</em>，<br>你给 AI 写下了自己的问题。'
    else:
        x['teaser']=f'本机记录了 <em>{stats["calls"]:,} 次</em>模型调用。'
        x['closing']=f'把 <em>{tok(stats["total"])}</em> Token，<br>收进这张唱片。'
    x['shortScope']=' · '.join(z[0] for z in d['sources'] if z[0] in ('Codex','Claude Code')) or '常用短句'
    if chosen:x['closing']=x['shortScope']+'<br>'+x['closing']
    x['mini']=f'{active} 个活跃日　·　{v:,} 段对话　·　{n:,} 条消息' if n else f"{tools} 款工具　·　{tok(stats['total'])} Token"
    x['ab']=(f'最常用的 {lead[0]} 里，<br>留下了 <em>{lead[1]:,} 条</em>消息。' if lead else '')
    x['ac']=(f'有 <em>{d["multi"]} 天</em>，你用过不止一款工具。<br>最多的一天，用到了 <em>{d["most"]} 款</em>。'
             if d['multi'] else f'最热闹的一天，你发了 <em>{peak:,} 条</em>消息。')
    x['follow']=f'有 <em>{d["follow"]:,} 段</em>，等来了你的下一句。' if d['follow'] else '每一次提问都是一个开头。'
    x['streak']=f'从 {d["streakStart"]} 起，你连续来了 <em>{d["streak"]} 天</em>。' if d['streak']>1 else f'最忙的一天，留下了 <em>{peak:,} 条</em>消息。'
    x['hour']=str(i);x['window']=f'{i:02d}:00 到 {i+1:02d}:00';x['hourcount']=f'{h[i]:,}'
    x['when']=d['lateDate'];x['late']=d['latest'];x['nightTitle']='一天的刻度'
    x['night']='这一天凌晨，<br>你还在给 AI 发消息。' if hrs else '这是按一天的时钟来看，<br>你发出消息最晚的时刻。'
    x['quote']='夜深了，光标还在闪。' if hrs or sum(h[22:]) else '每一天，都有自己的节奏。'
    x['nightTail']=f'零点到五点，你留下了 <em>{hrs:,} 条</em>消息。' if hrs else f'晚饭前的 16 到 18 点，<br>你发了 <em>{sum(h[16:18]):,} 条</em>消息。'
    x['catch']='常用的短句，<br>也有自己的节奏。'
    x['few']=f'有 <em>{d["suffix"]:,} 条</em>消息中出现了「一下」。' if d['suffix'] else '有些时候，几个字就够了。'
    shown=words[1:4] if chosen else words[:3]
    x['refrain']=''.join(f'<li><span>{w}</span><i style="--p:{100*k/shown[0][1]:.1f}%"></i><b>{k:,} 次</b></li>'for w,k,_ in shown)
    x['duet']='本机用量记录'
    x['lead']=x['second']=''
    if tools:
        one=by.get('Antigravity') or a[0]
        two=next((r for r in ([by['ZCode']] if 'ZCode' in by else [])+a if r!=one),None)
        def line(rec):
            return f'{rec["name"]} 留下 <em>{rec["calls"]:,} 次</em>调用记录，<br>共处理 <em>{tok(rec["total"])}</em> Token。'
        x['lead']=line(one)
        if one.get('geminiCalls'):
            x['lead']+=f'<br>其中 Gemini 占 <em>{one["geminiCalls"]:,} 次</em>。'
        x['second']=line(two) if two else f'这一年本机记录了<br><em>{tok(one["output"])}</em> 个输出 Token。'
    lacking=[r[0]for r in d['sources'] if r[0]not in by]
    x['coverage']=('以下工具未取得可核实的用量，仅计发言。'+'、'.join(lacking)+'。' if lacking else '')
    x['sourcesNote']=('Claude Code 使用 CC Switch 本地日汇总，之后的日期取可读日志。' if d['methods'] else '')+('Gemini 仅计入本地 Antigravity 内明确标注的记录。' if 'Antigravity' in by else '')+'缺失的用量不估算，统计不代表完整账单。'
    return x

def render(d,art_dir=None,music=None,mute=False):
    values=story(d)
    s=(ASSETS/'template.html').read_text(encoding='utf-8')
    if not d['messages']:s=remove_scene(s,'intro')
    if not d['months']:
        for scene in ('numbers','pm','late'):
            s=remove_scene(s,scene)
    if not d['totals']['total']:
        for scene in ('books','records','film'):s=remove_scene(s,scene)
    if not values['refrain'] and not d['suffix']:s=remove_scene(s,'bit')
    img={};custom=[]
    if art_dir and not art_dir.is_dir():raise ValueError('找不到自定义插画目录')
    for name in ART:
        match=next((art_dir/(name+'.'+ext) for ext in ('webp','png','jpg','jpeg') if (art_dir/(name+'.'+ext)).exists()),None) if art_dir else None
        if match:custom.append(name)
        img[name]=media(match or ASSETS/(name+'.webp'),'image')
    audio='' if mute else media(music or ASSETS/'theme.mp3','audio')
    values['mediaNote']=('静音版。' if mute else '配乐使用自选音频。' if music else '默认配乐由 Sound 生成。')
    if len(custom)<len(ART):values['mediaNote']+='默认插画由 imagegen 创作。'
    if custom:values['mediaNote']+=f'其中 {len(custom)} 幅为自选插画。'
    if art_dir:
        print('自定义插画',', '.join(custom) or '无','｜内置插画',', '.join(n for n in ART if n not in custom)or'无')
    assets=':root{'+''.join('--'+name+':url("'+uri+'");'for name,uri in img.items())+'}'
    s=re.sub(r'@@(\w+)@@',lambda m:values[m[1]],s)
    s=s.replace('__DATA__',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
    text=lambda p:(ASSETS/p).read_text(encoding='utf8')
    s=s.replace('/*__CSS__*/',assets+text('style.css')+text('film.css'))
    s=s.replace('/*__JS__*/',text('replay.js')).replace('__AUDIO__',audio)
    if re.search(r'@@\w+@@|__DATA__|__POSTER__|__ART_NOTES__',s):raise ValueError('模板未完整填充')
    return s

def remove_scene(s,scene):
    return re.sub(r'<section class="slide (?:scene )?'+scene+r'".*?</section>', '',s,flags=re.S)

def cli():
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(errors='backslashreplace')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--year',type=int,default=datetime.now().year)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--only',help='Comma-separated tool names, e.g. Codex,Antigravity,ZCode')
    parser.add_argument('--chatgpt',type=Path,help='Explicitly supplied ChatGPT conversations.json')
    parser.add_argument('--art-dir',type=Path,help='Override some or all scene illustrations')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--music',type=Path)
    group.add_argument('--no-music',action='store_true')
    parser.add_argument('--force',action='store_true',help='Replace an existing HTML report')
    opt=parser.parse_args()
    if not 2000<=opt.year<=datetime.now().year:parser.error('请指定有效的过去或当前年份')
    out=opt.out or Path.cwd()/f'{opt.year}-AI-Replay.html'
    if out.suffix.lower()!='.html' or out.is_symlink():parser.error('请使用普通 .html 文件路径')
    if out.exists() and not opt.force:parser.error('输出已存在，请换文件名或明确使用 --force')
    names=NAMES
    if opt.only:
        names=[next((k for k in NAMES if k.casefold()==v.strip().casefold()),None) for v in opt.only.split(',')]
        if not all(names):parser.error('可选工具为 '+', '.join(NAMES))
    if opt.chatgpt and not opt.chatgpt.is_file():parser.error('找不到指定的 ChatGPT 导出文件')
    ledger=Ledger(Path.home(),opt.year,names)
    tmp=None
    try:
        d=ledger.collect(opt.chatgpt)
        s=render(d,opt.art_dir,opt.music,opt.no_music)
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile('w',dir=out.parent,delete=False,encoding='utf8')as fp:
            tmp=Path(fp.name);fp.write(s)
        if out.exists() and not opt.force:raise ValueError('输出已存在，换一个文件名再运行')
        os.replace(tmp,out)
        print(f"已生成 {out.name} ｜ {d['days']} 个活跃日 ｜ {d['messages']:,} 条发言 ｜ {d['sessions']:,} 段对话")
        print('可核实的 Token',f"{d['totals']['total']:,}" if d['agents'] else '无记录')
        print('发言来源',', '.join(r[0] for r in d['sources'])or'无')
        print('用量来源',', '.join(r['name']for r in d['agents'])or'无')
    except (OSError,ValueError) as exc:
        print('未生成报告。',str(exc) if type(exc)==ValueError else '请检查素材、存储空间与目录权限。',file=sys.stderr)
        return 2
    finally:
        if tmp and tmp.exists():tmp.unlink()
        for tool,note in sorted(ledger.warnings):print(tool,note,file=sys.stderr)
    return 0
if __name__=='__main__':sys.exit(cli())
