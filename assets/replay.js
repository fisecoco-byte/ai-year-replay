'use strict';
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const slides=$$('.slide'),app=$('#app'),score=$('#score'),music=$('#music'),notes=$('#notes'),fmt=n=>n.toLocaleString('en-US'),pad=x=>String(x).padStart(2,'0');
const busiest=D.months.findIndex(v=>v[4]===D.peak),peakHour=D.hours.indexOf(Math.max(...D.hours));
let page=0,month=busiest,userSilenced=false,activeTrack=0,toastTimer,hasStarted=false;
const part=location.hash.slice(1), filming=part==='video', posterMode=part==='poster';
function alertText(msg){
 clearTimeout(toastTimer);$('#toast').textContent=msg;$('#toast').classList.add('show');toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),1900)
}
function audioURL(uri){
 const raw=atob(uri.slice(uri.indexOf(',')+1)), bytes=new Uint8Array(raw.length);
 for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
 return URL.createObjectURL(new Blob([bytes],{type:uri.slice(5,uri.indexOf(';'))}));
}
if(!SCORE_MP3){music.hidden=true;userSilenced=true}else if(!filming&&!posterMode)score.src=audioURL(SCORE_MP3);
score.volume=.56;
function soundIcon(){
 let on=!score.paused;
 music.setAttribute('aria-pressed',String(on));
 music.title=on?'关闭配乐':'播放配乐';
 music.setAttribute('aria-label',music.title);
}
async function play(){
 if(filming||posterMode||userSilenced)return;
 try{await score.play()}catch(e){if(e.name!=='AbortError')alertText('请点右上角音符播放配乐')}
 soundIcon()
}
music.onclick=()=>{
 if(score.paused){userSilenced=false;play()}
 else{userSilenced=true;score.pause();soundIcon()}
};
score.onpause=score.onplaying=soundIcon;
soundIcon();
let wasPlaying=false;
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){wasPlaying=!score.paused;score.pause()}
 else if(wasPlaying){play();wasPlaying=false}
});

