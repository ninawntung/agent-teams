/* Uses the existing page's settings, render and export functions. */
if(location.protocol==='http:'&&location.hostname==='127.0.0.1'){
 const auth=location.hash.slice(1)||sessionStorage.getItem('logoServiceToken');
 if(auth){sessionStorage.setItem('logoServiceToken',auth);history.replaceState(null,'',location.pathname)}
 let rev=-1,project=null,dirty=false,applying=false,busy=false,conflict=false,lastSettings='',assetIds='';
 const api=async(route,data)=>{const r=await fetch('/api/'+route,{method:data?'POST':'GET',headers:{Authorization:'Bearer '+auth,'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined});const b=await r.json();if(!r.ok){if(r.status===409)conflict=true;throw Error(b.error)}return b};
 const originalSaveSoon=saveSoon;
 saveSoon=function(){if(S.source==='service'){dirty=true;clearTimeout(saveT);saveT=setTimeout(()=>saveSettings(false),700)}else originalSaveSoon()};
 const originalSave=saveSettings;
 async function commit(){if(conflict)throw Error('Conflicting edits preserved in this page. Copy pending settings with LogoService.pending(); reopen a new page to read current state.');const snapshot=JSON.stringify(S.settings);const b=await api('settings',{revision:rev,project,settings:JSON.parse(snapshot)});rev=b.revision;dirty=JSON.stringify(S.settings)!==snapshot;lastSettings=snapshot;return b}
 saveSettings=async function(explicit){if(S.source!=='service')return originalSave(explicit);if(busy){dirty=true;clearTimeout(saveT);saveT=setTimeout(()=>saveSettings(explicit),150);return}busy=true;try{if(dirty||JSON.stringify(S.settings)!==lastSettings)await commit();const b=await api('save',{revision:rev,project});setStatus('Saved '+b.saved)}catch(e){dirty=true;setStatus('Save failed — '+e.message)}finally{busy=false}};
 const originalOutput=saveOutput;
 saveOutput=async function(blob,name){if(S.source!=='service')return originalOutput(blob,name);if(!name.endsWith('.svg'))return originalOutput(blob,name);if(dirty)await commit();const bytes=new Uint8Array(await blob.arrayBuffer());let text='';for(let i=0;i<bytes.length;i+=8192)text+=String.fromCharCode(...bytes.subarray(i,i+8192));const b=await api('export',{revision:rev,project,name,data:btoa(text)});window.LogoService.lastExport=b;return b.saved};
 async function apply(b){applying=true;try{const ids=b.logos.map(a=>a.id).join();if(project!==b.project||assetIds!==ids){S.categories=[];const cats=new Map();for(const a of b.logos){if(!cats.has(a.folder)){const p=parseNum(a.folder);cats.set(a.folder,{folder:a.folder,num:p.num,name:p.name,logos:[]})}const r=await fetch('/api/asset?id='+a.id,{headers:{Authorization:'Bearer '+auth}});if(!r.ok)throw Error('Asset read failed');const file=new File([await r.blob()],a.name);const q=parseNum(a.name.replace(/\.[^.]+$/,''));cats.get(a.folder).logos.push({file,fname:a.name,ext:a.name.split('.').pop().toLowerCase(),num:q.num,name:q.name,sig:a.id})}S.categories=[...cats.values()].sort(byNum);S.categories.forEach(c=>c.logos.sort(byNum));assetIds=ids;}
 const oldTrim=S.settings.trim.white;project=b.project;rev=b.revision;S.source='service';S.rootName=project.split(/[\\/]/).pop();S.dir=null;S.canWrite=false;S.settings=mergeSettings(b.settings||{});ensureCatSettings();if(oldTrim!==S.settings.trim.white)cache.clear();await processAll();syncControls();renderCats();render();['#btnSave','#btnSvg'].forEach(s=>$(s).disabled=false);lastSettings=JSON.stringify(S.settings);setStatus('Connected · '+S.rootName+' · revision '+rev);
 }finally{applying=false}}
 async function poll(){if(busy||applying)return;busy=true;try{const b=await api('state');if(!b.project)return;if(b.revision!==rev||b.project!==project){if(dirty){conflict=true;setStatus('Revision conflict — pending edits preserved; save paused')}else if(!conflict)await apply(b)}}catch(e){setStatus('Connection interrupted — pending edits preserved. '+e.message)}finally{busy=false}}
 window.LogoService={ready:false,lastExport:null,pending:()=>JSON.stringify(S.settings,null,2),state:()=>({project,revision:rev,dirty,conflict,settings:S.settings,logos:S.categories.flatMap(c=>c.logos.map(l=>({key:l.key,error:l.error}))),layout:S.layout}),flush:()=>saveSettings(true),poll};
 // Native folder picking authorizes only the selected folder via the local script registration workflow.
 // Existing manual additions remain available; protect service-backed state from transient source replacement.
 $('#btnFolder').onclick=async()=>{try{if(dirty)await commit();const b=await api('pick-folder',{project,revision:rev});if(b.project)await apply(b)}catch(e){setStatus('Could not open folder — '+e.message)}};
 $('#btnReconnect').hidden=true;
 // Opening another live page is read-only. Manual edits still use the existing
 // save controls; startup must never persist or normalize the shared state.
 poll().then(()=>{window.LogoService.ready=true});setInterval(poll,350);
}
