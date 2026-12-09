// Native model service guard: reuse the existing route policy, one manual recovery grant.
import {makeGate} from 'file:///D:/SoftWare/VScode/install/Project/organization-os/config/dh-request-gate.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
export const name='shopping-native-request-gate';
export function apply(ctx,config){
 const expected={provider:'modelscope',model:'Qwen/Qwen3.8-Flash-Next',baseURL:'https://api-inference.modelscope.cn/v1'};
 const gate=makeGate(expected,1);
 ctx.on('llm-pi-ai/request-headers',(request,headers)=>{
  const permit=JSON.parse(readFileSync(config.permit,'utf8'));
  if(permit.id!==config.id||permit.paidAllowed!==false||permit.syntheticOnly!==true||permit.provider!==expected.provider||permit.model!==expected.model||permit.maxRequests!==1)throw Error('SHOPPING_NATIVE_PERMIT_DENIED');
  gate(request);
  writeFileSync(config.claim,JSON.stringify({id:config.id,provider:expected.provider,model:expected.model,at:new Date().toISOString()}),{flag:'wx'});
  console.error('SHOPPING_NATIVE_ONE_REQUEST');
  return headers;
 });
 console.error('SHOPPING_NATIVE_GATE_MOUNTED');
}
