'use strict';
const $=id=>document.getElementById(id), all=(sel,root=document)=>[...root.querySelectorAll(sel)];
const canvas=$('stage'), ctx=canvas.getContext('2d');
const media=matchMedia('(prefers-reduced-motion: reduce)');
const mod=(a,n)=>((a%n)+n)%n;
const names={slide:'平移',rotate:'旋转',view:'视差'};
const guides={
  slide:'膜贴着底图推。0 度往右，90 度往下。',
  rotate:'两张都沿圆线剪成圆盘，中心对齐，转膜。',
  view:'两层隔开固定不动，左右移动眼睛来看。'
};
// label, formula sent to the server, the same curve for the little drawing
const shapes=[
  ['直条','0',()=>0],['波浪','3*sin(4*pi*x)',x=>3*Math.sin(4*Math.PI*x)],
  ['涟漪','4*sin(3*abs(cos(4*pi*x)))',x=>4*Math.sin(3*Math.abs(Math.cos(4*Math.PI*x)))],
  ['弧线','16*(x-0.5)^2',x=>16*(x-.5)**2],['人字纹','2*arcsin(sin(6*pi*x))',x=>2*Math.asin(Math.sin(6*Math.PI*x))],
  ['密波','1.5*sin(8*pi*x)',x=>1.5*Math.sin(8*Math.PI*x)],['阶梯','floor(5*x)',x=>Math.floor(5*x)],
  ['斜线','2*x',x=>2*x],['弓形','5*exp(-(8*(x-.5))^2)',x=>5*Math.exp(-((8*(x-.5))**2))]
];
const inputs=all('#custom input');
const defaults=Object.fromEntries(inputs.map(el=>[el.id,el.value]));
let preset, cards=[], film='own', first='slide', second='', paper='A4';
let groups=[], mine=[null,null], active=0, view='clean', editing=false;
let catalog=[], paperById={};
let size_='KG', variant='raster', multi=false;
const EXAMPLES=['06','13','15','16','17','24'];        // what visitors of the public page get; they bring their own
const picked=new Set(), KEY={17:2,18:2,19:2,23:2,27:2};
let sent=[], touched=false, shown=0, state, revision=0, timer, playing, busy=false;

const mode=()=>film==='own'?'fixed':!second?first:first==='slide'&&second==='slide'?'nested':first+'-'+second;
const kinds=m=>m==='nested'?['slide','slide']:m.split('-');
const layers=()=>kinds(mode()).length;
const count=()=>film==='own'?3:$('count').valueAsNumber;
const track=()=>layers()===2?Math.round(2*+$('group').value)%2:0;
const phase=()=>mod(+$('step').value,1);
const press=(group,test)=>group.forEach(b=>b.setAttribute('aria-pressed',test(b)));
const image=async src=>{const im=new Image();im.src=src;await im.decode();return im};
const validCount=()=>Number.isInteger(count())&&count()>=2&&count()<=8;

