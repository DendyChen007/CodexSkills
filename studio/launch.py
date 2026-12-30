import os
from pathlib import Path
import runpy
import shutil
import sys
import urllib.request
import urllib.parse

root = Path(__file__).resolve().parent
packages = root / '.packages'
sys.path.insert(0, str(packages))
os.environ['PYTHONPATH'] = str(packages)
os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ['PATH']
if not shutil.which('codex.exe'):
    folder = Path.home() / 'AppData/Local/OpenAI/Codex/bin'
    cli = max(folder.glob('*/codex.exe'), key=lambda p:p.stat().st_mtime)
    os.environ['PATH'] = str(cli.parent) + os.pathsep + os.environ['PATH']
if sys.argv[1:2] == ['run'] and not any(os.environ.get(k) for k in ('HTTPS_PROXY','ALL_PROXY','HTTP_PROXY')):
    proxy = urllib.request.getproxies().get('https','')
    addr = urllib.parse.urlsplit(proxy)
    if (addr.scheme == 'http' and addr.hostname in ('127.0.0.1','localhost','::1')
            and addr.port and not addr.username and not addr.password and not addr.query and not addr.fragment and addr.path in ('','/')):
        os.environ.update(HTTPS_PROXY=proxy, HTTP_PROXY=proxy, ALL_PROXY=proxy)
        os.environ.setdefault('NO_PROXY','localhost,127.0.0.1,::1')
runpy.run_path(str(root/'studio.py'),run_name='__main__')
