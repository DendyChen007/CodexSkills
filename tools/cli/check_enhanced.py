"""只读 Codex CLI 延迟检测。默认对照原配置，--https 仅改变本次子进程。"""
import argparse
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import time

BASE = Path(__file__).resolve().parent
bins = Path.home() / "AppData/Local/OpenAI/Codex/bin"
installed = [p for p in bins.glob("*/codex.exe") if p.is_file()]
if not installed:
    raise SystemExit("未找到 Codex 官方桌面版附带的 CLI。")
current = shutil.which("codex.exe")
CLI = str(Path(current) if current and Path(current) in installed else max(installed,key=lambda p:p.stat().st_mtime))
OPTIONS = ['model_provider="openai_https"',
           'model_providers.openai_https.name="OpenAI HTTPS"',
           'model_providers.openai_https.base_url="https://chatgpt.com/backend-api/codex"',
           'model_providers.openai_https.wire_api="responses"',
           'model_providers.openai_https.requires_openai_auth=true',
           'model_providers.openai_https.supports_websockets=false']

def desktop_path():
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    query=("[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
           "Get-AppxPackage -Name OpenAI.Codex | Select-Object -ExpandProperty InstallLocation")
    path=subprocess.check_output([str(shell),'-NoProfile','-NonInteractive','-Command',query],
                                 encoding='utf-8-sig',timeout=15).strip()
    package=Path(path)
    exe=package/'app/ChatGPT.exe'
    if not package.match('OpenAI.Codex_*__2p2nqsd0c76g0') or not exe.is_file():
        raise SystemExit('未找到 Codex 桌面程序。')
    return exe

def proxy_env():
    import urllib.parse
    import urllib.request
    env = dict(os.environ)
    if any(env.get(k) for k in ('HTTPS_PROXY', 'HTTP_PROXY', 'ALL_PROXY')):
        raise SystemExit('已有进程代理，保留现有配置并停止，避免覆盖。')
    url = urllib.request.getproxies().get('https','')
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != 'http' or parsed.hostname not in ('localhost','127.0.0.1','::1')
            or not parsed.port or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path not in ('','/')):
        raise SystemExit('未检测到可复用的 Windows 本机代理，请检查系统代理状态。')
    env.update(HTTPS_PROXY=url, HTTP_PROXY=url, ALL_PROXY=url)
    env.setdefault('NO_PROXY','localhost,127.0.0.1,::1')
    return env

