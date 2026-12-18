import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {register} from '../integrations/dsh/guardian.mjs';

async function fixture(t){
  const home=await mkdtemp(join(tmpdir(),'guardian-dsh-'));
  t.after(()=>rm(home,{recursive:true,force:true}));
  const file=join(home,'access-token'),handlers={};
  await writeFile(file,'fixture');
  register({on:(name,handler)=>{handlers[name]=handler;}},file);
  const exec={agent:{session:{header:{id:'s1',cwd:'/work/商城'},messages:['private conversation']}},
    callId:'call1',name:'read',arguments:{path:'sample.txt'}};
  return {home,exec,before:handlers['tools/pre-execute'],after:handlers['tools/result']};
}

test('DSH sends workspace and tool identity without conversation or result text',{timeout:5000},async t=>{
  const {exec,before,after}=await fixture(t);
  let received;
  const receipt=new Promise(resolve=>{received=resolve;});
  const requests=[];
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    requests.push(JSON.parse(options.body));
    if(url.endsWith('/receipt'))received();
    return {ok:true,json:async()=>({source_adapter:'dsh-plugin',mode:'observe',is_demo:false,
      verdict:'pass',findings:[],tool_name:'read'})};
  });
  assert.equal(await before(exec,()=>42),42);
  after(exec,{isError:false,text:'private output'});
  await receipt;
  assert.deepEqual(requests[0].payload,{session_id:'s1',cwd:'/work/商城',tool_name:'read',
    tool_use_id:'call1',tool_input:{path:'sample.txt'}});
  assert.deepEqual(requests[1],{adapter:'dsh-plugin',session_id:'s1',call_id:'call1',status:'succeeded'});
});

test('DSH offline observation delegates once and strict mode stops the call',async t=>{
  const {home,exec,before}=await fixture(t);
  t.mock.method(globalThis,'fetch',async()=>{throw Error('offline');});
  let calls=0;
  const next=()=>{calls++;throw Error('host failure');};
  await assert.rejects(before(exec,next),/host failure/);
  await writeFile(join(home,'runtime-modes.json'),'{"dsh-plugin":"protect"}');
  assert.equal((await before(exec,next)).kind,'deny');
  assert.equal(calls,1);
});
