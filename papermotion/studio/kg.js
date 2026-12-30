'use strict';
// Preview and download of the KG print files written by idea-cards/kg.py. The files are never re-encoded.
const $=id=>document.getElementById(id);
const KINDS={raster:'光栅版（要盖膜）',static:'静态版（不盖膜）',calibration:'校准片（先印）'};
const groups={},picked=new Set(),linear=Float32Array.from({length:256},(_,v)=>(v/255)**2.2);
const gamma=Uint8ClampedArray.from({length:4097},(_,v)=>255*(v/4096)**(1/2.2)+.5);
let report,kind='raster',current,view='full',source=null,timer=0;

async function start(){
  report=await (await fetch('kg.json')).json();
  if(!report.cards){$('empty').hidden=false;return}
  const card=(dir,r)=>({path:`kg/${dir}/${r[dir]}`,file:r[dir],name:`${r.no} ${r.title}`,tilted:r.tilted});
  groups.raster=report.cards.map(r=>card('raster',r));
  groups.static=report.cards.map(r=>card('static',r));
  groups.calibration=report.calibration.map((c,i)=>({path:'kg/calibration/'+c.file,file:c.file,name:`校准片 ${'AB'[i]}`,tilted:false}));
  for(const [key,text] of Object.entries(KINDS)){
    const b=document.createElement('button');b.textContent=text;b.dataset.kind=key;b.onclick=()=>choose(key);$('kinds').append(b);
  }
  $('main').hidden=false;choose('raster');count();
}

function choose(key){
  kind=key;view=key==='static'?'paper':'full';
  for(const b of $('kinds').children)b.setAttribute('aria-pressed',b.dataset.kind===key);
  $('list').replaceChildren(...groups[key].map(item=>{
    const li=document.createElement('li'),thumb=document.createElement('button'),img=new Image(),label=document.createElement('label'),box=document.createElement('input');
    img.src=item.path;img.loading='lazy';img.alt='预览 '+item.name;thumb.className='thumb';thumb.append(img);thumb.onclick=()=>show(item);
    box.type='checkbox';box.checked=picked.has(item.path);
    box.onchange=()=>{box.checked?picked.add(item.path):picked.delete(item.path);count()};
    label.append(box,item.name);li.append(thumb,label);li.dataset.path=item.path;return li;
  }));
  show(groups[key][0]);
}

async function show(item){
  current=item;source=null;stop();$('step').value=0;
  $('title').textContent=item.name;$('open').href=item.path;
  for(const li of $('list').children)li.classList.toggle('shown',li.dataset.path===item.path);
  const img=new Image();img.src=item.path;await img.decode();
  if(current!==item)return;
  const c=document.createElement('canvas');c.width=img.width;c.height=img.height;
  const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(img,0,0);
  source={img,data:g.getImageData(0,0,c.width,c.height).data};draw();
}

// Same geometry as kg.py, in file pixels: film centred on the paper, slit where |u - round(u)| < opening / 2 / pitch.
function draw(){
  if(!source)return;
  const film=view!=='paper'&&kind!=='static',stage=$('stage'),g=stage.getContext('2d');
  $('views').hidden=kind==='static';$('pull').hidden=!film;
  for(const b of $('views').children)b.setAttribute('aria-pressed',b.dataset.view===view);
  const {img,data}=source,w=img.width,h=img.height,px=25.4/report.dpi,scale=report.print_scale;
  const size=`KG ${report.paper_mm.join(' × ')} mm · ${w} × ${h} px · ${report.dpi} dpi`;
  $('facts').textContent=kind==='static'?size:`${size} · 膜 ${report.film_mm.join(' × ')} mm，周期 ${report.film_pitch_mm} mm${scale===1?'':`，按实测放大 ${scale} 补偿`}${current.tilted?' · 膜要斜贴':''}`;
  if(!film){stage.width=w;stage.height=h;g.drawImage(img,0,0);return}
  const pitch=report.file_pitch_mm,half=report.film_opening_mm/scale/2/pitch,step=+$('step').value;
  const [filmW,filmH]=report.film_mm.map(v=>v/scale/px);
  const tilt=current.tilted?report.film_pitch_mm/report.film_mm[1]:0;            // tan of the film angle
  const tall=Math.max(h,Math.round(filmH)),top=(tall-h)>>1,left=(w-filmW)/2,filmTop=(tall-filmH)/2;
  // Average 2 x 2 file pixels in linear light, so the fine bars keep their true brightness on screen.
  const W=w>>1,H=tall>>1,out=g.createImageData(W,H),o=out.data,sum=[0,0,0];
  const bg=[142,223,218],black=[14,24,51];
  for(let Y=0;Y<H;Y++)for(let X=0;X<W;X++){
    sum[0]=sum[1]=sum[2]=0;
    for(let k=0;k<4;k++){
      const x=2*X+(k&1),y=2*Y+(k>>1),paperY=y-top,onPaper=paperY>=0&&paperY<h;
      let covered=x+.5>=left&&x+.5<=left+filmW&&y+.5>=filmTop&&y+.5<=filmTop+filmH&&!(view==='half'&&paperY>=h/2);
      if(covered){
        const u=((x+.5-w/2)*px+tilt*(paperY+.5-h/2)*px-step*pitch/3)/pitch;
        covered=Math.abs(u-Math.round(u))>=half;
      }
      const i=4*(paperY*w+x);
      for(let c=0;c<3;c++)sum[c]+=linear[covered?black[c]:onPaper?data[i+c]:bg[c]];
    }
    const j=4*(Y*W+X);
    for(let c=0;c<3;c++)o[j+c]=gamma[Math.round(sum[c]*1024)];
    o[j+3]=255;
  }
  stage.width=W;stage.height=H;g.putImageData(out,0,0);
  $('read').textContent=`右推 ${(step*report.film_pitch_mm/3).toFixed(2)} mm`;
}

