'use strict';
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
    const same=[[20,2],[0x800,2],[0,2],[0,2],[0x21,2],[sum,4],[bytes.length,4],[bytes.length,4],[n.length,2],[0,2]];
    const local=record([[0x04034b50,4],...same],n);
    index.push(record([[0x02014b50,4],[20,2],...same,[0,2],[0,2],[0,2],[0,4],[offset,4]],n));
    parts.push(local,bytes);offset+=local.length+bytes.length;
  }
  const length=index.reduce((n,e)=>n+e.length,0);
  const end=record([[0x06054b50,4],[0,2],[0,2],[files.length,2],[files.length,2],[length,4],[offset,4],[0,2]],[]);
  return new Blob([...parts,...index,end],{type:'application/zip'});
}
