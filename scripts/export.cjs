// Optional PNG and MP4 export for a trusted, locally generated replay.
'use strict';
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {pathToFileURL}=require('node:url'), {spawnSync}=require('node:child_process');
function playwright(){
 for (const moduleName of ['playwright','@playwright/test']) {
   try {return require(require.resolve(moduleName,{paths:[process.cwd(),__dirname]}));} catch {}
 }
 throw Error('请从已安装 Playwright 和 Chromium 的工作目录运行。');
}
function run(){
 const [, , html, poster, video] = process.argv;
 if(!html || !poster || !/\.html$/i.test(html) || !/\.png$/i.test(poster) || video&&!/\.mp4$/i.test(video))
   throw Error('node export.cjs input.html poster.png [movie.mp4]');
 for(const dest of [poster,video].filter(Boolean))if(fs.existsSync(dest))throw Error('目标文件已存在，请更换文件名。');
 const url=pathToFileURL(path.resolve(html)).href;
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'replay-'));
 return (async()=>{
   let browser;
   try{
    browser=await playwright().chromium.launch({headless:true});
    const p=await browser.newPage({viewport:{width:405,height:720},deviceScaleFactor:8/3,
      reducedMotion:'reduce',isMobile:true,offline:true});
    await p.route('**/*',r=>r.request().url().split('#')[0]===url?r.continue():r.abort());
    await p.goto(url+'#video');
    await p.waitForSelector('.ready .slide.on');
    await p.waitForFunction(()=>document.querySelector('#save')?.href.startsWith('data:image/png;base64,'),undefined,{timeout:11000});
    const png=await p.locator('#save').getAttribute('href');
    const dest=path.resolve(poster);
    fs.mkdirSync(path.dirname(dest),{recursive:true});
    fs.writeFileSync(dest,Buffer.from(png.split(',')[1],'base64'),{flag:'wx'});
    console.log('已导出 PNG 海报');
    if(!video)return;
    const n=await p.locator('.slide').count();
    const audio=await p.evaluate(()=>SCORE_MP3);
    for(let j=0;j<n;j++){
      await p.evaluate(idx=>window.framePage(idx),j);
      await p.evaluate(async()=>{
        const pic=document.querySelector('.on .picture,.on .jacket');
        if(pic){
          const src=getComputedStyle(pic).backgroundImage;
          if(src.startsWith('url(')){let img=new Image();img.src=src.slice(4,-1).replace(/^["']|["']$/g,'');await img.decode()}
        }
        await document.fonts.ready;
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      });
      await p.screenshot({path:path.join(tmp,String(j).padStart(2,'0')+'.png')});
    }
    await browser.close();browser=null;
    // The supplied track is looped or trimmed for this share cut.
    const seconds=n>=8?72:8*n;
    const args=['-hide_banner','-loglevel','error','-n','-framerate',n+'/'+seconds,'-i',path.join(tmp,'%02d.png')];
    if(audio){
      const track=path.join(tmp,'theme');
      fs.writeFileSync(track,Buffer.from(audio.split(',')[1],'base64'));
      args.push('-stream_loop','-1','-i',track,'-af','afade=in:st=0:d=0.35,afade=out:st='+(seconds-1.3)+':d=1.3','-c:a','aac','-b:a','160k')
    }
    const fades=['fps=24','format=yuv420p','setsar=1'];
    for(let i=1;i<n;i++){
      const t=i*seconds/n;
      fades.push("fade=out:st="+(t-.24)+":d=0.24:color=0x08192C:enable='between(t,"+(t-.26)+","+t+")'",
                 "fade=in:st="+t+":d=0.28:color=0x08192C:enable='between(t,"+t+","+(t+.30)+")'");
    }
    fs.mkdirSync(path.dirname(path.resolve(video)),{recursive:true});
    args.push('-vf',fades.join(','),'-c:v','libx264','-crf','17','-preset','fast','-threads','5','-movflags','+faststart','-map_metadata','-1','-t',String(seconds),path.join(tmp,'out.mp4'));
    const proc=spawnSync('ffmpeg',args,{stdio:'inherit'});
    if(proc.status!==0)throw Error('视频导出失败，请核对 FFmpeg、libx264 和音频解码支持。海报已保留。');
    fs.copyFileSync(path.join(tmp,'out.mp4'),video,fs.constants.COPYFILE_EXCL);
    console.log('已导出竖屏视频');
   } finally{
    if(browser)await browser.close();
    fs.rmSync(tmp,{recursive:true,force:true})
   }
 })()
}
Promise.resolve().then(run).catch(e=>{console.error(e.message.slice(0,180));process.exitCode=1});
