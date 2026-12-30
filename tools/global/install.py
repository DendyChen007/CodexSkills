"""Install four user-scope Codex skills. No third-party code is executed."""
import json, re, os, sys, time, tempfile, urllib.request, shutil, traceback
from pathlib import Path, PurePosixPath
V='vercel-labs/skills'
M='mattpocock/skills'
sources={'grilling':(M,'skills/productivity/grilling'),'grill-me':(M,'skills/productivity/grill-me'),'tdd':(M,'skills/engineering/tdd'),'find-skills':(V,'skills/find-skills')}
desc={'grill-me':'仅在用户明确要求深度追问、需求访谈或方案评审时使用。','grilling':'仅用于用户明确发起的深度访谈或方案评审。','tdd':'Use only for software implementation, test development or bug fixes using test-driven development. 不用于装修方案、设计图或文档制作。','find-skills':'Discover skills when asked to find or install one. Only search and report candidates until the user approves a specific installation.'}
rules={'find-skills':'Search and report only. Before any installation, upgrade, removal or package execution, explain the source, dependencies and risks and obtain explicit permission for that action. Never transmit client files, names or private paths to search services. If the CLI is missing, use public repository search.','tdd':'Only apply to writing code, tests, or fixing software bugs. Respect project conventions and never change client design files.','grilling':'Only use for an explicit interview request. Answer in the user’s language. Do not delegate or use external tools without authorization. Respect the user’s stopping point.','grill-me':'For Codex, read the sibling file ../grilling/SKILL.md relative to this skill directory and follow its interview instructions in the current chat. Do not call an unavailable Skill tool. Only start when explicitly requested.'}
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Codex-User-Skills-Setup/1.0'})
    with urllib.request.urlopen(req,timeout=25) as r:
        b=r.read(12000001)
        if len(b)>12000000: raise ValueError('Response too large')
        return b
def tree(repo):
    ref='558baad362af1352fb24c7998d758ba15ed8d581' if repo==M else 'main'
    data=json.loads(get('https://api.github.com/repos/'+repo+'/commits/'+ref))
    sha=data['sha']
    if not re.fullmatch('[a-f0-9]{40}',sha):raise ValueError('Invalid commit')
    data=json.loads(get('https://api.github.com/repos/'+repo+'/git/trees/'+data['commit']['tree']['sha']+'?recursive=1'))
    if data.get('truncated'):raise ValueError('Incomplete directory list')
    return sha,data['tree']
def fetch(repo,sha,entries,directory,name):
    files={}
    for entry in entries:
        path=entry['path']
        if not path.startswith(directory+'/') or entry['type']=='tree':continue
        rel=path[len(directory)+1:]
        if rel=='agents/openai.yaml':continue
        if entry.get('mode')!='100644' or not re.fullmatch(r'[a-zA-Z0-9._/-]+',rel) or any(x in ('','.','..') or x.endswith('.') for x in rel.split('/')) or not rel.endswith('.md'):
            raise ValueError('Unexpected upstream file; review manually: '+rel)
        if len(files)>=40 or entry.get('size',0)>500000:raise ValueError('Unexpected size')
        raw=get('https://raw.githubusercontent.com/'+repo+'/'+sha+'/'+path)
        if len(raw)!=entry['size']:raise ValueError('Incomplete download')
        files[rel]=raw.decode('utf-8-sig').replace('\r\n','\n')
    original=files['SKILL.md']
    if not original.startswith('---\n') or '\n---\n' not in original:raise ValueError('Missing frontmatter')
    front,body=original[4:].split('\n---\n',1)
    if not re.search('(?m)^name: *'+re.escape(name)+' *$',front):raise ValueError('Unexpected skill name')
    if name=='grill-me':body=''
    files['SKILL.md']='---\nname: '+name+'\ndescription: '+json.dumps(desc[name],ensure_ascii=False)+'\n---\n\n# Codex usage policy\n'+rules[name]+'\n\n'+body
    files['agents/openai.yaml']='policy:\n  allow_implicit_invocation: '+('false' if name in ('grill-me','grilling') else 'true')+'\n'
    return files
def install(home,log):
    root=home/'.agents'/'skills'
    root.mkdir(parents=True,exist_ok=True)
    codex=Path(os.environ.get('CODEX_HOME',home/'.codex'))
    existing={}
    for loc in (root,codex/'skills',codex/'skills'/'remote-skills'):
        for p in loc.glob('*/SKILL.md'):
            s=p.read_text(encoding='utf-8-sig',errors='replace')[:3000]
            m=re.search(r"(?m)^name:\s*([a-zA-Z0-9_-]+)\s*$",s)
            if m:existing[m[1]]=p
    cache={};fail=0;ready=False
    for name,(repo,directory) in sources.items():
        dest=root/name
        try:
            if name in existing or os.path.lexists(dest):
                log('保留同名目录或技能，未改配置',name,existing.get(name,dest))
                if name=='grilling':ready=(dest/'SKILL.md').is_file() and existing.get(name)==dest/'SKILL.md'
                continue
            if name=='grill-me' and not ready:raise RuntimeError('先核对同级 grilling 依赖')
            if repo not in cache:cache[repo]=tree(repo)
            sha,entries=cache[repo]
            files=fetch(repo,sha,entries,directory,name)
            with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
                d=Path(tmp)/name
                for rel,content in files.items():
                    p=d/rel;p.parent.mkdir(exist_ok=True,parents=True);p.write_text(content,encoding='utf-8')
                    if p.read_text(encoding='utf-8')!=content:raise ValueError('Readback failed')
                if os.path.lexists(dest):raise FileExistsError(dest)
                d.rename(dest)
            if name=='grilling':ready=True
            log('已写入并回读',name,dest,repo,sha,'手动调用' if name.startswith('grill') else '按任务匹配')
        except Exception as e:
            fail+=1;log('未安装',name,str(e))
    return fail
if __name__=='__main__':
    if sys.platform!='win32':raise SystemExit('Windows only')
    report=Path(__file__).resolve().parent/('安装报告-'+time.strftime('%Y%m%d-%H%M%S')+'.txt')
    with report.open('x',encoding='utf-8-sig') as f:
        def log(*args):
            print(*args,flush=True);print(*args,file=f,flush=True)
        log('Codex 用户级安装检查。只验证文件，未验证实际对话调用。')
        log('npx 检测',shutil.which('npx') or '未找到，find-skills 可使用网页检索')
        try:failed=install(Path.home(),log)
        except Exception as e:log('安装中断',e);failed=1
        log('结束。失败或保留的项目请查看上方记录。报告',report)
    sys.exit(int(bool(failed)))
