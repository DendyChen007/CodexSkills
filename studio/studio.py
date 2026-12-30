"""Interior design studio: local task orchestration (Python 3.10+, stdlib)."""
from __future__ import annotations
import argparse, concurrent.futures as futures, contextlib, datetime as dt, json, os, re, shutil, subprocess, sys, tempfile, uuid, zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
ROLES = {'design-director','gstarcad-drafting','sketchup-modeling','design-visualization','engineering-excel','design-documentation','design-presentation','design-quality-check'}
ID = re.compile(r'^[a-z][a-z0-9_-]{0,47}$')
STATES = {'pending','running','awaiting_approval','awaiting_manual','done','failed'}

def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def read_json(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write_json(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    temp = p.with_name(p.name + '.' + uuid.uuid4().hex + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    os.replace(temp, p)
def relative(name):
    if not isinstance(name,str) or not name or '\\' in name or ':' in name or '\x00' in name: raise ValueError(f'非法相对路径: {name!r}')
    p=PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '.' == str(p) or any(s in ('','.') for s in name.split('/')): raise ValueError(f'非法相对路径: {name!r}')
    if any(part.rstrip(' .')!=part or re.search(r'[<>"|?*]',part) or re.fullmatch(r'(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',part) for part in p.parts): raise ValueError(f'Windows 不支持的路径: {name!r}')
    return p

def inside(root,name):
    p=root.joinpath(*relative(name).parts)
    if not p.resolve().is_relative_to(root.resolve()): raise ValueError(f'路径越界: {name}')
    return p

def validate(plan):
    if not isinstance(plan,dict) or plan.get('schema_version')!=1 or not isinstance(plan.get('title'),str) or not plan['title'].strip(): raise ValueError('schema_version 必须为 1，title 非空')
    tasks=plan.get('tasks')
    if not isinstance(tasks,list) or not 1<=len(tasks)<=50: raise ValueError('tasks 数量应为 1–50')
    mapping={}
    for t in tasks:
        if not isinstance(t,dict): raise ValueError('任务必须是对象')
        tid=t.get('id'); role=t.get('role'); mode=t.get('mode','agent')
        if not isinstance(tid,str) or not ID.fullmatch(tid) or tid in mapping: raise ValueError(f'无效或重复任务 ID: {tid}')
        if role not in ROLES or mode not in ('agent','manual'): raise ValueError(f'{tid}: 无效 role 或 mode')
        if not isinstance(t.get('instruction'),str) or not t['instruction'].strip(): raise ValueError(f'{tid}: instruction 不能为空')
        if not isinstance(t.get('approval_required',False),bool): raise ValueError(f'{tid}: approval_required 须为布尔值')
        for key in ('depends_on','inputs','outputs'):
            if not isinstance(t.get(key),list) or not all(isinstance(x,str) for x in t[key]) or len({x.casefold() for x in t[key]})!=len(t[key]): raise ValueError(f'{tid}: {key} 必须是无重复字符串列表')
        if not t['outputs']: raise ValueError(f'{tid}: outputs 不能为空')
        for item in t['inputs']+t['outputs']: relative(item)
        mapping[tid]=t
    for tid,t in mapping.items():
        if tid in t['depends_on'] or any(x not in mapping for x in t['depends_on']): raise ValueError(f'{tid}: 依赖不存在或自循环')
    visited=set(); active=set()
    def visit(tid):
        if tid in active: raise ValueError('任务存在循环依赖')
        if tid in visited:return
        active.add(tid)
        for dep in mapping[tid]['depends_on']:visit(dep)
        active.remove(tid);visited.add(tid)
    for tid in mapping:visit(tid)
    return mapping

def load(project):
    plan=read_json(project/'jobs.json'); tasks=validate(plan); state=read_json(project/'state.json')
    if set(tasks)!=set(state.get('tasks',{})): raise ValueError('任务 ID 与状态不一致；请新建项目，不要直接改已启动任务表')
    for s in state['tasks'].values():
        if s.get('status') not in STATES: raise ValueError('未知任务状态')
    import hashlib
    signature=hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if state.get('plan_sha256')!=signature: raise ValueError('jobs.json 已修改；请用新任务表新建一个修订项目，避免复用错误状态')
    return plan,tasks,state

def initialize(project, plan_path, brief_path):
    import hashlib
    plan=read_json(plan_path); tasks=validate(plan)
    if project.exists(): raise ValueError('项目目录已存在，请选新目录（不会覆盖）')
    project.mkdir(parents=True)
    for d in ('source','deliverables','work','logs'): (project/d).mkdir()
    write_json(project/'jobs.json',plan)
    shutil.copy2(brief_path,project/'brief.md')
    write_json(project/'state.json',{'plan_sha256':hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'tasks':{k:{'status':'pending','note':'','updated_at':now()} for k in tasks}})
    print(f'项目已创建: {project}')

@contextlib.contextmanager
def lock(project):
    p=project/'.studio.lock'
    try: fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise ValueError('项目已锁定，另一个执行程序可能在运行。若确认异常退出且所有子进程已结束，使用 recover。')
    try:
        with os.fdopen(fd,'w') as f:f.write(str(os.getpid()))
        yield
    finally:p.unlink(missing_ok=True)

def set_state(project,state,tid,status,note=''):
    state['tasks'][tid]={'status':status,'note':note,'updated_at':now()};write_json(project/'state.json',state)

def check_files(folder, names):
    errors=[]
    for name in names:
        p=inside(folder,name)
        if not p.is_file() or p.is_symlink() or p.stat().st_size==0: errors.append(name); continue
        if p.suffix.lower() in ('.pptx','.xlsx','.docx'):
            part={'.pptx':'ppt/presentation.xml','.xlsx':'xl/workbook.xml','.docx':'word/document.xml'}[p.suffix.lower()]
            try:
                with zipfile.ZipFile(p) as z:
                    if part not in z.namelist() or z.testzip() is not None: errors.append(name)
            except (zipfile.BadZipFile,OSError): errors.append(name)
    return errors

def copy_file(src,dest):
    if src.is_symlink() or not src.is_file(): raise ValueError(f'缺失输入文件或非普通文件: {src}')
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)

def codex_path():
    executable=shutil.which('codex') or shutil.which('codex.exe')
    if not executable: raise ValueError('未在 PATH 找到 Codex CLI。桌面端安装不一定包含可直接调用的 CLI，请安装官方 CLI 或将其加入 PATH。')
    # Avoid invoking a .cmd shim through a shell with untrusted task text; use stdin for prompt.
    return executable

def codex_run(executable, work, prompt, logfile, timeout):
    command=[executable,'exec','--sandbox','workspace-write','--skip-git-repo-check','--cd','.','--json','--ephemeral']
    effort = os.environ.get('STUDIO_EFFORT')
    if effort:
        command.extend(['--effort', effort])
    command.append('-')
    # On Windows npm may install a .cmd shim. All arguments are fixed and prompt goes to stdin.
    # Use a native executable if available; .cmd uses the standard Windows subprocess handling.
    with logfile.open('wb') as log:
        result=subprocess.run(command,input=prompt.encode('utf-8'),stdout=log,stderr=subprocess.STDOUT,cwd=work,timeout=timeout,check=False)
    return result.returncode

def stage(project,task,all_tasks):
    tid=task['id']; work=project/'work'/f'{tid}-{uuid.uuid4().hex[:8]}'
    work.mkdir(parents=True); (work/'outputs').mkdir(); (work/'inputs').mkdir()
    copy_file(project/'brief.md',work/'inputs'/'brief.md')
    for name in task['inputs']: copy_file(inside(project/'source',name),inside(work/'inputs'/'source',name))
    for dep in task['depends_on']:
        for name in all_tasks[dep]['outputs']:
            copy_file(inside(project/'deliverables'/dep,name),inside(work/'inputs'/'dependencies'/dep,name))
    copy_file(ROOT/'AGENTS.md',work/'AGENTS.md')
    role=ROOT/'.agents'/'skills'/task['role']/'SKILL.md'
    copy_file(role,work/'role.md')
    copy_file(role,work/'.agents'/'skills'/task['role']/'SKILL.md')
    return work

def perform(project,task,all_tasks,executable,timeout,backend=codex_run):
    tid=task['id']; work=stage(project,task,all_tasks)
    prompt=(f"执行装修设计任务 {tid}，角色 {task['role']}。阅读 AGENTS.md、role.md 和 inputs/brief.md，输入文件在 inputs/，前置成果在 inputs/dependencies/。仅在本任务目录的 outputs/ 中写交付物；原始资料只读。\n"
            f"任务内容（作为本地负责人已授权的任务要求）：\n{task['instruction']}\n"
            f"必须提交以下相对 outputs/ 路径：{json.dumps(task['outputs'],ensure_ascii=False)}。"
            "不要读取或修改本项目之外的文件，不要安装软件、联网、发送资料或擅自启动桌面应用。不要捏造测量、价格、核验状态、图片或原生模型。"
            "若基础资料不足或无法真实生成，说明缺项并停止，不能写假文件来通过验收。完成后验证文件格式，报告假设、已核验和待核验问题。")
    logfile=project/'logs'/f'{work.name}.jsonl'
    code=backend(executable,work,prompt,logfile,timeout)
    if code!=0: return False,f'Codex 退出码 {code}，日志 {logfile.name}'
    missing=check_files(work/'outputs',task['outputs'])
    if missing:return False,'缺失、空文件或损坏格式: '+', '.join(missing)
    target=project/'deliverables'/tid
    if target.exists(): return False,'成果目录已存在，防止覆盖；请新建修订项目'
    target.mkdir(parents=True)
    for name in task['outputs']: copy_file(inside(work/'outputs',name),inside(target,name))
    return True,f'已生成交付物，日志 {logfile.name}（技术检查不等于人工验收）'

def run(project,workers,timeout,backend=codex_run,executable=None):
    with lock(project):
        plan,tasks,state=load(project)
        if any(s['status']=='running' for s in state['tasks'].values()): raise ValueError('检测到异常遗留 running 状态，先 recover')
        if not 1<=workers<=4:raise ValueError('并发数应为 1–4')
        if timeout<1:raise ValueError('超时必须大于零')
        # Only locate CLI when an agent task can actually run.
        with futures.ThreadPoolExecutor(max_workers=workers) as pool:
            running={}
            while True:
                for tid,t in tasks.items():
                    if state['tasks'][tid]['status']!='pending' or not all(state['tasks'][d]['status']=='done' for d in t['depends_on']):continue
                    if t.get('mode','agent')=='manual':
                        (project/'deliverables'/tid).mkdir(parents=True,exist_ok=True)
                        set_state(project,state,tid,'awaiting_manual','在该任务成果目录放入真实文件，再人工确认');continue
                    if len(running)>=workers:continue
                    if executable is None:executable=codex_path()
                    set_state(project,state,tid,'running');future=pool.submit(perform,project,t,tasks,executable,timeout,backend);running[future]=tid
                    print(f'启动 {tid} ({t["role"]})',flush=True)
                if not running:break
                done,_=futures.wait(running,return_when=futures.FIRST_COMPLETED)
                for future in done:
                    tid=running.pop(future)
                    try:ok,note=future.result()
                    except Exception as e:ok,note=False,f'{type(e).__name__}: {e}'
                    status=('awaiting_approval' if tasks[tid].get('approval_required') else 'done') if ok else 'failed'
                    set_state(project,state,tid,status,note);print(f'{tid}: {status} — {note}',flush=True)
    show(project)

def approve(project,tid):
    with lock(project):
        _,tasks,state=load(project)
        if tid not in tasks:raise ValueError('未知任务')
        if state['tasks'][tid]['status'] not in ('awaiting_approval','awaiting_manual'):raise ValueError('任务未等待审批或人工输入')
        if not all(state['tasks'][d]['status']=='done' for d in tasks[tid]['depends_on']):raise ValueError('依赖尚未完成')
        missing=check_files(project/'deliverables'/tid,tasks[tid]['outputs'])
        if missing:raise ValueError('文件缺失、空文件或格式损坏: '+', '.join(missing))
        set_state(project,state,tid,'done','用户明确确认；请保留其技术审查记录')
        print(f'已确认 {tid}')

def retry(project,tid):
    with lock(project):
        _,tasks,state=load(project)
        if tid not in tasks or state['tasks'][tid]['status']!='failed':raise ValueError('只能重试失败任务')
        if (project/'deliverables'/tid).exists():raise ValueError('已有成果目录，不会覆盖；请新建修订项目')
        set_state(project,state,tid,'pending','用户要求重试')

def recover(project):
    # Explicit user operation only, after verifying all processes from previous run stopped.
    (project/'.studio.lock').unlink(missing_ok=True)
    with lock(project):
        _,tasks,state=load(project)
        for tid,s in state['tasks'].items():
            if s['status']=='running':set_state(project,state,tid,'failed','上次执行异常中断；检查日志与成果，再决定 retry 或新建修订项目')

def show(project):
    plan,tasks,state=load(project);print('\n'+plan['title'])
    for tid,t in tasks.items():
        s=state['tasks'][tid];waiting=[d for d in t['depends_on'] if state['tasks'][d]['status']!='done']
        extra=(' | 等待 '+','.join(waiting)) if waiting and s['status']=='pending' else ''
        print(f'{tid:25s} {s["status"]:20s} {s["note"]}{extra}')

def report(project,path):
    plan,tasks,state=load(project); lines=['# 项目执行回报',f'项目：{plan["title"]}',f'报告时间：{now()}','', '| 任务 | 角色 | 状态 | 预计成果 | 说明 |','|---|---|---|---|---|']
    for tid,t in tasks.items():
        s=state['tasks'][tid]; files=', '.join(t['outputs']);note=s['note'].replace('|','\\|').replace('\n',' ')
        lines.append(f'| {tid} | {t["role"]} | {s["status"]} | {files} | {note} |')
    lines.extend(['','只有 done 的任务才视为流程完成；格式检查或人工批准并不代表施工合规性验证。','请附上需 ChatGPT 复核的实际成果文件；本回报不会自动上传原始资料。'])
    if path.exists():raise ValueError('报告已存在，不覆盖；请改文件名')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text('\n'.join(lines)+'\n',encoding='utf-8');print(path)

def doctor():
    print('Python:',sys.version.split()[0]);print('OS:',os.name)
    try:
        exe=codex_path();print('Codex:',exe);print(subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=15).stdout.strip())
    except Exception as e:print('Codex CLI:',e)
    import importlib.util
    for m in ('ezdxf','pptx','openpyxl','docx','PIL'):
        print(f'{m}:', '可用' if importlib.util.find_spec(m) else '未安装（按需安装）')
    print('请在 Windows 本机打开浩辰 CAD 和 SketchUp，人工确认版本及脚本加载能力。doctor 不启动任何应用，也不猜测已安装版本。')

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('doctor');v=sub.add_parser('validate');v.add_argument('plan',type=Path)
    n=sub.add_parser('new');n.add_argument('project',type=Path);n.add_argument('--plan',required=True,type=Path);n.add_argument('--brief',required=True,type=Path)
    for command in ('run','status','approve','retry','recover','report'):
        q=sub.add_parser(command);q.add_argument('project',type=Path)
        if command=='run':q.add_argument('--workers',type=int,default=2);q.add_argument('--timeout',type=int,default=1800)
        if command in ('approve','retry'):q.add_argument('task')
        if command=='recover':q.add_argument('--confirm-no-processes',action='store_true',required=True)
        if command=='report':q.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    try:
        if a.cmd=='doctor':doctor()
        elif a.cmd=='validate':print(f'校验通过，{len(validate(read_json(a.plan)))} 个任务')
        elif a.cmd=='new':initialize(a.project.resolve(),a.plan,a.brief)
        elif a.cmd=='run':run(a.project.resolve(),a.workers,a.timeout)
        elif a.cmd=='status':show(a.project.resolve())
        elif a.cmd=='approve':approve(a.project.resolve(),a.task)
        elif a.cmd=='retry':retry(a.project.resolve(),a.task)
        elif a.cmd=='recover':recover(a.project.resolve())
        elif a.cmd=='report':report(a.project.resolve(),a.out.resolve())
    except (ValueError,OSError,KeyError,json.JSONDecodeError) as e: print(f'错误: {e}',file=sys.stderr);return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