function showNotes(e){
 setAuto(false);
 notes.showModal();
 const area=$('.modcopy'), anchor=e?.currentTarget?.id==='toknotes'?$('#tokenScope'):null;
 area.scrollTop=0;
 if(anchor)area.scrollTop=anchor.getBoundingClientRect().top-area.getBoundingClientRect().top-10
}
if($('#toknotes'))$('#toknotes').onclick=showNotes;
$('#info').onclick=showNotes;if($('#breakdown'))$('#breakdown').onclick=showNotes;
$('#close').onclick=()=>notes.close();
notes.addEventListener('click',e=>{if(e.target===notes){const b=notes.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)notes.close()}});
$('tbody').innerHTML=D.sources.map(r=>'<tr>'+r.map(v=>'<td>'+fmt(v)+'</td>').join('')+'</tr>').join('');
function paintDust(){
 let seed=929;const random=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
 for(let sky of $$('.sky,.rain')){
  let rain=sky.classList.contains('rain');
  for(let k=0;k<(rain?63:92);k++){
   let dot=document.createElement('i'),size=(.9+random()*2.0)+'px';
   dot.style.cssText='left:'+random()*111+'%;animation-delay:'+(-random()*6)+'s;animation-duration:'+(rain?.8+random():2+random()*5)+'s;'+(rain?'transform:rotate(9deg)':'width:'+size+';height:'+size+';top:'+random()*87+'%;');
   sky.appendChild(dot)
  }
 }
}
paintDust();
function setMonth(i){
 month=(i+12)%12;
 let [m,count,days,d,peak]=D.months[month];
 $('#mm').textContent=m+' 月';
 $('#mc').innerHTML=fmt(count)+' <small>条</small>';
 $('#md').textContent='活跃 '+days+' 天';
 $('#monthly').innerHTML=!count?m+' 月没有可用记录':m+' 月 '+d+' 日，'+(peak===D.peak?'单日最高':'当月最高')+' <em>'+peak+' 条</em>';
 $$('#rays g').forEach((g,j)=>{g.classList.toggle('sel',j===month);g.setAttribute('aria-pressed',String(j===month))})
}
function makeDisc(){
 let n=D.months.reduce((n,x)=>n+x[5].length,0),i=0;
 const pos=(a,r)=>[Math.sin(a)*r,-Math.cos(a)*r].map(x=>x.toFixed(2));
 const arc=(r,a,b,f=1)=>'A'+r+' '+r+' 0 0 '+f+' '+pos(b,r).join(' ');
 let items=[];
 for(let j=0;j<D.months.length;j++){
  let [m,c,d,peak,val,days]=D.months[j];
  let angle=j=>2*Math.PI*j/n-.18;
  let a=angle(i),b=angle(i+days.length),center=(a+b)/2;
  let lines=days.map(v=>{
   let x=angle(i+++.5),[x1,y1]=pos(x,170),[x2,y2]=pos(x,173+v/Math.max(1,D.peak)*80);
   return '<line class="level '+(!v?'zero':'')+'" x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'"/>'
  }).join('');
  let [x,y]=pos(center,282);
  let land='M'+pos(a,148).join(' ')+'L'+pos(a,302).join(' ')+arc(302,a,b)+'L'+pos(b,148).join(' ')+arc(148,b,a,0)+'Z';
  items.push('<g tabindex="0" role="button" aria-label="'+m+' 月，'+fmt(c)+' 条消息">'+lines+'<path class="rim" d="M'+pos(a+.025,259).join(' ')+arc(259,a+.025,b-.025)+'"/><text x="'+x+'" y="'+y+'" dominant-baseline="central" text-anchor="middle">'+m+'月</text><path class="land" d="'+land+'"/></g>');
 }
 $('#rays').innerHTML=items.join('');
 $$('#rays g').forEach((g,i)=>{g.onclick=()=>setMonth(i);g.onkeydown=e=>{if(e.key===' '||e.key==='Enter'){setMonth(i);e.preventDefault();e.stopPropagation()}}});
 $('#plus').onclick=()=>setMonth(month+1);$('#minus').onclick=()=>setMonth(month-1);setMonth(busiest)
}
if(D.months.length)makeDisc();
function setHour(i){
 $$('#hourly button').forEach((item,n)=>item.setAttribute('aria-pressed',String(i===n)));
 $('.hour-readout').innerHTML='<span>'+pad(i)+':00 – '+pad(i+1)+':00</span><span>'+fmt(D.hours[i])+' 条消息</span>'
}
if(D.hours.length)D.hours.forEach((n,i)=>{
 const btn=document.createElement('button');let h=Math.max(1,n/Math.max(...D.hours)*100);
 btn.style.setProperty('--amt',h+'%');
 btn.setAttribute('aria-label',i+' 时，'+n+' 条消息');
 btn.onclick=()=>setHour(i);
 btn.onpointerenter=e=>{if(e.pointerType==='mouse')setHour(i)};
 btn.onfocus=()=>setHour(i);
 $('#hourly').appendChild(btn)
});
if(D.hours.length)setHour(peakHour);
const artwork=['cover','night','train','cinema','tape','day','books'];
const tok=n=>n>=1e8?(n/1e8).toFixed(2)+' 亿':n>=1e4?(n/1e4).toLocaleString('en-US',{maximumFractionDigits:1})+' 万':fmt(n);
const T=D.totals;
if(T.total)$('#bigTotal').textContent=fmt(T.total);
$('.tokenSummary').innerHTML=[['输入总量',T.input],['其中缓存读取',T.read],['其中缓存写入',T.write],['输出总量',T.output]].map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+fmt(v)+'</dd></div>').join('');
$('#agentDetails').innerHTML=D.agents.map(a=>'<details><summary><b>'+a.name+'</b><span>'+tok(a.total)+' Token</span></summary><dl class="tokenSummary">'+[['用量记录（次）',a.calls],['总处理量',a.total],['输入（含缓存）',a.input],['其中缓存读取',a.read],['其中缓存写入',a.write],['输出',a.output]].map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+fmt(v)+'</dd></div>').join('')+'</dl>'+(a.bySource?'<p>'+a.bySource.map(v=>v[0]+' '+fmt(v[1])+' 次').join('，')+'。其中明确标为 Gemini 的记录共 '+fmt(a.geminiCalls)+' 次，合计 '+fmt(a.geminiTotal)+' Token，已包含在 Antigravity 用量中。</p>':'')+'</details>').join('');
function updateBook(i){
 if(!T.total)return;
 const value=[T.total,T.total-T.read,T.output][i],books=value/150000,years=books/365;
 $$('.units button').forEach((b,k)=>b.setAttribute('aria-pressed',String(k===i)));
 let [n,u]=tok(value).split(' ');
 $('#bill').textContent=n;
 $('#billunit').textContent=(u?u+' ':'')+'Token';
 let reading=years>=1?fmt(Math.round(years*10)/10)+' 年':fmt(Math.ceil(books))+' 天';
 let qty=books>=10000?(books/10000).toFixed(2)+' 万本':fmt(Math.round(books))+' 本';
 $('#booksText').innerHTML=books>=1?'如果把它们印成书，约有 <em>'+qty+'</em>。<br>每天读一本，约需 <em>'+reading+'</em>。':value?'按每页 500 Token 换算，<br>约有 <em>'+fmt(Math.round(value/500*100)/100)+' 页</em>。':'这部分未记录到用量。';
 $('#explain').textContent=['其中 '+(T.read/T.total*100).toFixed(2)+'% 来自缓存读取。','已扣除 '+tok(T.read)+' 个缓存读取 Token。','只看模型输出，已扣除全部输入。'][i];
}
$$('.units button').forEach((b,i)=>b.onclick=()=>updateBook(i));
updateBook(0);
function pickAgent(i){
 if(!T.total)return;
 activeTrack=i;
 $$('.track').forEach((item,n)=>item.setAttribute('aria-pressed',String(n===i)));
 const a=D.agents[i];
 $('.jacket').style.backgroundImage='var(--'+artwork[i%artwork.length]+')';
 $('.album-title').textContent=a.name;
 $('#agentText').innerHTML='<span><b>'+fmt(a.calls)+'</b> 次调用记录　·　占总量 <b>'+(100*a.total/T.total).toFixed(2)+'%</b></span><br><span>输入 '+tok(a.input)+'　·　输出 '+tok(a.output)+'</span>';
}
if(D.agents.length>7)$('.records').classList.add('longlist');
D.agents.forEach((a,i)=>{
 const btn=document.createElement('button');btn.className='track';
 btn.innerHTML='<span class="num">'+pad(i+1)+'</span><span class="eq" aria-hidden="true"><i></i><i></i><i></i><i></i></span>'+a.name+'<b>'+tok(a.total)+'</b>';
 btn.setAttribute('aria-label',a.name+'，'+fmt(a.total)+' Token，查看详情');
 btn.onclick=()=>pickAgent(i);
 $('#tracklist').appendChild(btn)
});
pickAgent(0);
let automatic=false,autoFrame=0,startTime=0;
const auto=$('#auto'),autoDurations=[0,7800,8250,11000,6900,7100,10500,7600,9300,0];
function frameAdvance(t){
 if(!automatic)return;
 if(document.hidden||notes.open){setAuto(false);return}
 const v=(t-startTime)/autoDurations[page];
 $('#progress').style.setProperty('--percent',Math.max(0,Math.min(1,v))*100+'%');
 if(v>=1){
  go(page+1,true);startTime=t;
  $('#progress').style.setProperty('--percent','0%')
 }
 if(automatic)autoFrame=requestAnimationFrame(frameAdvance)
}
function setAuto(on){
 automatic=on&&!filming&&page>0&&page<slides.length-1;
 app.classList.toggle('autoplay',automatic);
 auto.setAttribute('aria-pressed',String(automatic));
 auto.title=automatic?'暂停自动翻页':'开始自动翻页';auto.setAttribute('aria-label',auto.title);
 cancelAnimationFrame(autoFrame);$('#progress').style.setProperty('--percent','0%');
 if(automatic){startTime=performance.now();autoFrame=requestAnimationFrame(frameAdvance)}
}
auto.onclick=()=>{setAuto(!automatic);alertText(automatic?'已开启自动翻页':'已暂停自动翻页')};
const last=slides.length-1;
for(let i=1;i<=last;i++){
 const button=document.createElement('button');button.setAttribute('aria-label','第 '+i+' 章，'+slides[i].dataset.name);
 button.onclick=()=>go(i);button.title=slides[i].dataset.name;$('#progress').appendChild(button)
}
function go(to,init=false){
 if(to<0||to>last||(!init&&to===page)||notes.open)return;
 if(to>0&&!hasStarted){hasStarted=true;play()}
 if(!init)setAuto(false);
 const focused=document.activeElement;
 page=to;app.dataset.page=page;
 slides.forEach((s,j)=>{s.classList.toggle('on',j===to);s.inert=j!==to;s.setAttribute('aria-hidden',String(j!==to))});
 $('#footer').hidden=page===0;
 $('#chapIndex').textContent=pad(to);$('#chapTitle').textContent=slides[to].dataset.name;
 $('#sceneName').textContent=to?pad(to)+'  /  '+slides[to].dataset.name:'年度回放';
 $('#next').hidden=page===last;
 $('#auto').hidden=page===last||page===0;
 if(!to||to===last)setAuto(false);
 $$('#progress button').forEach((btn,i)=>{
  if(i===page-1)btn.setAttribute('aria-current','step');else btn.removeAttribute('aria-current');
  btn.classList.toggle('past',i<page-1)
 });
 $('#live').textContent=slides[to].getAttribute('aria-label');
 if(focused&&focused.matches(':focus-visible')&&focused!==document.body&&(focused.closest('[inert]')||focused.hidden)){
   const target=page?(page===last?$('#save'):$('#next')):$('#start');target.focus({preventScroll:true})
 }
}
$('#start').onclick=()=>{
  go(1);
  if(!filming&&!posterMode&&!matchMedia('(prefers-reduced-motion: reduce)').matches)setAuto(true)
 };$('#back').onclick=()=>go(page-1);$('#next').onclick=()=>go(page+1);