def clean(value):
    if isinstance(value, dict):
        return {k: ('[hidden]' if re.search('authorization|cookie|secret|password|token|api.key|credential|headers',k,re.I) else clean(v)) for k,v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if not isinstance(value,str):
        return value
    value = re.sub(r'(?i)(?:authorization|cookie|password|secret|api[-_]?key|access_token|refresh_token|bearer|basic)\s*[:= ]+.*','[hidden]',value)
    value = re.sub(r'(?i)(?:https?|wss?)://[^\s"]+','[url]',value)
    value = re.sub(r'[\w.+-]+@[\w.-]+|[\w.-]{26,}|sk-[\w-]+','[hidden]',value)
    return value.replace(str(Path.home()),'~').replace(Path.home().name,'[user]')

def ask(root, name, want, https, prompt=None):
    folder=root/name
    folder.mkdir()
    args=[CLI,'exec','--sandbox','read-only','--skip-git-repo-check','--json','--ephemeral']
    if https:
        for opt in OPTIONS:
            args.extend(['-c',opt])
    env=dict(os.environ)
    env['RUST_LOG']='warn,codex_api::endpoint::responses_websocket=debug,codex_core::client=info,codex_core::responses_retry=info'
    start=time.monotonic()
    lock=threading.Lock()
    rows=[]
    answer=''
    with (root/(name+'.jsonl')).open('x',encoding='utf-8') as log:
        def record(kind,**data):
            with lock:
                row=dict(t=round(time.monotonic()-start,3),kind=kind,**data)
                rows.append(row)
                print(json.dumps(row,ensure_ascii=False),file=log,flush=True)
        record('launch',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),https_override=https,proxy_env=bool(env.get("HTTPS_PROXY")))
        proc=subprocess.Popen(args+['-'],cwd=folder,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def read(stream):
            nonlocal answer
            for raw in stream:
                line=raw.decode('utf-8','replace').strip()
                if stream is proc.stderr:
                    if 'connecting to Responses WebSocket' in line:
                        record('ws_connect')
                    elif 'retrying response stream' in line or 'falling back to HTTP' in line:
                        part=re.split('retrying response stream|falling back to HTTP',line)[-1]
                        record('retry' if 'retrying' in line else 'fallback',detail=clean(part),fields=dict(re.findall(r'(retries|max_retries|delay|error_kind|reason|request)="?([\w.]+)',part)))
                    elif re.search(r'\bERROR\b|^error:',line,re.I):
                        record('stderr_error',detail=clean(line))
                    continue
                try:
                    obj=json.loads(line)
                except ValueError:
                    record('other',detail=clean(line))
                    continue
                kind=obj.get('type','unknown')
                if 'error' in kind or 'failed' in kind or obj.get('error') or (obj.get('item') or {}).get('type')=='error':
                    record(kind,event=clean(obj))
                else:
                    item=obj.get('item') or {}
                    if kind=='item.completed' and item.get('type')=='agent_message':
                        answer=item['text'].strip()
                    record(kind,item=item.get('type'))
        readers=[threading.Thread(target=read,args=(stream,)) for stream in (proc.stdout,proc.stderr)]
        for reader in readers:
            reader.start()
        proc.stdin.write((prompt or 'Do not use tools or inspect files. Reply with this exact string only: '+want).encode())
        proc.stdin.close()
        try:
            proc.wait(timeout=195)
        except subprocess.TimeoutExpired:
            record('watchdog_timeout')
            proc.kill()
            proc.wait()
        for reader in readers:
            reader.join()
        kinds=[r['kind'] for r in rows]
        ok=proc.returncode==0 and answer==want and 'turn.completed' in kinds
        record('exit',rc=proc.returncode,ok=ok,retries=kinds.count('retry'),errors=kinds.count('error'))
    print(name,rows[-1],flush=True)
    return ok

def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--https',action='store_true')
    mode.add_argument('--proxy',action='store_true')
    mode.add_argument('--cli',nargs=argparse.REMAINDER)
    mode.add_argument('--desktop',action='store_true')
    parser.add_argument('--single',action='store_true')
    parser.add_argument('--seed',default=secrets.token_hex(4))
    opt=parser.parse_args()
    if opt.cli is not None:
        return subprocess.call([CLI,*opt.cli],env=proxy_env())
    if opt.desktop:
        exe=desktop_path()
        subprocess.Popen([str(exe)], env=proxy_env())
        return 0
    if opt.proxy:
        os.environ.update(proxy_env())
    if not re.fullmatch('[a-f0-9]{8}',opt.seed):
        parser.error('seed needs 8 hex digits')
    root=BASE/(time.strftime('probe-%Y%m%d-%H%M%S-')+secrets.token_hex(2))
    root.mkdir()
    print(root.name,flush=True)
    version=subprocess.check_output([CLI,'--version'],text=True,encoding='utf-8',stderr=subprocess.DEVNULL,timeout=15)
    print(clean(version.strip()),flush=True)
    if not ask(root,'baseline','OK_'+opt.seed[:6],opt.https):
        return 1
    if opt.single:
        return 0
    a,b='A_'+opt.seed,'B_'+opt.seed[::-1]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(ask,root,k,v,opt.https) for k,v in [('A',a),('B',b)]]
        if not all(j.result() for j in jobs):
            return 1
    return int(not ask(root,'join',a+'|'+b,opt.https,'No tools. Join the following two lines with a single |. Output only the result.\n'+a+'\n'+b))

if __name__=='__main__':
    raise SystemExit(main())
