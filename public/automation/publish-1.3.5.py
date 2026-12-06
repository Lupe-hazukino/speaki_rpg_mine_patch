"""Publish the verified ZIPs, verify the public downloads, then switch both Windows channels."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.request import urlopen
from github import GitHub, REPO

api=GitHub()
head=os.environ['GITHUB_SHA']
staging=Path(sys.argv[1])
sha=lambda data:hashlib.sha256(data).hexdigest()
load=lambda path:json.loads(path.read_text('utf-8'))
expected_head=lambda:api.request('GET','/git/ref/heads/main')['object']['sha']
assert expected_head()==head
for attempt in range(45):
    runs=api.request('GET',f'/actions/runs?head_sha={head}&per_page=50')['workflow_runs']
    run=next((r for r in runs if r['path']=='.github/workflows/update-mod.yml' and r['event']=='push'),None)
    if run and run['status']=='completed':
        assert run['conclusion']=='success'
        jobs=api.request('GET',f"/actions/runs/{run['id']}/jobs")['jobs']
        steps=next(j['steps'] for j in jobs if j['name']=='check')
        assert any(s['name']=='Validate native bindings and MOD behavior' and s['conclusion']=='success' for s in steps)
        break
    time.sleep(8)
else:
    raise RuntimeError('Compatibility workflow did not finish')
assert expected_head()==head
desktop_path=staging/'pc/channel/desktop.json'
stable_path=staging/'pc/channel/stable.json'
desktop,stable=load(desktop_path),load(stable_path)
chrome=load(Path('public/automation/release-state.json'))
assert chrome['sha256']=='2cba7b21d4977fbf5c27df4f52d909fa571e745ed671fb63ee76a807f7fc7777'
assert desktop['sha256']=='cdbfcb1db5d8a57daeec759e97de16ad1600e6dc68d1b938f3d74dff3d15809c'
assert stable['desktopRevision']==desktop['revision']==9
runtime=Path('pc/releases/1.3.5-Plus.mjs').read_bytes()
assert (len(runtime),sha(runtime))==(stable['bytes'],stable['sha256'])
stable['url']=stable['url'].replace('RUNTIME_COMMIT',head)
first_line='2026/12/06のアップデートに対応'
chrome_body=first_line+'\nこちらは、Chrome版です。\n1.3.1以前の場合、再ダウンロードを行うと対応できます。\n\n以前少し案内しましたが、鉱山に変更がなく、パッチに大きな変更がない場合、再ダウンロード無しでも、拡張機能の再読み込みで適用できます。。。'
plus_body=first_line+'\nこちらは、SpeakiMod+対応版です。\n既に1.3.2-Plus以降の方は再ダウンロードは不必要です。(自動更新)'

def publish(version,title,body,path,record):
    payload=path.read_bytes()
    digest=sha(payload)
    assert (len(payload),digest)==(record['bytes'],record['sha256'])
    release=api.request('GET','/releases/tags/v'+version)
    if not release:
        release=api.request('POST','/releases',dict(tag_name='v'+version,target_commitish=head,name=title,body=body,draft=True,prerelease=False,generate_release_notes=False))
    assert release['name']==title and release['body'].replace('\r\n','\n')==body
    asset=next((item for item in release['assets'] if item['name']==path.name),None)
    if not asset:
        assert release['draft']
        asset=api.request('POST',release['upload_url'].split('{')[0]+'?name='+path.name,payload,binary=True)
    assert asset['size']==len(payload) and asset['digest']=='sha256:'+digest
    if release['draft']:
        release=api.request('PATCH','/releases/'+str(release['id']),dict(draft=False,prerelease=False,make_latest='false' if version.endswith('-Plus') else 'true'))
    assert not release['draft']
    url=f'https://github.com/{REPO}/releases/download/v{version}/{path.name}'
    # A draft asset URL can retain its temporary tag even after publication.
    for attempt in range(8):
        try:
            with urlopen(url,timeout=45) as response:
                downloaded=response.read(len(payload)+1)
            assert (len(downloaded),sha(downloaded))==(len(payload),digest)
            print(url, len(payload), digest)
            return
        except OSError:
            if attempt==7: raise
            time.sleep(5)

publish('1.3.5','Speaki_rpg_mine_patch 1.3.5',chrome_body,Path('releases')/chrome['asset'],chrome)
publish('1.3.5-Plus','スピキクラフトMOD 1.3.5-Plus',plus_body,staging/desktop['url'].split('/')[-1],desktop)
with urlopen(stable['url'],timeout=45) as response:
    assert response.read(len(runtime)+1)==runtime
assert expected_head()==head
tree=api.request('GET','/git/commits/'+head)['tree']['sha']
entries=[dict(path='pc/channel/'+name+'.json',mode='100644',type='blob',content=json.dumps(value,ensure_ascii=False,indent=2)+'\n')
         for name,value in [('desktop',desktop),('stable',stable)]]
tree=api.request('POST','/git/trees',dict(base_tree=tree,tree=entries))['sha']
commit=api.request('POST','/git/commits',dict(message='Activate verified Windows Plus 1.3.5 update',tree=tree,parents=[head]))['sha']
api.request('PATCH','/git/refs/heads/main',dict(sha=commit,force=False))
for name,value in [('desktop',desktop),('stable',stable)]:
    raw=api.request('GET',f'/contents/pc/channel/{name}.json?ref={commit}')
    assert json.loads(base64.b64decode(raw['content']))==value
print('Verified both update channels at '+commit)



