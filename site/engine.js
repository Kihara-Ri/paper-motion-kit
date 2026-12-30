'use strict';
// Stands in for the local server: requests go to Python running in background workers.
const engine=(()=>{
  const workers={};let next=0;
  function worker(name){
    if(workers[name])return workers[name];
    const w=new Worker('worker.js',{type:'module'}),waiting=new Map();
    w.onmessage=({data})=>{
      if(data.ready){api.ready=true;if(name==='make')buttons();return}
      const {resolve,reject}=waiting.get(data.id);waiting.delete(data.id);
      if(data.error)reject(Error(data.error));else resolve(new Response(new Blob([data.body],{type:data.type})));
    };
    w.onerror=()=>{                                   // start afresh on the next request
      for(const {reject} of waiting.values())reject(Error('制版程序没有载入。请检查网络，再刷新页面。'));
      w.terminate();delete workers[name];
    };
    return workers[name]={w,waiting};
  }
  const api={ready:false,request(url,body){           // checking takes seconds, so it never holds up a preview
    const {w,waiting}=worker(url==='/quality'?'check':'make'),id=++next;
    return new Promise((resolve,reject)=>{waiting.set(id,{resolve,reject});w.postMessage({id,url,body})});
  }};
  return api;
})();
