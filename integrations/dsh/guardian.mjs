// Native Cordis extension. Never send conversation history or tool outputs.
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {dirname,join} from 'node:path';
import {resolvePort} from '../common/endpoint.mjs';

export const name='ai-guardian-local-dsh';
const adapter='dsh-plugin';
const tokenFile=fileURLToPath(new URL('../../.local/access-token',import.meta.url));

export function apply(ctx){register(ctx,tokenFile);}

export function register(ctx,file){
  const pending=new WeakMap();
  async function post(route,data,signal){
    const port=await resolvePort(file);
    const token=(await readFile(file,'utf8')).trim();
    const body=JSON.stringify(data);
    if(!token||Buffer.byteLength(body)>262144)throw Error('Invalid request');
    const deadline=AbortSignal.timeout(3000);
    const res=await fetch('http://127.0.0.1:'+port+'/api/'+route,{
      method:'POST',redirect:'error',signal:signal?AbortSignal.any([signal,deadline]):deadline,
      headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body
    });
    if(!res.ok)throw Error('Guardian unavailable');
    return res.json();
  }
  function report(identity,status){
    void post('receipt',{...identity,status}).catch(()=>{ /* missing receipt stays unknown */ });
  }
  ctx.on('tools/pre-execute',async(exec,next)=>{
    let mode='observe';
    try{
      let raw;
      try{raw=await readFile(join(dirname(file),'runtime-modes.json'),'utf8');}
      catch(err){if(err.code!=='ENOENT')throw err;}
      if(raw!==undefined){
        mode='protect';
        const settings=JSON.parse(raw);
        if(!settings||typeof settings!=='object'||Array.isArray(settings))throw Error('Invalid modes');
        const value=settings[adapter];
        if(value!==undefined&&!['observe','protect'].includes(value))throw Error('Invalid mode');
        mode=value??'observe';
      }
      const session_id=exec.agent?.session?.header?.id;
      const {callId:tool_use_id,name:tool_name,arguments:tool_input}=exec;
      const payload={session_id,tool_use_id,tool_name,tool_input};
      const cwd=exec.agent?.session?.header?.cwd;
      if(typeof cwd==='string'&&cwd&&!exec.parent?.host)payload.cwd=cwd;
      const event=await post('dsh/check',{mode,payload},exec.signal);
      if(event?.source_adapter!==adapter||!['observe','protect'].includes(event.mode)||
         !['pass','warn','deny','review'].includes(event.verdict)||!Array.isArray(event.findings)||
         event.is_demo!==false||event.tool_name!==tool_name)throw Error('Invalid decision');
      const identity={adapter,session_id,call_id:tool_use_id};
      if(exec.signal?.aborted)return {kind:'cancel'};
      if(['deny','review'].includes(event.verdict)){
        report(identity,'blocked');
        return {kind:'deny',reason:event.verdict==='review'
          ?'Guardian 请你在控制台核对本次操作。授权后需在同一会话重新发起相同动作。'
          :'Guardian 已拒绝本次工具调用。请在控制台查看原因。'};
      }
      pending.set(exec,identity);
    }catch{
      if(exec.signal?.aborted)return {kind:'cancel'};
      if(mode==='protect')return {kind:'deny',reason:'Guardian 严格保护检查未完成，请检查本地后台。'};
    }
    // Never catch downstream failures or override the host's permission decision.
    return next();
  });
  ctx.on('tools/result',(exec,result)=>{
    const identity=pending.get(exec);
    pending.delete(exec);
    if(identity&&typeof result?.isError==='boolean')report(identity,result.isError?'failed':'succeeded');
  });
}