$('#replay').onclick=()=>{if(SCORE_MP3)score.currentTime=0;if(D.hours.length){setHour(peakHour);setMonth(busiest)}pickAgent(0);updateBook(0);play();go(0)};
document.addEventListener('keydown',e=>{
 if(notes.open||e.metaKey||e.ctrlKey||e.altKey||e.defaultPrevented)return;
 if(e.key===' '&&e.target.closest('button,a,[role=button]'))return;
 if(e.key==='Home'||e.key==='End'){go(e.key==='Home'?0:last);e.preventDefault();return}
 const sign=['ArrowRight','ArrowDown','PageDown',' '].includes(e.key)?1:['ArrowLeft','ArrowUp','PageUp'].includes(e.key)?-1:0;
 if(sign){e.preventDefault();if(!e.repeat)go(page+sign)}
});
let touch=null;
app.addEventListener('touchstart',e=>{touch=e.touches.length===1?e.touches[0]:null},{passive:true});
app.addEventListener('touchcancel',()=>touch=null);
app.addEventListener('touchend',e=>{
 if(!touch||e.changedTouches.length!==1||notes.open)return;
 let t=e.changedTouches[0],x=touch.clientX-t.clientX,y=touch.clientY-t.clientY;
 touch=null;
 if(Math.max(Math.abs(x),Math.abs(y))<44)return;
 if(e.cancelable)e.preventDefault();
 go(page+Math.sign(Math.abs(y)>Math.abs(x)?y:x));
},{passive:false});
let previous=0,distance=0,locked=0;
app.addEventListener('wheel',e=>{
 if(notes.open||e.ctrlKey||e.metaKey)return;
 const now=performance.now(),delta=Math.abs(e.deltaX)>Math.abs(e.deltaY)?e.deltaX:e.deltaY;
 if(now-previous>170||delta*distance<0)distance=0;
 if(now<locked){previous=now;return}
 distance+=delta*(e.deltaMode?20:1);previous=now;
 if(Math.abs(distance)>45){go(page+Math.sign(distance));distance=0;locked=now+750}
},{passive:true});
$$('.monthstage,#tracklist,.units,.clock').forEach(n=>n.addEventListener('pointerdown',()=>setAuto(false)));
 $('#app').addEventListener('focusin',e=>{if(e.target.closest('#rays,#tracklist,.units,.clock,.monthstage'))setAuto(false)});
 go(0,true);
