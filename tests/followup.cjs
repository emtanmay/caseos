// Run with node --test tests/followup.cjs and jsdom@26 on NODE_PATH.
// Network calls are stubbed. No user data or API key is needed.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {JSDOM} = require('jsdom');
const html=readFileSync(join(__dirname,'../index.html'),'utf8');
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const story='The dealership damaged my car during servicing, refused warranty repairs and failed to respond to my written complaint.';
const report={sections:[],unavailable:[],do:[],avoid:[],proof:[],examples:[],sources:[],library:{courts:[]},listings:0};
function setup(t,overrides={}){
 const calls=[],errors=[];
 const mock={'/api/topics':{dealer:{label:'Vehicle service'}},'/api/intake':{questions:['When?','What evidence?']},'/api/guide':report,'/api/understand':{},...overrides};
 const dom=new JSDOM(html,{runScripts:'dangerously',beforeParse(w){
   w.HTMLElement.prototype.scrollIntoView=w.scrollTo=()=>{};
   w.alert=m=>errors.push(m);
   w.addEventListener('error',e=>errors.push(e.message));
   w.fetch=async(url,opts)=>{
     if(opts)calls.push([url,JSON.parse(opts.body)]);
     const value=mock[url];
     return {ok:true,json:async()=>typeof value==='function'?value():value};
   };
 }});
 t.after(()=>{dom.window.close();assert.deepEqual(errors,[])});
 const get=s=>dom.window.document.querySelector(s);
 const click=s=>{assert.ok(!get(s).closest('[hidden]'),s);get(s).click()};
 const input=(s,v)=>{get(s).value=v;get(s).dispatchEvent(new dom.window.Event('input'))};
 input('#story',story);
 const begin=async()=>{click('#personal');click('#agree');await tick()};
 return {get,click,input,calls,begin};
}
test('wait for a click after intake, keep typed answers, send only once',async t=>{
 const {get,click,input,calls,begin}=setup(t);
 await begin();
 assert.equal(get('#consult').hidden,false);
 assert.equal(get('#report').hidden,true);
 assert.match(get('#consult button').textContent,/Skip/);
 input('#detail-1','Signed job card\nand receipt');
 click('#backStory');click('#personal');await tick();
 assert.equal(get('#detail-1').value,'Signed job card\nand receipt');
 assert.equal(calls.length,1);
 assert.match(get('#consult button').textContent,/with these answers/);
 click('#consult button');click('#consult button');await tick();
 assert.equal(calls.length,2);
 assert.equal(calls[1][0],'/api/guide');
 assert.equal(calls[1][1].answers,'What evidence?\nSigned job card\nand receipt');
 assert.equal(get('#report').hidden,false);
 const edit=Array.from(get('#blocks').querySelectorAll('button')).find(b=>b.textContent==='Edit my answers');
 edit.click();await tick();
 assert.equal(calls.length,2);
 assert.equal(get('#detail-1').value,'Signed job card\nand receipt');
});
test('intake outage still waits for a deliberate skip',async t=>{
 const {get,click,calls,begin}=setup(t,{'/api/intake':()=>{throw Error('offline')}});
 await begin();
 assert.ok(get('#detail-2'));
 assert.equal(calls.length,1);
 click('#consult button');await tick();
 assert.equal(calls[1][1].answers,'');
 assert.equal(get('#report').hidden,false);
 click('#newCase');
 assert.equal(get('#story').value,'');
 assert.equal(get('#detail-0'),null);
});
test('cancel and story edits invalidate an old request',async t=>{
 const {promise,resolve}=Promise.withResolvers();
 const {get,click,input,calls,begin}=setup(t,{'/api/intake':promise});
 click('#personal');click('#cancelConsent');
 assert.equal(calls.length,0);
 await begin();input('#story','A different story.');
 resolve({questions:['Old?']});await tick();
 assert.equal(get('#consult').hidden,true);
 assert.equal(get('#report').hidden,true);
 assert.equal(calls.length,1);
});
test('late guide cannot hijack the story after Back',async t=>{
 const {promise,resolve}=Promise.withResolvers();
 const {get,click,input,begin}=setup(t,{'/api/guide':promise});
 await begin();input('#detail-0','Yesterday');click('#consult button');
 click('#backStory');click('#personal');
 assert.equal(get('#detail-0').readOnly,false);
 assert.equal(get('#consult button').disabled,false);
 input('#detail-0','Last week');resolve(report);await tick();
 assert.equal(get('#report').hidden,true);
 assert.equal(get('#detail-0').value,'Last week');
});
test('basic path pauses for a long story and sends only the topic',async t=>{
 const {get,click,calls}=setup(t);
 click('#go');await tick();
 assert.equal(get('#follow').hidden,false);
 click('#questions button');await tick();
 assert.equal(calls.length,0);
 click('#makeBasic');await tick();
 assert.deepEqual(calls,[['/api/understand',{topic:'dealer',use_ai:true}]]);
 assert.equal(get('#report').hidden,false);
});