function notice(msg=''){$('alert').textContent=msg;$('alert').hidden=!msg}
$('alert').onclick=()=>notice();
const online=typeof engine==='object';                   // the published page brings its own Python, see site/
async function request(url,body){
  if(online)return engine.request(url,body);
  let res;
  try{res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
  catch{throw Error('连不上本地程序。请确认终端里的工作室还开着。')}
  if(!res.ok)throw Error((await res.text()).slice(0,160));
  return res;
}

/* motion: nothing here runs when the system asks for less movement */
const calm=()=>media.matches||document.hidden;
const ease=k=>k<.5?4*k*k*k:1-(2-2*k)**3/2, curve='cubic-bezier(.65,0,.35,1)';
const covers={clean:0,ink:0,half:.5,full:1,mask:1};     // how far down the film reaches in each view
let wipe=null, arriving=null, gliding, here='make';

function copy(){const c=document.createElement('canvas');c.width=canvas.width;c.height=canvas.height;c.getContext('2d').drawImage(canvas,0,0);return c}
function slideFilm(to,rev=0){                         // film comes down over the card, or goes back up
  if(calm()||!state){wipe=null;return}
  wipe={old:copy(),from:wipe?wipe.edge:covers[view],to:covers[to],edge:wipe?wipe.edge:covers[view],rev,k:0,start:null};
  const mine=wipe,step=now=>{
    if(wipe!==mine)return;
    if(mine.start!==null)mine.k=Math.min(1,(now-mine.start)/(mine.from===mine.to?240:460));
    if(mine.k===1)wipe=null;
    if(draw()&&mine.start===null)mine.start=now;       // the clock starts once the new picture exists
    if(wipe)requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
function blend(){                                      // the old picture, over the one just rendered
  const {old,from,to}=wipe,k=ease(wipe.k),w=canvas.width,h=canvas.height;
  const edge=wipe.edge=from+(to-from)*k,down=to>=from;
  const strip=(a,b,alpha)=>{
    const y=Math.round(a*h),n=Math.round(b*h)-y;if(n<=0||alpha<=0)return;
    ctx.globalAlpha=alpha;ctx.drawImage(old,0,y/h*old.height,old.width,n/h*old.height,0,y,w,n);ctx.globalAlpha=1;
  };
  strip(0,Math.min(from,to),1-k);strip(down?edge:to,down?to:edge,1);strip(Math.max(from,to),1,1-k);
  if(from!==to&&edge>0&&edge<1){
    const y=edge*h,shade=ctx.createLinearGradient(0,y,0,y+h*.03);
    shade.addColorStop(0,'rgb(8 14 34/.5)');shade.addColorStop(1,'rgb(8 14 34/0)');ctx.fillStyle=shade;ctx.fillRect(0,y,w,h*.03);
  }
}
const travel=()=>($('make').clientWidth+canvas.offsetWidth)/2+40;
function sendOff(dir){                                 // dir 1: a later card, so this one leaves to the left
  wipe=null;
  if(calm()||!state||!canvas.getClientRects().length)return false;
  if(!arriving){
    const ghost=copy(),x=new DOMMatrix(getComputedStyle(canvas).transform).m41;
    ghost.className='ghost';ghost.setAttribute('aria-hidden','true');
    Object.assign(ghost.style,{left:canvas.offsetLeft+'px',top:canvas.offsetTop+'px',width:canvas.offsetWidth+'px',height:canvas.offsetHeight+'px'});
    canvas.parentElement.append(ghost);canvas.getAnimations().forEach(a=>a.cancel());canvas.style.visibility='hidden';
    const move=ghost.animate([{transform:`translateX(${x}px)`},{transform:`translateX(${-dir*travel()}px)`}],{duration:520,easing:curve,fill:'forwards'});
    move.onfinish=move.oncancel=()=>ghost.remove();
  }
  arriving={dir};return true;
}
function arrive(){
  if(!arriving)return;
  const {dir}=arriving,rev=revision;arriving=null;canvas.style.visibility='';
  canvas.animate([{transform:`translateX(${dir*travel()}px)`},{transform:'none'}],{duration:520,easing:curve}).onfinish=()=>{
    if(rev===revision&&view==='clean'&&!playing&&!drag&&phase()===0)play(2);
  };
}
function reveal(el,x=0,y=0){
  if(!calm())el.animate([{opacity:0,transform:`translate(${x}px,${y}px)`},{opacity:1,transform:'none'}],{duration:260,easing:'ease-out'});
}
function glide(input,to,move){                         // the film is pulled to its stop instead of jumping
  cancelAnimationFrame(gliding);
  const from=+input.value,start=performance.now();
  if(calm()||from===to)return move(to);
  const tick=now=>{
    const k=Math.min(1,Math.max(0,now-start)/300);move(from+(to-from)*ease(k));
    if(k<1)gliding=requestAnimationFrame(tick);
  };
  gliding=requestAnimationFrame(tick);
}

/* what is being made */
function values(){
  if(film==='own')return {...preset,mode:'fixed',artShift:advisor.shift};
  const s={mode:mode(),artShift:0};
  for(const el of inputs)s[el.id]=el.type==='number'?el.valueAsNumber:el.value;
  return s;
}
const job=()=>({settings:values(),frames:groups.slice(0,layers()).flatMap(g=>g.frames.slice(0,count()))});
const fromCard=c=>({title:c.title,no:c.no,color:c.color,tilt:c.tilt,frames:[0,1,2].map(i=>`cards/${c.no}-${i}.png`)});
const lean=()=>film==='own'?groups[0].tilt:0;       // some cards need the film stuck on at an angle

function fill(){
  const n=count();
  if(!validCount())return;
  for(const g of groups)for(let i=0;g.frames.length<n;i++)g.frames.push(g.frames[i]);
  active=Math.min(active,n-1);
}
function paint(){
  const g=groups[track()],v=g.color.match(/\w\w/g).map(x=>parseInt(x,16)/255).map(x=>x<=.04?x/12.92:((x+.055)/1.055)**2.4);
  document.body.style.setProperty('--bg',g.color);document.documentElement.style.background=g.color;
  document.body.style.setProperty('--on',.2126*v[0]+.7152*v[1]+.0722*v[2]>.18?'#0E1833':'#FFFFFF');
  $('title').textContent=layers()===2?groups[0].title===groups[1].title?g.title:groups[0].title+'和'+groups[1].title:g.title;
  $('tiltNote').hidden=!lean();
  const plan=groups[0].plan;$('plan').hidden=!plan;if(plan)$('planNote').textContent=plan.note||'这套没有写说明。';
  all('#shelf button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.no===g.no));
}
function shelf(){
  const box=$('shelf');box.replaceChildren();
  const own=mine[track()]||mine[0]||mine[1];
  for(const c of [...(own?[{no:'mine',title:own.title,src:own.frames[0]}]:[]),...sent.map(p=>({no:p.id,title:p.title,src:planFrame(p,0),plan:p})),...(online?cards.filter(c=>EXAMPLES.includes(c.no)):cards)]){
    const b=document.createElement('button'),im=new Image();
    b.dataset.no=c.no;im.src=c.src||`cards/${c.no}.webp`;im.alt='';im.loading='lazy';b.append(im);
    if(c.plan){const tag=document.createElement('i');tag.textContent='AI';b.append(tag)}
    b.append(c.title);
    b.onclick=()=>{
      if(multi&&film==='own'){picked.has(c.no)?picked.delete(c.no):picked.add(c.no);return picks()}
      c.plan?openPlan(c.plan):choose(c.no==='mine'?{...own,frames:[...own.frames]}:fromCard(c));
    };
    box.append(b);
  }
  if(online){                                          // not a card, so it is not a button that picking would count
    const add=document.createElement('div');add.className='add';add.tabIndex=0;add.setAttribute('role','button');add.textContent='＋ 用我的图片';
    add.onclick=()=>$('files').click();add.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();add.onclick()}};
    box.prepend(add);
  }
  picks();
}
function choose(group){
  if(location.search)history.replaceState(null,'',location.pathname);
  const t=track(),order=all('#shelf button').map(b=>b.dataset.no),from=order.indexOf(groups[t].no),to=order.indexOf(group.no);
  const moved=from!==to&&sendOff(to>from?1:-1),dir=to>from?1:-1;
  groups[t]=group;active=0;advisor.shift=0;$('step').value=0;
  tab('make');schedule();
  if(moved){reveal($('title'),28*dir);all('#frames .stop').forEach(b=>reveal(b,28*dir))}
  else if(!media.matches&&view==='clean')play(2);
  follow();
}
function follow(){                                     // keep the chosen card in sight on the shelf
  const box=$('shelf'),b=box.querySelector('[aria-pressed=true]');
  if(b){
    const left=b.offsetLeft-box.offsetLeft,over=left<box.scrollLeft+32?left-150:left+b.offsetWidth>box.scrollLeft+box.clientWidth-32?left+b.offsetWidth+150-box.clientWidth:null;
    if(over!==null)box.scrollTo({left:over,behavior:calm()?'auto':'smooth'});
  }
}

/* plans an AI puts on the page */
const planFrame=(p,i)=>`plans/${p.id}/${i}.png?v=${Math.round(p.created*1000)}`;
function openPlan(p){
  const s=p.settings,axes=p.settings.mode==='nested'?['slide','slide']:s.mode.split('-'),order=all('#shelf button').map(b=>b.dataset.no);
  const dir=order.indexOf(p.id)>order.indexOf(groups[track()].no)?1:-1,moved=sendOff(dir);
  film=s.mode==='fixed'?'own':'custom';
  if(film==='custom'){[first,second='']=axes;for(const el of inputs)if(s[el.id]!==undefined)el.value=s[el.id]}
  const n=s.mode==='fixed'?3:s.count;
  p.colors.forEach((color,g)=>{groups[g]={title:p.title,no:p.id,color,tilt:p.tilt,plan:p,frames:Array.from({length:n},(_,i)=>planFrame(p,g*n+i))}});
  active=0;touched=false;$('news').hidden=true;
  view=p.view;press(all('#views button'),b=>b.dataset.view===view);
  tab('make');machine(s.artShift||0,true);follow();
  if(moved)reveal($('title'),28*dir);
  history.replaceState(null,'','?plan='+p.id);
}
let reported='';
async function report(there){                          // lets an AI answer "这套" and "我刚调的"
  if(!state||state.rev!==revision)return;
  const {dpi,origin,id,...settings}=values(),used=groups.slice(0,layers());
  const now=JSON.stringify({title:$('title').textContent,film:film==='own'?'用现成的膜':'自己印膜',settings,view,
    cards:used.map(g=>g.plan?'方案 '+g.no:g.no==='mine'?'用户导入的图片':g.no+' '+g.title),plan:groups[0].plan?.id||null,changed_by_user:touched});
  if(now===reported&&there)return;
  await request('/on-screen',JSON.parse(now));reported=now;
}
let lastShown=null;
async function listen(){
  if(document.hidden||online)return;
  try{
    const got=await (await fetch('/plans.json?page')).json();
    const key=list=>list.map(p=>p.id+p.created).join();
    if(key(got.plans)!==key(sent)){sent=got.plans;shelf();paint()}
    const stamp=got.shown?.stamp||0,p=sent.find(p=>p.id===got.shown?.id);
    if(lastShown!==null&&stamp>lastShown&&p){
      if(touched||groups.slice(0,layers()).some(g=>g.no==='mine')){       // never sweep away what the user is working on
        $('news').querySelector('span').textContent=`AI 送来了“${p.title}”`;$('newsShow').onclick=()=>openPlan(p);$('news').hidden=false;
      }else openPlan(p);
    }
    lastShown=stamp;await report(got.screen);
  }catch{}                                             // the studio was closed; the page keeps what it has
}
$('newsLater').onclick=()=>{$('news').hidden=true};
$('planReset').onclick=()=>openPlan(groups[0].plan);
$('planRemove').onclick=async()=>{
  const p=groups[0].plan;
  try{await request('/remove-plan',{id:p.id})}catch(e){return notice(e.message)}
  for(const g of [0,1])if(groups[g].plan?.id===p.id&&g!==track())groups[g]=fromCard(cards.find(c=>c.slug===(g?'snow':'train')));
  choose(fromCard(cards.find(c=>c.slug==='train')));listen();
};

/* the pull strip: the frames are the scale of the slider */
function place(s,i){
  const kind=kinds(s.mode)[0];
  return kind==='rotate'?(360*i/s.cycles).toFixed(2)+' 度':
    kind==='view'?(i*s.pitch*(s.distance+s.gap)/s.gap).toFixed(1)+' mm':(i*s.pitch).toFixed(2)+' mm';
}
function thumbnails(){
  if(!validCount())return;
  fill();
  const n=count(),g=groups[track()],s=values(),step=$('step');
  $('strip').style.setProperty('--n',n);
  const at=phase();step.min=-.5/n;step.max=1-.5/n;step.value=at>1-.5/n?at-1:at;
  $('frames').classList.toggle('many',n>4);
  $('frames').replaceChildren(...g.frames.slice(0,n).map((src,i)=>{
    const b=document.createElement('button'),im=new Image(),t=document.createElement('span'),name=document.createElement('b');
    b.className='stop';im.src=src;im.alt='';name.textContent=`第 ${i+1} 张`;t.append(name,place(s,i/n));b.append(im,t);
    b.setAttribute('aria-label',`看第 ${i+1} 张`);b.onclick=()=>{stop();glide($('step'),i/n,go)};
    return b;
  }));
  $('edits').replaceChildren(...g.frames.slice(0,n).map((_,i)=>{
    const row=document.createElement('div');
    for(const [label,name,fn] of [['←',`第 ${i+1} 张往前移`,()=>swap(i,-1)],['换图',`换掉第 ${i+1} 张`,()=>{active=i;$('file').click()}],['→',`第 ${i+1} 张往后移`,()=>swap(i,1)]]){
      const b=document.createElement('button');b.textContent=label;b.setAttribute('aria-label',name);b.onclick=fn;row.append(b);
    }
    return row;
  }));
  mark();
}
function swap(i,d){
  const n=count(),j=mod(i+d,n),f=groups[track()].frames;
  touched=true;[f[i],f[j]]=[f[j],f[i]];$('step').value=j/n;schedule();
  $('edits').children[j]?.children[d<0?0:2].focus();
}
function mark(){
  if(!validCount())return;
  const n=count(),i=mod(Math.round(phase()*n),n),s=values();active=i;
  all('.stop').forEach((b,k)=>b.classList.toggle('on',k===i));
  $('read').textContent=place(s,phase());
  $('step').setAttribute('aria-valuetext',`第 ${i+1} 张，${place(s,phase())}`);
  if(layers()===2){
    const b=+$('group').value,kind=kinds(s.mode)[1],t=track();
    $('selectorLabel').textContent=names[kind]+'换组 '+(kind==='rotate'?(b*360/s.cycles).toFixed(2)+' 度':
      (b*s.secondPitch*(kind==='view'?(s.distance+s.gap)/s.gap:1)).toFixed(kind==='view'?1:2)+' mm');
    press(all('#groups button'),x=>+x.dataset.group===t);
  }
}
function go(v){
  const n=validCount()?count():3,t=mod(v,1);
  $('step').value=t>1-.5/n?t-1:t;mark();draw();
}

/* rendering */
function schedule(applied=false){
  advisor.invalidate(applied===true);
  const rev=++revision;
  stop();notice();fill();thumbnails();paint();clearTimeout(timer);
  $('ready').textContent='生成中';buttons();
  const data=job();
  if(validCount())Promise.all(data.frames.map(image)).then(frames=>{   // the plain animation needs no server
    if(rev!==revision||state?.rev===rev)return;
    const s=data.settings;
    if(!(s.width>=40&&s.height>=40&&s.width<=180&&s.height<=115))return;
    state={rev,s,frames};size();if(draw())arrive();
  }).catch(()=>{});
  timer=setTimeout(async()=>{
    try{
      if(film==='custom'&&inputs.some(el=>el.type==='number'&&!Number.isFinite(el.valueAsNumber)))throw Error('有参数没填，或者不是数字');
      const result=await (await request('/render',data)).json();
      const keys=Object.keys(result.layers);
      const images=await Promise.all([...Object.values(result.layers),...data.frames].map(image));
      if(rev!==revision)return;
      state={rev,s:result.settings,frames:images.slice(keys.length),...Object.fromEntries(keys.map((k,i)=>[k,images[i]]))};
      size();plot(result.plot);notes();draw();arrive();
      $('ready').textContent='已生成';buttons();
      advisor.schedule(data,rev);
    }catch(err){if(rev===revision){wipe=null;draw();arrive();notice(err.message);$('ready').textContent='未更新';buttons();advisor.idle()}}
  },130);
}
function buttons(){
  const ok=$('ready').textContent==='已生成'&&!busy;
  $('bundle').disabled=$('pdf').disabled=!ok;
  $('download').disabled=!ok||film==='own'&&(!validScale()||multi&&!picked.size);
  if(!busy)$('download').textContent=ok?label():$('ready').textContent==='未更新'?'改好参数后可下载':online&&!engine.ready?'正在载入制版程序':'正在准备';
}
function size(){
  const {s,interlaced:p}=state;
  const w=p?.width||Math.round(s.width*9),h=p?.height||Math.round(s.height*9);
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
  canvas.style.aspectRatio=s.width+' / '+s.height;
  document.body.style.setProperty('--ratio',s.width/s.height);
}
function plot(list){
  const p=$('plot').getContext('2d'),lo=Math.min(...list),hi=Math.max(...list);
  p.clearRect(0,0,540,104);p.beginPath();p.strokeStyle='#0E1833';p.lineWidth=3;
  list.forEach((v,i)=>p.lineTo(i*540/(list.length-1),hi===lo?52:94-(v-lo)*84/(hi-lo)));p.stroke();
}
function notes(){
  if(!state)return;
  const s=state.s,axes=kinds(s.mode),fixed=s.mode==='fixed';
  const margin=(s.pitch/s.count-s.opening)/2;
  const drift=40*Math.abs(+$('error').value)+s.height/2*Math.abs(Math.tan(+$('tilt').value*Math.PI/180));
  $('drift').textContent=`边缘大约偏 ${drift.toFixed(3)} mm，${drift>margin?'超过了 '+margin.toFixed(3)+' mm 的余量，会串到别的画。':'在 '+margin.toFixed(3)+' mm 的余量以内。'}只影响预览，不会改动打印稿。`;
  $('stats').textContent=axes[0]==='rotate'?`每转 ${(360/s.cycles/s.count).toFixed(2)} 度换一张，一圈循环 ${s.cycles} 次。`:
    axes[0]==='view'?`眼睛每移 ${(s.pitch/s.count*(s.distance+s.gap)/s.gap).toFixed(1)} mm 换一张。`:
    `每推 ${(s.pitch/s.count).toFixed(4)} mm 换一张，单侧余量 ${margin.toFixed(4)} mm。`;
  $('warning').textContent=axes.includes('rotate')?'靠近圆心的缝很窄，先试印一张。':axes.includes('view')?
    `底图放大 ${(1+s.gap/s.distance).toFixed(4)} 倍来看，只保证中间看得全。`:'细缝和太密的曲线，先试印一张。';
  const small=s.width<=160&&s.height<=105;
  const l2=$('papers').querySelector('[data-paper="2L"]');l2.disabled=!small;
  l2.querySelector('span').textContent=small?'一页一张':'放不下这个尺寸';
  if(!small&&paper==='2L')paper='A4';
  press(all('#papers button'),b=>b.dataset.paper===paper);
  const steps=[];
  axes.forEach((kind,j)=>{
    const page=`第 ${j+2} 页`,parts=j?2:s.count,pitch=j?s.secondPitch:s.pitch;
    if(kind==='view')steps.push(`${page}固定在底图前 ${s.gap} mm，眼睛往反方向每移 ${(pitch/parts*(s.distance+s.gap)/s.gap).toFixed(1)} mm 换一${j?'组':'张'}`);
    if(kind==='rotate')steps.push(`${page}沿圆线剪开，贴着底图同轴转，每转 ${(360/s.cycles/parts).toFixed(2)} 度换一${j?'组':'张'}`);
    if(kind==='slide')steps.push(`${page}贴着底图推，每推 ${(pitch/parts).toFixed(2)} mm 换一${j?'组':'张'}`);
  });
  if(!fixed)$('assembly').textContent='第 1 页印在纸上，其余页印在透明片上。'+steps.join('。')+'。';
}
function draw(){
  if(!state||wipe&&state.rev<wipe.rev||!render())return false;
  if(wipe)blend();
  return true;
}
function render(){
  const {s,frames,interlaced,mask1,mask2}=state;
  if(view!=='clean'&&!interlaced)return false;           // keep the last picture until the layers arrive
  const t=phase(),b=+$('group').value,w=canvas.width,h=canvas.height,px=w/s.width;
  const axes=kinds(s.mode),group=axes.length===2?Math.round(2*b)%2:0;
  const a=s.angle*Math.PI/180,dx=t*s.pitch,vi=axes.indexOf('view');
  const parallax=vi===1?b*s.secondPitch:dx,direction=vi===1?s.secondAngle*Math.PI/180:a;
  const base=lean();
  ctx.fillStyle='white';ctx.fillRect(0,0,w,h);
  if(view==='clean'){
    const shift=(s.artShift||0)*px,bands=base?42:1;
    for(let n=0;n<bands;n++){                         // a leaning film shows a different frame at each height
      const y=Math.round(n*h/bands),end=Math.round((n+1)*h/bands);
      const drift=base?Math.tan(base*Math.PI/180)*s.height*((n+.5)/bands-.5)/s.pitch:0;
      const im=frames[group*s.count+mod(Math.round((t-drift)*s.count),s.count)];
      const k=Math.min((w-2*Math.abs(shift))/im.width,h/im.height);
      ctx.save();ctx.beginPath();ctx.rect(0,y,w,end-y);ctx.clip();
      ctx.drawImage(im,(w-im.width*k)/2+shift,(h-im.height*k)/2,im.width*k,im.height*k);ctx.restore();
    }
    return true;
  }
  ctx.save();ctx.translate(w/2,h/2);
  const projected=vi>=0&&view==='full';
  if(projected){const zoom=s.width/(2*s.distance*Math.tan(s.fov*Math.PI/360));ctx.scale(zoom,zoom)}
  if(view==='half'){ctx.drawImage(interlaced,-w/2,-h/2);ctx.beginPath();ctx.rect(-w/2,-h/2,w,h/2);ctx.clip()}
  function layer(j){
    const kind=axes[j],p=j?b:t;
    ctx.save();
    if(view!=='mask')ctx.globalAlpha=.58;              // brighter than the real film, so the picture can be seen
    if(kind==='rotate')ctx.rotate(2*Math.PI*p/s.cycles);
    else if(kind!=='view'){
      const angle=j?s.secondAngle*Math.PI/180:a,shift=p*(j?s.secondPitch:s.pitch)*px;
      ctx.translate(shift*Math.cos(angle),shift*Math.sin(angle));
    }
    if(s.mode==='fixed'){
      ctx.rotate((base+ +$('tilt').value)*Math.PI/180);ctx.scale(1+(+$('error').value)/s.pitch,1);
      ctx.scale(1,1.06);
      // The real film is larger than the card, so continue it on both sides by whole periods.
      const span=Math.floor(s.width/s.pitch)*s.pitch*px;
      for(const x of [-span,span])ctx.drawImage(mask1,x-w/2,-h/2);
    }
    ctx.drawImage(j?mask2:mask1,-w/2,-h/2);
    ctx.restore();
  }
  if(view==='mask')layer(mask2?group:0);
  else{
    const front=ctx.getTransform();
    if(projected){
      const scale=1+s.gap/s.distance;
      ctx.translate(-parallax*px*Math.cos(direction),-parallax*px*Math.sin(direction));ctx.scale(1/scale,1/scale);
    }
    if(axes.includes('rotate')&&view==='full'){ctx.beginPath();ctx.arc(0,0,Math.min(w,h)/2-px,0,Math.PI*2);ctx.clip()}
    ctx.drawImage(interlaced,-w/2,-h/2);
    if(view!=='ink')axes.forEach((kind,j)=>{if(kind!=='view')layer(j)});
    if(projected){ctx.setTransform(front);layer(vi)}
  }
  ctx.restore();
  return true;
}

/* controls */
function stop(){
  cancelAnimationFrame(playing);cancelAnimationFrame(gliding);playing=null;
  $('playIcon').setAttribute('d','M7 4v16l13-8z');$('play').setAttribute('aria-label','播放');
}
function play(loops=Infinity){
  stop();
  const start=performance.now(),from=phase(),n=validCount()?count():3,time=n*340;
  const tick=now=>{
    const turns=Math.max(0,now-start)/time;
    if(turns>=loops){stop();return go(from)}
    go(from+turns);playing=requestAnimationFrame(tick);
  };
  $('playIcon').setAttribute('d','M6 4h4v16H6zM14 4h4v16h-4z');$('play').setAttribute('aria-label','停止');
  playing=requestAnimationFrame(tick);
}
function tab(name){
  if(here===name)return;
  here=name;if(name==='check')stop();
  const swap=()=>{
    for(const id of ['make','check'])$(id).hidden=id!==name;
    $('shelfBox').hidden=name==='check';press(all('nav button'),b=>b.dataset.tab===name);
  };
  if(calm()||!document.startViewTransition)return swap();
  // the check page lies to the right of the table: see the view-transition rules in studio.css
  document.startViewTransition(swap).ready.catch(()=>{});
}
function look(v){
  if(v!==view)slideFilm(v);
  view=v;press(all('#views button'),b=>b.dataset.view===v);draw();
}
function change(){                                     // same card, new picture: fade once it is ready
  schedule();
  if(arriving)return;                                  // a new card is sliding in already
  if(wipe)wipe.rev=revision;else slideFilm(view,revision);
}
const parts=['own','custom','tiltNote','angleLabel','cycleLabel','perspective','nest','secondBar','secondAngleLabel'];
function machine(shift=0,exact=false){                                    // film, first or second layer changed
  stop();advisor.shift=shift;
  const before=parts.filter(id=>$(id).hidden),old=canvas.getBoundingClientRect();
  const axes=kinds(mode()),two=axes.length===2,radial=axes.includes('rotate'),far=axes.includes('view');
  press(all('#films button'),b=>b.dataset.film===film);$('own').hidden=film!=='own';$('custom').hidden=film==='own';
  press(all('#first button'),b=>b.dataset.kind===first);
  all('#second button').forEach(b=>{b.setAttribute('aria-pressed',b.dataset.kind===second);b.disabled=b.dataset.kind===first&&first!=='slide'});
  if(!exact){                                          // a plan brings its own formula
    if(first==='rotate'&&$('formula').value==='0')$('formula').value='2*x';
    else if(first!=='rotate'&&$('formula').value==='2*x')$('formula').value='0';
  }
  $('guide').textContent=guides[first];
  $('angleLabel').hidden=first==='rotate';$('cycleLabel').hidden=!radial;$('perspective').hidden=!far;
  $('nest').hidden=!two;$('layerTitle').textContent='第二层膜，'+(names[second]||'');$('secondAngleLabel').hidden=second==='rotate';
  $('secondBar').hidden=!two;$('group').value=0;$('step').value=0;shown=0;shelf();
  $('error').value=$('tilt').value=0;
  $('views').querySelector('[data-view=half]').hidden=radial||far;
  if((radial||far)&&view==='half')look('full');
  shape();change();sheets();
  for(const id of before)if(!$(id).hidden)reveal($(id),id==='own'?-24:id==='custom'?24:0,id==='own'||id==='custom'?0:-8);
  const now=canvas.getBoundingClientRect();             // a second row of controls makes the card smaller
  if(!calm()&&!arriving&&old.width&&now.width&&Math.abs(old.width-now.width)>1)
    canvas.animate([{transform:`translate(${old.x+old.width/2-now.x-now.width/2}px,${old.y+old.height/2-now.y-now.height/2}px) scale(${old.width/now.width})`},{transform:'none'}],{duration:320,easing:curve});
}
function shape(){press(all('#shapes button'),b=>b.dataset.formula===$('formula').value)}
$('shapes').append(...shapes.map(([label,formula,f])=>{
  const b=document.createElement('button');b.dataset.formula=formula;
  const list=Array.from({length:81},(_,i)=>f(i/80)),mid=(Math.min(...list)+Math.max(...list))/2;
  const paths=[-24,-12,0,12,24].map(o=>'M'+list.map((v,i)=>(35+o+(v-mid)*2).toFixed(1)+' '+i/2).join('L'));
  b.innerHTML=`<svg viewBox="0 0 70 40" aria-hidden="true"><path d="${paths.join('')}"/></svg>`;b.append(label);
  b.onclick=()=>{$('formula').value=formula;shape();if(view==='clean')look('full');change()};
  return b;
}));

$('play').onclick=()=>playing?stop():play();
media.onchange=()=>{if(media.matches)stop()};
all('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
all('#views button').forEach(b=>b.onclick=()=>look(b.dataset.view));
all('#films button').forEach(b=>b.onclick=()=>{if(film===b.dataset.film)return;film=b.dataset.film;look(film==='own'?'clean':'full');machine()});
all('#first button').forEach(b=>b.onclick=()=>{first=b.dataset.kind;if(second===first&&first!=='slide')second='';look('full');machine()});
all('#second button').forEach(b=>b.onclick=()=>{second=b.dataset.kind;look('full');machine()});
all('#papers button').forEach(b=>b.onclick=()=>{paper=b.dataset.paper;press(all('#papers button'),x=>x===b)});
all('#groups button').forEach(b=>b.onclick=()=>{stop();glide($('group'),+b.dataset.group/2,v=>{$('group').value=v;regroup()})});
$('edit').onclick=()=>{editing=!editing;$('edit').setAttribute('aria-pressed',editing);$('edit').textContent=editing?'改好了':'换图排序';$('edits').hidden=!editing;$('step').hidden=editing;if(editing)reveal($('edits'),0,-10)};
function regroup(){if(shown!==track()){shown=track();shelf();thumbnails();paint()}mark();draw()}
$('step').oninput=()=>{stop();mark();draw()};
$('step').onkeydown=e=>{
  const d={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1}[e.key];
  if(d){e.preventDefault();stop();go((Math.round(phase()*count())+d)/count())}
};
$('group').oninput=()=>{stop();regroup()};
for(const id of ['error','tilt'])$(id).oninput=()=>{stop();if(view==='clean'||view==='ink')look('full');notes();draw()};
$('reset').onclick=()=>{touched=false;for(const el of inputs)el.value=defaults[el.id];machine()};
let drag;
canvas.onpointerdown=e=>{stop();canvas.setPointerCapture(e.pointerId);drag=[e.clientX,phase()]};
canvas.onpointermove=e=>{if(drag&&canvas.hasPointerCapture(e.pointerId))go(drag[1]+(e.clientX-drag[0])/220)};
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null};
function trim(){                                       // keep the slit legal when frames are added
  if(validCount()&&+$('opening').value>+$('pitch').value/count())$('opening').value=Math.floor(800*+$('pitch').value/count())/1000;
}
for(const el of inputs)el.oninput=()=>{touched=true;if(el.id==='count')trim();if(el.id==='formula')shape();schedule()};

/* pictures from the user's computer */
async function shrink(file){
  const bitmap=await createImageBitmap(file),c=document.createElement('canvas'),k=Math.min(1,1800/Math.max(bitmap.width,bitmap.height));
  c.width=Math.max(1,Math.round(bitmap.width*k));c.height=Math.max(1,Math.round(bitmap.height*k));
  c.getContext('2d').drawImage(bitmap,0,0,c.width,c.height);bitmap.close();return c;
}
function tone(source){                                 // table colour: the commonest strong colour near the top edge
  const c=document.createElement('canvas');c.width=48;c.height=36;const p=c.getContext('2d',{willReadFrequently:true});
  p.fillStyle='#fff';p.fillRect(0,0,48,36);p.drawImage(source,0,0,48,36);
  const d=p.getImageData(4,2,40,8).data,seen=new Map();
  for(let i=0;i<d.length;i+=4){const k=[d[i],d[i+1],d[i+2]].map(v=>Math.min(255,Math.round(v/24)*24));if(Math.min(...k)<232)seen.set(k.join(),(seen.get(k.join())||0)+1)}
  const best=[...seen].sort((a,b)=>b[1]-a[1])[0];
  return best&&best[1]>32?'#'+best[0].split(',').map(v=>(+v).toString(16).padStart(2,'0')).join(''):'#D5E0EA';
}
async function bring(files,one){
  const t=track(),g=groups[t];
  files=[...files].sort((a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true}));
  if(!files.length)return;
  if(!one&&files.length>1&&files.length!==count()){
    if(film==='own')return notice(`现成的膜正好要 3 张图，这次选了 ${files.length} 张。`);
    if(files.length>8)return notice(`最多 8 张图，这次选了 ${files.length} 张。`);
    $('count').value=files.length;trim();
  }
  try{
    const pics=[];for(const f of files)pics.push(await shrink(f));
    fill();
    const frames=[...g.frames],urls=pics.map(c=>c.toDataURL());
    if(urls.length===1)frames[active]=urls[0];else frames.splice(0,frames.length,...urls);
    mine[t]={title:'我的动画',no:'mine',color:urls.length===1&&g.no!=='mine'?g.color:tone(pics[0]),tilt:urls.length===1?g.tilt:0,frames};
    groups[t]={...mine[t],frames:[...frames]};
    advisor.shift=0;
    if(urls.length>1){const moved=sendOff(-1);shelf();tab('make');schedule();if(moved)reveal($('title'),-28)}
    else{shelf();tab('make');change()}
    $('shelf').scrollTo({left:0,behavior:calm()?'auto':'smooth'});
  }catch{notice('这张图打不开，请换成 PNG 或 JPEG。')}
}
$('upload').onclick=()=>$('files').click();
for(const id of ['files','file'])$(id).onchange=async()=>{const list=[...$(id).files];$(id).value='';await bring(list,id==='file')};

/* downloads */
const LAWSON_RULER=93.87124536811292;
const rulerBySize={};
const rulerLength=(paper=size_)=>paperById[paper]?.mm[0]<120?50:100;
const scale=()=>$('ruler').valueAsNumber/rulerLength();
const validScale=()=>Number.isFinite(scale())&&scale()>=.85&&scale()<=1.08;
const smallPaper=paper=>paperById[paper]?.mm.some((v,i)=>v<[145,105][i]/(scale()||1)-6);
function label(){
  if(film!=='own')return '下载打印稿';
  if(!validScale())return '请填写有效的横尺实测值';
  if(multi)return picked.size?`下载 ${picked.size} 张图片（ZIP）`:'在下面点选卡片';
  return '下载图片';
}
function filterPapers(){
  const category=$('paperCategory').value,region=$('paperRegion').value;
  const list=catalog.filter(p=>(category==='all'||p.categories.includes(category))&&(region==='all'||p.regions.includes(region)))
    .sort((a,b)=>a.mm[0]*a.mm[1]-b.mm[0]*b.mm[1]);
  const sel=$('paperSizeSelect');
  sel.replaceChildren(new Option(`选择尺寸（${list.length} 项）`,''));
  for(const p of list)sel.add(new Option(`${p.label} · ${p.mm.join('×')} mm`,p.id));
  sel.value=list.some(p=>p.id===size_)?size_:'';
  $('catalogCount').textContent=`· ${catalog.length} 种`;
}
function choosePaper(id){
  if(!paperById[id]||id===size_)return;
  rulerBySize[size_]=$('ruler').value;
  size_=id;$('ruler').value=rulerBySize[size_]??rulerLength();
  if(id==='hagaki')$('lab').open=true;
  sheets();
}
function picks(){
  all('#shelf button').forEach(b=>b.classList.toggle('picked',multi&&film==='own'&&picked.has(b.dataset.no)));
  $('pickAll').hidden=$('pickNone').hidden=!multi;
  buttons();
}
function sheets(){                                     // the print panel follows the film and the choices in it
  const own=film==='own';
  $('sheets').hidden=$('lab').hidden=$('pdf').hidden=!own;$('papers').hidden=own;
  press(all('#sizes button'),b=>b.dataset.size===size_);press(all('#variants button'),b=>b.dataset.variant===variant);
  const selected=paperById[size_];
  if(!selected)return;
  filterPapers();
  $('paperSelectedTitle').textContent=selected.label;
  $('paperSelectedSpecs').textContent=`${selected.mm.join(' × ')} mm · ${selected.mm.map(v=>Math.round(v*300/25.4)).join(' × ')} px · ${selected.aliases}`;
  $('about').textContent=selected.note;
  $('paperSource').href=selected.sources[0];
  $('filmCheck').hidden=variant!=='raster';
  const hagaki=size_==='hagaki';
  $('hagakiHelp').hidden=!hagaki;
  $('labHint').hidden=hagaki;
  $('rulerLabel').textContent=rulerLength()+' mm 横尺实测';
  $('ruler').min=rulerLength()*.85;$('ruler').max=rulerLength()*1.08;
  $('scaleReadout').textContent=validScale()?`缩放 ${(scale()*100).toFixed(4)}% · 制版周期 ${(1.768/scale()).toFixed(5)} mm（目标实印 1.768 mm）`:'请填写范围内的有效值。';
  $('calibrate').disabled=!validScale();
  $('print').textContent=!own?'打印时选“实际大小 100%”，印好先量一下 100 mm 标尺。':
    variant==='raster'&&smallPaper(size_)&&size_!=='hagaki'?'小纸面自动缩小原始画面，再重新交错条纹；实物光栅周期不变。':'每张图一个 JPEG 文件，印一张纸。';
  picks();
}
function hand(blob,name){
  const url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
async function picture(data,sheet){
  const res=await request('/export',{...data,sheet:{paper:size_,ruler:scale()*100,...sheet}});
  return new Uint8Array(await (await res.blob()).arrayBuffer());
}
function chosen(){                                     // every picked card, as it would be asked for
  return all('#shelf button').filter(b=>picked.has(b.dataset.no)).map(b=>{
    const no=b.dataset.no,plan=sent.find(p=>p.id===no),card=cards.find(c=>c.no===no),current=groups[0].no===no;
    if(plan&&plan.settings.mode!=='fixed')throw Error(`“${plan.title}”要自己印膜，不能和别的一起下载。`);
    const g=current?groups[0]:no==='mine'?mine[0]||mine[1]:card?fromCard(card):
      {title:plan.title,frames:[0,1,2].map(i=>planFrame(plan,i))};
    const artShift=current?advisor.shift:plan?.settings.artShift||0;
    return {title:g.title,no:card?no:'',data:{settings:{...preset,mode:'fixed',artShift},frames:g.frames.slice(0,3)}};
  });
}
const filename=(title,no)=>`${no?no+'-':''}${title}-${size_}${variant==='static'?'-静态':''}.jpg`;
async function images(){
  if(busy)return;
  busy=true;buttons();notice();
  try{
    const list=multi?chosen():[{title:groups[0].title,no:groups[0].no.length===2?groups[0].no:'',data:job(),frame:active}];
    const files=[];
    for(const [i,item] of list.entries()){
      $('download').textContent=list.length>1?`正在制作 ${i+1} / ${list.length}`:'正在制作';
      files.push({name:filename(item.title,item.no),bytes:await picture(item.data,{variant,frame:item.frame??KEY[item.no]??0})});
    }
    files.length===1?hand(new Blob([files[0].bytes],{type:'image/jpeg'}),files[0].name):hand(zip(files),`纸上动画-${size_}-${files.length}张.zip`);
  }catch(e){notice(e.message)}
  finally{busy=false;buttons()}
}
async function calibrate(){
  if(busy)return;
  busy=true;buttons();notice();
  try{
    const files=[];
    for(const which of ['A','B'])files.push({name:`CAL-${which}-${size_}.jpg`,bytes:await picture(job(),{calibration:which})});
    hand(zip(files),`校准片-${size_}.zip`);
  }catch(e){notice(e.message)}
  finally{busy=false;buttons()}
}
async function save(single,sheet=paper){
  if(busy)return;
  const s=state.s,data={...job(),...(single?{paper:sheet}:{})};
  const name=(s.mode==='fixed'?$('title').textContent:$('title').textContent+' '+s.mode)+(single?' '+sheet+'.pdf':'.zip');
  busy=true;buttons();notice();
  try{
    const url=URL.createObjectURL(await (await request('/export',data)).blob()),a=document.createElement('a');
    a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }catch(e){notice(e.message)}
  finally{busy=false;buttons()}
}
$('download').onclick=()=>film==='own'?images():save(true);
$('bundle').onclick=()=>save(false);$('pdf').onclick=()=>save(true,'A4');$('calibrate').onclick=calibrate;
all('#sizes button').forEach(b=>b.onclick=()=>choosePaper(b.dataset.size));
$('paperCategory').onchange=$('paperRegion').onchange=filterPapers;
$('paperSizeSelect').onchange=()=>choosePaper($('paperSizeSelect').value);
$('lawsonPreset').onclick=()=>{$('ruler').value=LAWSON_RULER;variant='raster';sheets()};
all('#variants button').forEach(b=>b.onclick=()=>{variant=b.dataset.variant;sheets()});
$('ruler').oninput=sheets;
$('multi').onclick=()=>{multi=!multi;$('multi').setAttribute('aria-pressed',multi);$('multi').textContent=multi?'退出多选':'选多张一起下载';if(multi)picked.add(groups[0].no);picks()};
$('pickAll').onclick=()=>{all('#shelf button').forEach(b=>picked.add(b.dataset.no));picks()};
$('pickNone').onclick=()=>{picked.clear();picks()};

advisor.init();
Promise.all(['preset.json','cards/cards.json','paper-sizes.json'].map(u=>fetch(u).then(r=>r.json()))).then(async([p,list,papers])=>{
  preset=p;cards=list;catalog=papers;paperById=Object.fromEntries(papers.map(x=>[x.id,x]));filterPapers();
  const by=slug=>cards.find(c=>c.slug===slug);
  groups=[fromCard(by('train')),fromCard(by('snow'))];
  shelf();
  await listen();
  const wanted=sent.find(p=>p.id===new URLSearchParams(location.search).get('plan'));
  if(wanted)openPlan(wanted);else machine();
  if(!media.matches&&view==='clean')play(2);
  setInterval(listen,1500);document.addEventListener('visibilitychange',listen);
  const b=$('shelf').querySelector('[aria-pressed=true]');$('shelf').scrollLeft=b.offsetLeft-$('shelf').offsetLeft-150;
}).catch(()=>notice('卡片没有载入，请刷新页面。'));