if(filming){document.body.classList.add('shoot');window.framePage=p=>go(p,true)}
if(posterMode){document.body.classList.add('artprint')}

$('#messageDetail').hidden=!D.messages;
$('#tokenDetail').hidden=!T.total;
function paintPoster(cover){
 const c=document.createElement('canvas');c.width=1080;c.height=1920;
 const g=c.getContext('2d');g.scale(2.4,2.4);
 const gold='#ffca79',paper='#fff5db',body=' "PingFang SC","Microsoft YaHei",sans-serif',roman=' Baskerville,"Times New Roman",serif';
 function put(v,x,y,size,font,color,alignment='left',weight='',max=390){
   g.font=(weight?weight+' ':'')+size+'px'+font;
   g.fillStyle=color;g.textAlign=alignment;g.fillText(v,x,y,max)
 }
 g.fillStyle='#081a30';g.fillRect(0,0,450,800);
 const w=cover.naturalWidth,h=cover.naturalHeight,k=Math.max(450/w,535/h);
 g.save();g.beginPath();g.rect(0,180,450,535);g.clip();
 g.drawImage(cover,(450-w*k)*.91,180+(535-h*k)*.5,w*k,h*k);g.restore();
 const shade=g.createLinearGradient(0,180,0,715);
 for(const [y,color]of [[0,'#081a30'],[.21,'#081a3030'],[.36,'#081a3000'],[.76,'#06152400'],[1,'#061524']])shade.addColorStop(y,color);
 g.fillStyle=shade;g.fillRect(0,180,450,535);g.fillStyle='#061524';g.fillRect(0,715,450,85);
 put('✦   A I   R E P L A Y',32,55,13,body,paper,'left','600');
 put(D.year,414,58,36,roman,gold,'right','italic');
 put('我的年度 AI 单曲',34,108,15,body,gold,'left','600');
 const title=$('.finaltitle').textContent;
 put(title,7,189,73,' "Songti SC",serif',paper,'left','bold',420);
 const word=D.phrases[0],totalTitle=T.total?tok(T.total)+' Token':'AI REPLAY';
 const caption=word&&word[1]>1?'我有 '+fmt(word[1])+' 次，只发了这句话。':D.messages?'我和 AI 聊了 '+fmt(D.sessions)+' 段对话。':'处理了 '+totalTitle+'。';
 put(caption,33,232,18,body,paper,'left','500');
 put(D.year+'.'+D.first+'  —  '+D.until,33,258,14,body,paper);
 const stats=D.messages?[[D.days,'活跃天数'],[D.sessions,'对话数'],[D.messages,'发出的消息']]:[[D.agents.length,'本地工具'],[T.calls,'调用记录'],[tok(T.output),'输出 Token']];
 stats.forEach(([v,label],i)=>{
   put(fmt(v),88+137*i,681,40,roman,gold,'center','italic',128);put(label,88+137*i,707,13,body,paper,'center')
 });
 g.fillStyle='#ffedbb66';g.fillRect(30,733,390,.6);
 put('年度用量',31,766,13,body,paper);
 put(T.total?totalTitle:'未提供 Token 数据',419,766,16,body,gold,'right','500',280);
 return c.toDataURL('image/png')
}
let poster=async()=>{
 const pic=new Image(),url=getComputedStyle(document.documentElement).getPropertyValue('--cover').trim();
 pic.src=url.slice(4,-1).replace(/^["']|["']$/g,'');
 await pic.decode();await document.fonts.ready;
 $('#save').href=paintPoster(pic)
};
$('#save').onclick=e=>{if(!$('#save').hasAttribute('href')){e.preventDefault();alertText('正在准备海报，请稍后再试')}};
poster().catch(()=>{$('#save').hidden=true});
document.documentElement.classList.add('ready');
