import os,sys,shutil,subprocess as sp,json,time,secrets,re,tempfile,concurrent.futures as cf
from pathlib import Path
def locate():
    user=Path.home()
    candidates=[os.environ.get('STUDIO_CODEX_CLI'),shutil.which('codex.exe')]
    base=user/'AppData/Local/OpenAI/Codex/bin'
    candidates+=sorted(base.glob('*/codex.exe'),key=lambda p:p.stat().st_mtime,reverse=True)
    return next((str(p) for p in candidates if p and Path(p).is_file() and Path(p).name.lower()=='codex.exe'),None)
def classify(s):
    rules=[
      ('认证失败，请核对独立 CLI 登录','unauthorized|invalid_token|refresh_token|not logged in|http[^\\n]{0,10}401'),
      ('访问被拒，请核对账户与组织权限','forbidden|http[^\\n]{0,10}403'),
      ('限流或额度不足，等待额度恢复','429|rate.limit|usage limit|quota'),
      ('代理认证问题','407|proxy authentication'),
      ('证书或 TLS 错误，请核对受信任网络','certificate|tls handshake|ssl error'),
      ('域名解析异常','dns error|name resolution|no such host'),
      ('模型配置问题','model.*(unavailable|not supported|not found|does not exist)'),
      ('本地权限错误，请检查可写目录','permission denied|access is denied|os error 5|拒绝访问'),
      ('服务端错误','bad gateway|service unavailable|http[^\\n]{0,10}50[234]'),
      ('请求超时，原因未定位','request_timeout|timed out|timeout'),
      ('网络连接错误','connection refused|connection reset|error sending request|stream disconnected')]
    return [a for a,b in rules if re.search(b,s,re.I)]
def invoke(cmd,d,env,txt='',limit=20):
    proc=sp.Popen(cmd,cwd=d,env=env,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE)
    try:out,err=proc.communicate(txt.encode(),timeout=limit)
    except sp.TimeoutExpired as e:
        if sys.platform=='win32':
            try:sp.run(['taskkill.exe','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=8)
            except (OSError,sp.TimeoutExpired):pass
        if proc.poll() is None:proc.kill()
        proc.wait(timeout=10)
        return -100,(e.output or b'').decode(errors='replace'),(e.stderr or b'').decode(errors='replace')
    return proc.returncode,out.decode(errors='replace'),err.decode(errors='replace')
def check(exe,root,env,log):
    def simple(*a):return invoke([exe,*a],root,env)
    rc,ver,_=simple('--version')
    log('CLI 版本',next(iter(re.findall(r'\d+\.\d+\.\d+[.a-z0-9-]*',ver)),'未知'))
    rc,o,e=simple('login','status')
    log('登录检查', '通过' if rc==0 else '失败，先在本地 Codex 核对登录状态')
    if rc:return False
    rc,helptext,_=simple('exec','--help')
    if rc or not all(s in helptext for s in ['--json','--sandbox','--skip-git-repo-check']):
        log('当前 CLI 参数不兼容，未运行模型请求');return False
    def ask(name,want,question=None):
        d=root/name;d.mkdir()
        cmd=[exe,'exec','--sandbox','read-only','--skip-git-repo-check','--json']
        if '--ephemeral' in helptext:cmd.append('--ephemeral')
        cmd+=['-']
        start=time.monotonic()
        rc,out,err=invoke(cmd,d,env,question or 'Do not use tools or inspect files. Reply with this exact string only: '+want,150)
        end=time.monotonic()
        events=[];answer='';errors=[]
        for line in out.splitlines():
            try:r=json.loads(line)
            except ValueError:continue
            if not isinstance(r,dict):continue
            typ=r.get('type')
            if typ in ('thread.started','turn.started','turn.completed','turn.failed','error','item.completed'):events.append(typ)
            if typ in ('turn.failed','error'):errors.append(line)
            item=r.get('item') or {}
            if isinstance(item,dict) and typ=='item.completed' and item.get('type')=='agent_message':answer=item.get('text','').strip()
        ok=rc==0 and answer==want and 'turn.completed' in events
        msg='通过' if ok else ('本工具等待 150 秒到期' if rc==-100 else '未通过')
        tips=classify('\n'.join(errors+[err])) if not ok else []
        log(name,msg,'耗时 %.1f 秒'%(end-start),'返回码',rc,'事件',','.join(dict.fromkeys(events)) or '未收到',' / '.join(tips) or ('' if ok else '未确定原因，请在本机检查事件和错误'))
        return ok,answer,start,end
    if not ask('baseline','OK_'+secrets.token_hex(3))[0]:
        log('基础请求失败，停止并发测试。先在普通 Windows 会话而非嵌套 CLI 中复测，若两处都失败，检查上述错误和服务状态。');return False
    with cf.ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(ask,key,key+'_'+secrets.token_hex(4)) for key in ['A','B']]
        a,b=[j.result() for j in jobs]
    overlap=max(a[2],b[2])<min(a[3],b[3])
    log('两个 CLI 进程执行时间重叠',str(overlap))
    if not a[0] or not b[0]:
        log('单次请求已通过，至少一个并发请求失败。工作室暂用 --workers 1，检查限流或并发差异。');return False
    ok=ask('join',a[1]+'|'+b[1],'No tools. Join the following two lines with a single |. Output only the result.\n'+a[1]+'\n'+b[1])[0]
    return ok and overlap
def main():
    exe=locate()
    base=Path(__file__).resolve().parent
    root=base/('test-'+time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(2));root.mkdir()
    report=root/'CLI检测报告.md'
    print(report)
    import threading
    lock=threading.Lock()
    with report.open('w',encoding='utf-8-sig') as f:
        def log(*parts):
            with lock:
                print(*parts,flush=True); print('-',*parts,file=f,flush=True)
        log('仅测 CLI 文本请求，不测试 CAD、SU、文件写入、技能触发或工作室整体流程。')
        if not exe:log('未找到 codex.exe，请在桌面 Codex 中执行本脚本。');return 1
        env=os.environ.copy()
        log('是否配置代理环境变量',str(any(env.get(k) for k in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY'))))
        try:
            with tempfile.TemporaryDirectory(dir=env.get('TEMP') or env.get('TMP')) as td:
                (Path(td)/'probe').write_bytes(b'ok')
            log('临时目录读写清理通过')
        except OSError:
            t=root/'temp';t.mkdir();env.update(TEMP=str(t),TMP=str(t))
            log('系统临时目录测试失败，仅本次子进程改用可写目录')
        try:ok=check(exe,root,env,log)
        except Exception as exc:log('异常',type(exc).__name__,getattr(exc,'errno',''));ok=False
        log('文本并发与汇总通过' if ok else '尚未通过，保留现场排查')
        return int(not ok)
if __name__=='__main__':sys.exit(main())