function stop(){clearInterval(timer);timer=0;$('play').textContent='播放'}
$('play').onclick=()=>{
  if(timer)return stop();
  $('play').textContent='停止';
  timer=setInterval(()=>{$('step').value=(Math.floor(+$('step').value+1e-6)+1)%3;draw()},450);
};
$('step').oninput=()=>{stop();draw()};
for(const b of $('views').children)b.onclick=()=>{view=b.dataset.view;stop();draw()};

function count(){
  $('count').textContent=picked.size?`已选 ${picked.size} 张，打印 ${picked.size} 张纸`:'打勾选择要下载的图片';
  $('download').disabled=!picked.size;
  $('download').textContent=picked.size>1?`下载 ${picked.size} 张（ZIP）`:'下载';
}
$('all').onclick=()=>{for(const item of groups[kind])picked.add(item.path);mark()};
$('none').onclick=()=>{picked.clear();mark()};
function mark(){for(const li of $('list').children)li.querySelector('input').checked=picked.has(li.dataset.path);count()}

// A ZIP that only stores: the JPEGs inside are byte for byte the print files.
const table=Uint32Array.from({length:256},(_,n)=>{for(let k=0;k<8;k++)n=n&1?0xEDB88320^(n>>>1):n>>>1;return n>>>0});
function crc(bytes){let c=~0;for(const b of bytes)c=table[(c^b)&255]^(c>>>8);return ~c>>>0}
function record(fields,name){
  const bytes=new Uint8Array(fields.reduce((n,f)=>n+f[1],name.length)),v=new DataView(bytes.buffer);let at=0;
  for(const [value,size] of fields){size===2?v.setUint16(at,value,true):v.setUint32(at,value,true);at+=size}
  bytes.set(name,at);return bytes;
}
function zip(files){
  const parts=[],index=[];let offset=0;
  for(const {name,bytes} of files){
    const n=new TextEncoder().encode(name),sum=crc(bytes);
    const same=[[20,2],[0,2],[0,2],[0,2],[0x21,2],[sum,4],[bytes.length,4],[bytes.length,4],[n.length,2],[0,2]];
    const local=record([[0x04034b50,4],...same],n);
    index.push(record([[0x02014b50,4],[20,2],...same,[0,2],[0,2],[0,2],[0,4],[offset,4]],n));
    parts.push(local,bytes);offset+=local.length+bytes.length;
  }
  const length=index.reduce((n,e)=>n+e.length,0);
  const end=record([[0x06054b50,4],[0,2],[0,2],[files.length,2],[files.length,2],[length,4],[offset,4],[0,2]],[]);
  return new Blob([...parts,...index,end],{type:'application/zip'});
}
function save(blob,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),10000);
}
$('download').onclick=async()=>{
  const button=$('download'),items=Object.values(groups).flat().filter(item=>picked.has(item.path));
  button.disabled=true;button.textContent='正在打包';
  try{
    const files=[];
    for(const item of items){
      const res=await fetch(item.path);
      if(!res.ok)throw Error(item.name);
      files.push({name:item.file,bytes:new Uint8Array(await res.arrayBuffer())});
    }
    files.length===1?save(new Blob([files[0].bytes],{type:'image/jpeg'}),files[0].name):save(zip(files),`KG-${files.length}.zip`);
    count();
  }catch(e){count();$('count').textContent='下载失败：'+e.message+'。请确认工作室还在运行，再试一次。'}
};
start();
