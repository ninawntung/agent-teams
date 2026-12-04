module.exports=async({evaluate,cdp,session})=>{
 const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');const checks=[];
 const call=async(op,data,extra={})=>{const r=await fetch(session.url+'/api/'+op,{method:data?'POST':'GET',headers:{Authorization:'Bearer '+session.token,'Content-Type':'application/json',...extra},body:data?JSON.stringify(data):undefined});return {status:r.status,body:await r.json()}};
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 await wait(1000);await evaluate('LogoService.flush()');let s=(await call('state')).body;
 const settings=structuredClone(s.settings);settings.page.w=1600;settings.page.h=900;settings.page.unit='px';settings.page.preset='Custom (px)';
 let r=await call('settings',{project:s.project,revision:s.revision,settings});assert.equal(r.status,200);await wait(900);assert.equal(await evaluate('S.settings.page.w'),1600);assert.equal(await evaluate('document.querySelector("#pageW").value'),'1600');checks.push('Script change reached existing HTML controls without navigation');
 await evaluate('document.querySelector("#pageW").value="1920";document.querySelector("#pageW").dispatchEvent(new Event("change",{bubbles:true}))');await wait(1400);s=(await call('state')).body;assert.equal(s.settings.page.w,1920);checks.push('Manual HTML change read back through script API');
 r=await call('settings',{project:s.project,revision:s.revision-1,settings:s.settings});assert.equal(r.status,409);checks.push('Stale settings rejected with revision conflict');
 r=await call('settings',{project:s.project,revision:s.revision,settings:s.settings},{Origin:'https://untrusted.example'});assert.equal(r.status,403);checks.push('Cross-origin mutation rejected');
 const unauth=await fetch(session.url+'/api/state');assert.equal(unauth.status,401);const traversal=await fetch(session.url+'/../logo-service.cjs');assert.equal(traversal.status,401);checks.push('State requires authentication; arbitrary static files inaccessible');
 r=await call('load',{project:s.project,revision:s.revision,folder:path.dirname(s.project)});assert.equal(r.status,400);checks.push('Unauthorized folder rejected');
 r=await call('save',{project:s.project,revision:s.revision});assert.equal(r.status,200);assert.equal(JSON.parse(fs.readFileSync(r.body.saved)).page.w,1920);checks.push('Atomic disk save read back');
 await cdp('Page.reload');await wait(1600);assert.equal(await evaluate('S.settings.page.w'),1920);checks.push('Reopened HTML restored durable settings');
 await evaluate('exportSvg()');const out=await evaluate('LogoService.lastExport');const svg=fs.readFileSync(out.saved,'utf8');assert(svg.includes('width="1920px"')&&svg.includes('height="900px"'));checks.push('SVG exported using existing HTML engine with exact dimensions');
 const report={passed:checks.length,checks,project:s.project,export:out.saved};fs.writeFileSync(path.join(__dirname,'.local','test-results.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
};
