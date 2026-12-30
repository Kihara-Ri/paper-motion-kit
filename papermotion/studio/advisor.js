// One analysis in flight per tab. Superseded results can never change a newer job.
const advisor=(()=>{
  let report,timer,prev,current,pending,running=false,selected=0;
  const el=id=>document.getElementById(id);
  const api={shift:0,init,invalidate,schedule:queue,idle};
  const bad=(f,i)=>f.peak>=.08||f.blind>.05||report.repeated[i];
  const name=i=>(report.options[0].frames.length>current.count?'AB'[Math.floor(i/current.count)]+' 组':'')+`第 ${i%current.count+1} 张`;

  function flag(text,link){
    const s=document.createElement('span');s.textContent=link;el('qualityLink').replaceChildren(text,s);
  }
  function waiting(title,detail){
    el('assessment').hidden=true;el('verdict').textContent=title;el('lead').textContent=detail;
  }
  function invalidate(applied){
    clearTimeout(timer);pending=null;report=null;if(!applied)prev=null;
    waiting('正在检查','画面准备好以后，会把每张画和盖上膜的样子比一遍。');
    flag('正在检查哪里容易糊','看检查结果');el('recheck').disabled=true;
  }
  function idle(){waiting('还不能检查','先把参数改好，画面出来以后会自动检查。');flag('还不能检查','先把参数改好')}
  function queue(data,rev){
    clearTimeout(timer);waiting('正在检查',online?'第一次要载入检查程序，可能需要十几秒。':'第一次要载入模型，可能需要十几秒。');
    timer=setTimeout(()=>{if(rev!==revision)return;pending={data,rev};run()},450);
  }
  async function run(){
    if(running||!pending)return;
    running=true;
    const {data,rev}=pending;pending=null;
    try{
      const result=await (await request('/quality',data)).json();
      if(rev!==revision)return;
      report=result;current=data.settings;summary();
    }catch(e){
      if(rev===revision){waiting('这次没有检查成功',e.message.slice(0,100));flag('检查没有成功','看看原因')}
    }finally{
      if(rev===revision)el('recheck').disabled=false;
      running=false;if(pending)run();
    }
  }
  function summary(){
    const {options,best,gain,full}=report,frames=options[0].frames,flags=frames.filter(bad),n=flags.length;
    const same=n&&flags.every(f=>f.region===flags[0].region&&f.peak>=.08);
    const who=n<frames.length?`有 ${n} 张画`:n===3?'三张画':'每张画';
    el('verdict').textContent=n?who+(same?'的'+flags[0].region:'')+(n===frames.length?'都':'')+'容易糊':'没有明显容易糊的地方';
    el('lead').textContent='红框是盖上膜以后和原画差得最多的地方。'+(lean()?'这里按膜正着贴来估算。':'');
    flag(n?`${n} 张画有容易糊的地方`:'没有明显容易糊的地方',n?'看看在哪里':'看检查结果');
    el('recommend').textContent=best?`换成“${options[best].label}”会更清楚，综合损失低 ${(gain*100).toFixed(1)}%。`:
      `另外试了 ${options.length-1} 个方案，都没有明显更清楚，保持现在就行。`;
    el('explain').textContent=(current.mode==='fixed'?
      `膜的参数不变，方案只是把整组画左右挪一点，不会裁掉边缘。现在挪了 ${api.shift.toFixed(3)} mm。`:'只在现在这种膜里比较。换了条纹，就要重新印膜。')+
      '损失越低越好，SSIM 越高越好，VGG 以百万为单位。'+(full?'':(online?'网页版':'这台电脑')+'没有装 VGG 模型，只比较了局部误差和 MSE。')+'结果按膜贴得正好来算，只供试印参考。';
    el('undo').hidden=!prev;el('assessment').hidden=false;
    show(best);
  }
  function show(index){
    selected=index;
    const {options,best}=report;
    el('choices').replaceChildren(...options.map((o,i)=>{
      const row=document.createElement('tr');row.setAttribute('aria-selected',i===index);
      const values=[o.loss.toFixed(4),o.mse.toFixed(4),o.ssim?.toFixed(4)??'无',o.vgg===null?'无':(o.vgg/1e6).toFixed(2)];
      const first=document.createElement('td'),b=document.createElement('button');
      b.textContent=o.label+(i===best&&i?'（推荐）':'');first.append(b);row.append(first);
      for(const v of values){const td=document.createElement('td');td.textContent=v;row.append(td)}
      row.onclick=()=>{show(i);el('choices').children[i].querySelector('button').focus({preventScroll:true})};
      return row;
    }));
    el('apply').hidden=!index;
    el('choiceLabel').hidden=!index;el('choiceLabel').textContent=index?`“${options[index].label}”盖上膜的样子`:'';
    el('frameReport').style.setProperty('--ratio',current.width+'/'+current.height);
    el('frameReport').style.setProperty('--shown',options[index].frames.length);
    el('frameReport').replaceChildren(...options[index].frames.map(figure));
  }
  function figure(f,i){
    const fig=document.createElement('figure'),pic=document.createElement('div'),cap=document.createElement('figcaption'),title=name(i);
    pic.className='pic';
    const add=(src,alt,cls,to)=>{const im=new Image();im.src=src;im.alt=alt;if(cls)im.className=cls;to.append(im)};
    add(f.thumb,title+'原画，红框标出差得最多的地方','',pic);add(f.covered,title+'盖上膜','',pic);
    const head=document.createElement('b'),level=document.createElement('em');
    level.textContent=f.blind>.05?'有地方看不到':`差 ${(f.peak*100).toFixed(1)}%`;
    if(f.peak>=.08||f.blind>.05)level.className='bad';
    head.append(title,level);
    const hint=f.blind>.05?'膜的边缘或缝太窄的地方盖不全。少推一点，或把缝放宽。':
      f.peak<.05?'没有明显丢失的细节。':
      current.mode!=='fixed'?'把红框里的细节加粗，或换一种条纹疏密试试。':
      f.span<65?'红框里深浅太接近。先把前景和背景的明暗拉开。':
      f.detail==='vertical'?'红框里的竖线太密。把竖笔画加粗，或把两条竖边拉开一点。':
      f.detail==='horizontal'?'看看红框里横线的两头。加宽短线，别让线头落在同一条黑栅下。':
      '红框里有细碎的小形状。放大一点，或合并成大块。';
    cap.append(head,hint);
    if(report.repeated[i]){const p=document.createElement('p');p.className='bad';p.textContent='这张和上一张一样。如果不是故意停顿，看看顺序对不对。';cap.append(p)}
    add(f.crop,title+'红框放大，左边是原画，右边是隔着膜看到的','crop',cap);
    const note=document.createElement('small');note.textContent='红框放大：左边原画，右边隔着膜（已提亮）';
    const jump=document.createElement('button');jump.textContent='盖上膜看这张';
    jump.onclick=()=>{
      const g=Math.floor(i/current.count);
      el('group').value=g/2;tab('make');look('full');regroup();go(i%current.count/current.count);
    };
    cap.append(note,jump);fig.append(pic,cap);return fig;
  }
  function apply(patch,undo){
    const before={};
    for(const [key,value] of Object.entries(patch)){
      before[key]=key==='artShift'?api.shift:el(key).value;
      if(key==='artShift')api.shift=value;else el(key).value=value;
    }
    prev=undo?null:before;schedule(true);
  }
  function init(){
    el('apply').onclick=()=>{if(report&&selected)apply(report.options[selected].patch,false)};
    el('undo').onclick=()=>{if(prev)apply(prev,true)};
    el('recheck').onclick=()=>{el('recheck').disabled=true;queue(job(),revision)};
  }
  return api;
})();
