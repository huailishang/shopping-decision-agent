"""Native Harness headless transport diagnostic; loopback SSE only.
No real keys, user input, external model request, or budget reset.
Use the installed native model adapter and the existing minimal tool-disabled overlay.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from tempfile import TemporaryDirectory
import os,subprocess,json,yaml,hashlib
from dsh_route import command,MINIMAL,HERE

MODEL='shopping-fixture-v1'
PROVIDER='shopping-loopback'
KEY='synthetic-shopping-fixture-only'
PROMPT='Return exactly SHOPPING_NATIVE_OK'
ANSWER='SHOPPING_NATIVE_OK'

def probe(prompt_text=PROMPT,answer_text=ANSWER,*,return_reply=False):
    # Only the loopback fixture caller supplies structured synthetic data.
    observed=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=32768:raise ValueError()
                data=json.loads(self.rfile.read(n))
                valid=(not observed and self.path=='/v1/chat/completions'
                       and self.headers.get('Authorization')=='Bearer '+KEY
                       and data.get('model')==MODEL and data.get('stream') is True
                       and not data.get('tools')
                       and any(prompt_text in str(x.get('content','')) for x in data.get('messages',[]) if x.get('role')=='user'))
                observed.append({'valid':valid,'model_matches':data.get('model')==MODEL,'tools_count':len(data.get('tools') or []),'tool_names':[x.get('function',{}).get('name') for x in data.get('tools') or []],'stream':data.get('stream') is True})
                if not valid:self.send_error(400);return
                self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Connection','close');self.end_headers()
                base={'id':'chatcmpl-shopping-fixture','object':'chat.completion.chunk','created':1,'model':MODEL}
                for c in [{'index':0,'delta':{'role':'assistant','content':answer_text},'finish_reason':None},{'index':0,'delta':{},'finish_reason':'stop'}]:
                    self.wfile.write(('data: '+json.dumps({**base,'choices':[c]})+'\n\n').encode())
                self.wfile.write(b'data: [DONE]\n\n');self.wfile.flush()
            except (OSError,ValueError,TypeError):self.send_error(400)
    server=HTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    result={'real_model_calls':0,'fixture_only':True,'managed_credential_used':False}
    try:
        with TemporaryDirectory(prefix='shopping-native-',dir=HERE,ignore_cleanup_errors=True) as temp:
            root=Path(temp);home=root/'home';home.mkdir();work=root/'work';work.mkdir()
            base=yaml.safe_load(MINIMAL.read_text(encoding='utf8'))
            # No real provider or credential store in the composed fixture profile.
            base=[x for x in base if x.get('id') not in ('agent-default-model','credentials')]
            url=f'http://127.0.0.1:{server.server_port}/v1'
            base += [{'id':'tool-working-directory','disabled':True},{'id':'credentials','disabled':False,'config':{'path':str(home/'fixture-credentials.yaml'),'watch':False}},
              {'id':'agent-default-model','config':{'provider':PROVIDER,'model':MODEL}},
              {'id':'llm-pi-ai','config':{'providers':{PROVIDER:{'api':'openai-completions','baseURL':url,'apiKeyEnv':'SHOPPING_FIXTURE_KEY',
                 'models':[{'id':MODEL,'contextWindow':8192,'maxTokens':4096,'input':['text']}],
                 'transport':'sse','timeoutMs':10000,'cacheRetention':'none','retryPolicy':{'mode':'normal','maxRetries':0}}}}}]
            patch=root/'route.yml';patch.write_text(yaml.safe_dump(base,sort_keys=False),encoding='utf8')
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','SYSTEMDRIVE','WINDIR','COMSPEC','PATH','PATHEXT','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMDATA','PROGRAMFILES')}
            env.update(ELECTRON_RUN_AS_NODE='1',DSH_HOME=str(home),SHOPPING_FIXTURE_KEY=KEY)
            args=command('--patch',patch)
            p=subprocess.run(args+['--dump-config'],cwd=work,env=env,capture_output=True,timeout=15)
            rows=yaml.load(p.stdout.decode('utf8'),Loader=yaml.BaseLoader) if p.returncode==0 else []
            idx={x['id']:x for x in rows if isinstance(x,dict) and 'id' in x}
            providers=idx.get('llm-pi-ai',{}).get('config',{}).get('providers',{})
            forbidden=[x['id'] for x in base if x.get('disabled') is True]
            exact=set(providers)=={PROVIDER} and providers[PROVIDER]['baseURL']==url and all(idx.get(k,{}).get('disabled')=='true' for k in forbidden)
            result.update(compose_exit=p.returncode,only_loopback_provider=exact,disabled_count=len(forbidden))
            if not exact:return result
            p=subprocess.run(args+['--json','--permission-mode','read-only','--approval-policy','never','-'],cwd=work,env=env,input=prompt_text.encode('utf8'),capture_output=True,timeout=30)
            out=p.stdout.decode('utf8',errors='replace')
            err=p.stderr.decode('utf8',errors='replace')
            events=[json.loads(line) for line in out.splitlines() if line.strip()]
            finals=[e.get('text') for e in events if e.get('type')=='final']
            received=finals[0] if len(finals)==1 else None
            tool_calls=sum(e.get('type')=='tool_call' for e in events)
            result.update(exit=p.returncode,answer_marker=received==answer_text,tool_calls=tool_calls,wire_requests=len(observed),wire_checks=observed,
                          stdout_sha256=hashlib.sha256(p.stdout).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr).hexdigest())
            # Only safe diagnostic categories. Never save raw runtime output.
            result['diagnostic_markers']=[x for x in ('MISSING_CREDENTIAL','MODEL_NOT_FOUND','permission','Error','timeout','failed','unknown') if x.lower() in (out+err).lower()]
            result['passed']=p.returncode==0 and received==answer_text and tool_calls==0 and len(observed)==1 and observed[0]['valid']
            if return_reply and result['passed']:result['fixture_reply']=received
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:
        result.update(error_type=type(e).__name__,wire_requests=len(observed))
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)
    return result
if __name__=='__main__':print(json.dumps(probe(),ensure_ascii=True))
