// Loopback service. No third-party packages; uses the bundled Node runtime.
const http=require('node:http'), fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const {merge:mergeVersions,equal}=require('./logo-settings-merge.cjs');
const APP=__dirname, PORT=18765, ORIGIN=`http://127.0.0.1:${PORT}`;
const runtime=path.join(APP,'.local'); fs.mkdirSync(runtime,{recursive:true});
const configPath=path.join(runtime,'projects.json'), sessionPath=path.join(runtime,'session.json');
const read=(p,d)=>{try{return JSON.parse(fs.readFileSync(p,'utf8'))}catch{return d}};
function atomic(p,data){fs.mkdirSync(path.dirname(p),{recursive:true}); const t=p+'.tmp-'+crypto.randomUUID();fs.writeFileSync(t,data);fs.renameSync(t,p)}
function backup(p){if(fs.existsSync(p)){const d=path.join(path.dirname(p),'_backup','before-logo-agent-'+Date.now());fs.mkdirSync(d,{recursive:true});fs.copyFileSync(p,path.join(d,path.basename(p)))}}
function inside(p,root){const rel=path.relative(fs.realpathSync(root),fs.realpathSync(p));return !rel.startsWith('..')&&!path.isAbsolute(rel)}
function config(){return read(configPath,{projects:[]})}
function authorized(root){const real=fs.realpathSync(root);if(!config().projects.some(p=>fs.realpathSync(p)===real))throw Error('Folder not authorized by local script');return real}
function files(root){let out=[];function walk(dir){for(const e of fs.readdirSync(dir,{withFileTypes:true})){if(e.name.startsWith('.')||e.name.startsWith('_')||e.name==='node_modules')continue;const p=path.join(dir,e.name);if(!inside(p,root))throw Error('Source escapes authorized root');if(e.isDirectory())walk(p);else if(/\.(svg|png|jpe?g)$/i.test(e.name)){const rel=path.relative(root,p).split(path.sep);const folder=rel.length>1?rel[0]:'Logos';out.push({id:crypto.createHash('sha256').update(p).digest('hex'),name:e.name,folder,path:p})}}}walk(root);return out}
let current=read(path.join(runtime,'current.json'),null), revision=0, token=crypto.randomBytes(32).toString('hex');
function diskHash(p){return fs.existsSync(p)?crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex'):null}
const revisionBases=new Map();
function remember(){revisionBases.set(revision,structuredClone(current?.settings));while(revisionBases.size>40)revisionBases.delete(revisionBases.keys().next().value)}
function activate(root){root=authorized(root);const assets=files(root);if(!assets.length)throw Error('No logos in folder');const p=path.join(root,'logo-layout.json');if(fs.existsSync(p)&&!inside(p,root))throw Error('Settings escape authorized root');current={project:root,settings:read(p,null),baselineSettings:read(p,null),diskHash:diskHash(p),assets};revision++;remember();atomic(path.join(runtime,'current.json'),JSON.stringify(current));}
const handoverPath=path.join(runtime,'restart-state.json'),handover=read(handoverPath,null);
if(handover){authorized(handover.current.project);validate(handover.current.settings);current=handover.current;current.assets=files(current.project);revision=handover.revision;token=handover.token;remember();fs.unlinkSync(handoverPath)}else if(current){try{activate(current.project)}catch{current=null}}
function state(){return {project:current?.project||null,revision,settings:current?.settings||null,logos:(current?.assets||[]).map(({path,...a})=>a),warnings:[]}}
function validate(s){if(!s||typeof s!=='object'||!s.page||!Number.isFinite(s.page.w)||!Number.isFinite(s.page.h)||s.page.w<=0||s.page.h<=0||s.page.w>100000||s.page.h>100000||!['mm','px'].includes(s.page.unit))throw Error('Invalid page dimensions');if(JSON.stringify(s).length>1000000)throw Error('Settings too large');}
function save(resolutions={},expectedDiskHash){
 if(!current?.settings)throw Error('No settings loaded');
 const p=path.join(current.project,'logo-layout.json');if(fs.existsSync(p)&&!inside(p,current.project))throw Error('Settings escape authorized root');
 const observed=diskHash(p);if(expectedDiskHash!==undefined&&observed!==expectedDiskHash)throw Error('Disk changed again; reread before reconciliation');
 let settings=current.settings;
 if(observed!==current.diskHash){
  if(!current.baselineSettings)throw Error('No verified baseline; preserving both versions');
  const disk=JSON.parse(fs.readFileSync(p,'utf8'));validate(disk);
  const result=mergeVersions(current.baselineSettings,current.settings,disk,resolutions);
  if(result.conflicts.length){const e=Error('Settings conflict: '+result.conflicts.map(x=>x.path).join(', '));e.conflicts=result.conflicts;throw e;}
  settings=result.settings;
 }
 validate(settings);if(diskHash(p)!==observed)throw Error('Disk changed during reconciliation; edits preserved');
 backup(p);const recovery=path.join(current.project,'_backup','before-autosave-reconcile-'+Date.now());fs.mkdirSync(recovery,{recursive:true});atomic(path.join(recovery,'live-settings.json'),JSON.stringify(current.settings,null,2));
 atomic(p,JSON.stringify(settings,null,2));current.settings=settings;current.baselineSettings=structuredClone(settings);current.diskHash=diskHash(p);atomic(path.join(runtime,'current.json'),JSON.stringify(current));return p;
}

const server=http.createServer(async(req,res)=>{function reply(code,data,type='application/json'){res.writeHead(code,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"frame-ancestors 'none'"});res.end(type==='application/json'?JSON.stringify(data):data)}
try{
 if(req.headers.host!==`127.0.0.1:${PORT}`)return reply(403,{error:'Invalid host'});
 if(req.headers.origin&&req.headers.origin!==ORIGIN)return reply(403,{error:'Invalid origin'});
 const u=new URL(req.url,ORIGIN);
 if(req.method==='GET'&&u.pathname==='/health')return reply(200,{ok:true,application:'Nina Logo Layout Tool'});
 if(req.method==='GET'&&['/','/logo-layout-tool.html','/logo-bridge.js'].includes(u.pathname)){const name=u.pathname==='/logo-bridge.js'?'logo-bridge.js':'logo-layout-tool.html';return reply(200,fs.readFileSync(path.join(APP,name)),name.endsWith('.js')?'application/javascript':'text/html; charset=utf-8')}
 if(req.headers.authorization!==`Bearer ${token}`)return reply(401,{error:'Authentication required'});
 if(req.method==='GET'&&u.pathname==='/api/state')return reply(200,state());
 if(req.method==='GET'&&u.pathname==='/api/asset'){const a=current?.assets.find(a=>a.id===u.searchParams.get('id'));if(!a||!inside(a.path,current.project))return reply(404,{error:'Unknown asset'});return reply(200,fs.readFileSync(a.path),/svg$/i.test(a.name)?'image/svg+xml':'application/octet-stream')}
 if(req.method!=='POST')return reply(404,{error:'Unknown operation'});
 let chunks=[],size=0;for await(const c of req){size+=c.length;if(size>25000000)throw Error('Request too large');chunks.push(c)}const b=JSON.parse(Buffer.concat(chunks).toString()||'{}');
 if(u.pathname==='/api/shutdown'){reply(200,{ok:true});return setTimeout(()=>server.close(()=>process.exit()),100)}
 if(b.revision!==revision||b.project!==(current?.project||null))return reply(409,{error:'Revision conflict: pending edits preserved; read current state before retrying',...state()});
 if(u.pathname==='/api/pick-folder'){const {execFile}=require('node:child_process');const folder=await new Promise((resolve,reject)=>execFile('powershell.exe',['-NoProfile','-STA','-Command','Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description="Choose logo project folder"; if($d.ShowDialog() -eq "OK"){[Console]::Write($d.SelectedPath)}'],{windowsHide:true},(e,out)=>e?reject(e):resolve(out.trim())));if(!folder)return reply(200,state());if(b.revision!==revision)return reply(409,{error:'Project changed while choosing folder'});if(current?.settings)save();const c=config();if(!c.projects.includes(folder)){c.projects.push(folder);atomic(configPath,JSON.stringify(c))}activate(folder);return reply(200,state())}
 if(u.pathname==='/api/load'){if(current?.settings)save();activate(b.folder);return reply(200,state())}
 if(!current)throw Error('Load an authorized folder first');
 if(u.pathname==='/api/settings'){validate(b.settings);const result=mergeVersions(revisionBases.get(revision)??current.settings,b.settings,current.settings);if(result.conflicts.length)return reply(409,{error:'Concurrent settings edits preserved',conflicts:result.conflicts,...state()});current.settings=result.settings;revision++;remember();return reply(200,state())}
 if(u.pathname==='/api/reconcile'){const saved=save(b.resolutions||{},b.diskHash);return reply(200,{...state(),saved})}
 if(u.pathname==='/api/save'){const saved=save();revision++;remember();return reply(200,{...state(),saved})}
 if(u.pathname==='/api/export'){if(typeof b.name!=='string'||path.basename(b.name)!==b.name||!b.name.endsWith('.svg'))throw Error('SVG filename only');const out=path.join(current.project,'_exports');fs.mkdirSync(out,{recursive:true});if(!inside(out,current.project))throw Error('Output escapes root');const target=path.join(out,b.name);if(fs.existsSync(target)&&!inside(target,current.project))throw Error('Output escapes root');const svg=Buffer.from(b.data,'base64');if(!svg.toString().includes('<svg'))throw Error('Invalid SVG');backup(target);atomic(target,svg);return reply(200,{saved:target,revision,project:current.project})}
 reply(404,{error:'Unknown operation'});
}catch(e){reply(400,{error:e.message,...(e.conflicts?{conflicts:e.conflicts}:{})})}});
server.on('error',e=>{fs.writeFileSync(path.join(runtime,'startup-error.txt'),e.message);process.exit(1)});
server.listen(PORT,'127.0.0.1',()=>atomic(sessionPath,JSON.stringify({url:ORIGIN,token,pid:process.pid})));
