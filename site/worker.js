// Runs the project's own Python code in the browser. Pictures never leave the page.
import {loadPyodide} from './python/pyodide.mjs';
const get=async url=>{
  const res=await fetch(url);
  if(!res.ok)throw Error('有文件没有载入，请刷新页面。');
  return res.arrayBuffer();
};
const start=(async()=>{
  const extra=Promise.all(['reportlab.whl','papermotion.zip'].map(f=>get('python/'+f)));
  extra.catch(()=>{});
  const py=await loadPyodide({indexURL:new URL('python/',self.location).href});
  await py.loadPackage(['numpy','pillow','charset-normalizer'],{messageCallback(){}});
  const [reportlab,own]=await extra;
  py.unpackArchive(reportlab,'wheel');py.unpackArchive(own,'zip');
  const answer=py.runPython(`
import json
from PIL import Image
from papermotion.optics import ASSETS
from papermotion.workshop import read_job, respond

def answer(url, text):
    data = json.loads(text)
    try:
        if url == "/quality":
            from papermotion.advisor import compare
            return json.dumps(compare(*read_job(data)), allow_nan=False).encode(), "application/json"
        kind = "application/json" if url == "/render" else "image/jpeg" if data.get("sheet") else "application/pdf" if data.get("paper") else "application/zip"
        return respond(data, url == "/export"), kind
    except (ValueError, TypeError, KeyError, OSError, OverflowError, Image.DecompressionBombError) as e:
        return None, str(e)
answer`);
  const assets=py.runPython('str(ASSETS)');
  self.postMessage({ready:true});
  return {py,answer,assets};
})();
const have=new Set();
async function work({id,url,body}){
  try{
    const {py,answer,assets}=await start;
    await Promise.all(body.frames.filter(f=>!f.startsWith('data:')&&!have.has(f)).map(async f=>{
      if(!/^(cards\/)?[\w-]+\.png$/.test(f))throw Error('图片格式错误');
      py.FS.writeFile(assets+'/'+f,new Uint8Array(await get(f)));have.add(f);
    }));
    const result=answer(url,JSON.stringify(body)),data=result.get(0),type=result.get(1);
    result.destroy();
    if(!data)return self.postMessage({id,error:type});
    const out=data.toJs();data.destroy();
    self.postMessage({id,body:out,type},[out.buffer]);
  }catch(e){self.postMessage({id,error:e.message||'制版程序没有载入，请刷新页面。'})}
}
let line=Promise.resolve();
self.onmessage=({data})=>{line=line.then(()=>work(data))};
