const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
function merge(base,live,disk,resolutions={}){
 const conflicts=[];
 function walk(b,l,d,p){
  if(equal(l,d)||equal(b,d))return l;
  if(equal(b,l))return d;
  if(object(b)&&object(l)&&object(d)){const out={};for(const k of new Set([...Object.keys(b),...Object.keys(l),...Object.keys(d)])){if(['__proto__','constructor','prototype'].includes(k))throw Error('Invalid settings key');const v=walk(b[k],l[k],d[k],p+'/'+k.replace(/~/g,'~0').replace(/\//g,'~1'));if(v!==undefined)out[k]=v;}return out;}
  const r=resolutions[p];if(r&&equal(r.base,b)&&equal(r.live,l)&&equal(r.disk,d)&&['live','disk'].includes(r.choose))return r.choose==='live'?l:d;
  conflicts.push({path:p,base:b,live:l,disk:d});return l;
 }
 return {settings:walk(base,live,disk,''),conflicts};
}
module.exports={merge,equal};
