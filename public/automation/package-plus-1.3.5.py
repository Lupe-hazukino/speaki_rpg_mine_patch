from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZIP_STORED
import json,hashlib,re,sys
root=Path(__file__).resolve().parent
old_dir=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'dec05-maintenance/heartbeat-20261205'
source=Path(sys.argv[2]) if len(sys.argv)>2 else root/'candidate'
runtime_file=Path(sys.argv[3]) if len(sys.argv)>3 else root/'runtime.mjs'
dest=Path(sys.argv[4]) if len(sys.argv)>4 else root/'packages'
dest.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
encoded=lambda x:(json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
previous=old_dir/'SpeakiCraft-Plus-1.3.4-Plus-Windows-patch.zip'
assert sha(previous.read_bytes())=='1da7b1d490632a595188bc583c1d99b6124affecc3a13d8a0ae4260e2e2bb04e'
with ZipFile(previous) as original:
    items={n:original.read(n) for n in original.namelist()}
original_runtime=old_dir/'stable.mjs'
bootstrap=items['bundle/bootstrap.js'].decode()
def change(expr, text, value):
    changed,count=re.subn(expr,lambda _:value,text,flags=re.M)
    assert count==1,expr
    return changed
def embed(blob):
    return json.dumps(blob.decode(),ensure_ascii=False)
current=re.search(r'^const MINING_BUNDLED_RUNTIME=(.*);\r?$',bootstrap,re.M)[1]
assert sha(json.loads(current).encode())==sha(original_runtime.read_bytes())=='721279f0454ac09fb0138dd6a29f4b0c723d6049cd43dea77f4e585ea785f1dd'
runtime=runtime_file.read_bytes()
assert b"runtimeVersion = '1.3.5-Plus'" in runtime and b'04acfec3940e4771e7b18bec621e8ea18713e66b5c8cd680fc525a0bc47ab6c6' in runtime
bootstrap=change(r'^const MINING_BUNDLED_RUNTIME=.*;\r?$',
                 bootstrap,'const MINING_BUNDLED_RUNTIME='+embed(runtime)+';')
bootstrap=change(r'^const MINING_DESKTOP_REVISION=8;\r?$',bootstrap,'const MINING_DESKTOP_REVISION=9;')
items['bundle/bootstrap.js']=bootstrap.encode()
state=json.loads(items['bundle/build.json'])
state.update(version='1.3.5-Plus',runtimeBytes=len(runtime),runtimeSHA256=sha(runtime),
             sharedLoaderSHA256=sha((source/'public/extension/client/loader.mjs').read_bytes()))
state['sources']['public/extension/main.js']=sha((source/'public/extension/main.js').read_bytes())
items['bundle/build.json']=encoded(state)
desktop=json.loads(items['pc/desktop.json'])
assert desktop['revision']==8
desktop['revision']=9
items['pc/desktop.json']=encoded(desktop)
# Some Windows scanners briefly hold handles to a freshly copied executable.
# Preserve the atomic rename and the old active build while the handle clears.
patch_app=items['pc/patch_app.py'].decode()
rename='        else:\n            os.rename(staging, destination)'
retry='''        else:
            for attempt in range(8):
                try:
                    os.rename(staging, destination)
                    break
                except PermissionError:
                    if attempt == 7 or destination.exists():
                        raise
                    time.sleep(0.2 * (attempt + 1))'''
assert patch_app.count(rename)==1 and 'import time\n' not in patch_app
items['pc/patch_app.py']=patch_app.replace(rename,retry).replace('import os\n','import os\nimport time\n',1).encode()
assert b'import time\n' in items['pc/patch_app.py']

for name in ('README.txt','pc/README.txt'):
    items[name]=items[name].replace(b'1.3.4-Plus',b'1.3.5-Plus')
plus=dest/'SpeakiCraft-Plus-1.3.5-Plus-Windows-patch.zip'
with ZipFile(plus,'w',ZIP_STORED) as out:
    for name,data in items.items():
        info=__import__('zipfile').ZipInfo(name,(2026,12,6,0,0,0))
        info.create_system=0
        out.writestr(info,data)
desktop_record=dict(schema=1,revision=9,bytes=plus.stat().st_size,sha256=sha(plus.read_bytes()),
                    url='https://github.com/Lupe-hazukino/speaki_rpg_mine_patch/releases/download/v1.3.5-Plus/'+plus.name)
channel=dest/'pc/channel'
channel.mkdir(parents=True,exist_ok=True)
(channel/'desktop.json').write_bytes(encoded(desktop_record))
stable=dict(schema=1,protocol=1,desktopRevision=9,version=state['version'],
            url='https://raw.githubusercontent.com/Lupe-hazukino/speaki_rpg_mine_patch/RUNTIME_COMMIT/pc/releases/1.3.5-Plus.mjs',
            sha256=state['runtimeSHA256'],bytes=state['runtimeBytes'])
(channel/'stable.json').write_bytes(encoded(stable))
assert ZipFile(plus).testzip() is None
if len(sys.argv)==1:
    chrome=dest/'Speaki_rpg_mine_patch-1.3.5.zip'
    prefix='Speaki_rpg_mine_patch/'
    with ZipFile(old_dir/'Speaki_rpg_mine_patch-1.3.4.zip') as old, ZipFile(chrome,'w',ZIP_DEFLATED) as out:
        assert len(old.namelist())==22
        for n in old.namelist():
            assert n.startswith(prefix)
            out.writestr(__import__('zipfile').ZipInfo(n,(2026,12,6,0,0,0)),(source/'public/extension'/n.removeprefix(prefix)).read_bytes(),compress_type=ZIP_DEFLATED)
    assert ZipFile(chrome).testzip() is None
    chrome_state=dict(version='1.3.5',asset=chrome.name,sha256=sha(chrome.read_bytes()),bytes=chrome.stat().st_size)
    (source/'public/automation/release-state.json').write_bytes(encoded(chrome_state))
    print(chrome_state)
print(desktop_record)

