"""Publish the validated Chrome ZIP as a standalone release."""
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.request import urlopen
from zipfile import ZipFile

from github import GitHub, REPO


def verify_bytes(data, record):
    assert len(data) == record['bytes']
    assert hashlib.sha256(data).hexdigest() == record['sha256']


def wait_for_validation(api, head):
    for _ in range(55):
        runs = api.request('GET', f'/actions/runs?head_sha={head}&per_page=50')['workflow_runs']
        monitor = next((run for run in runs if run['path'] == '.github/workflows/update-mod.yml'
                        and run['event'] == 'push'), None)
        if monitor and monitor['status'] == 'completed':
            assert monitor['conclusion'] == 'success'
            jobs = api.request('GET', f"/actions/runs/{monitor['id']}/jobs")['jobs']
            steps = next(job['steps'] for job in jobs if job['name'] == 'check')
            assert any(step['name'] == 'Validate native bindings and MOD behavior'
                       and step['conclusion'] == 'success' for step in steps)
            return
        time.sleep(8)
    raise RuntimeError('Chrome compatibility validation did not finish')


def main():
    api = GitHub()
    head = os.environ['GITHUB_SHA']
    main_head = lambda: api.request('GET', '/git/ref/heads/main')['object']['sha']
    assert main_head() == head
    wait_for_validation(api, head)

    record = json.loads(Path('public/automation/release-state.json').read_text('utf8'))
    version = record['version']
    assert version == '1.3.7'
    assert record['asset'] == f'Speaki_rpg_mine_patch-{version}.zip'
    assert record['sha256'] == '66e1c7a391cef0acb9deec782e09db7fde071efeedea9d6ce0a41afb8f3cb449'
    path = Path('releases') / record['asset']
    payload = path.read_bytes()
    verify_bytes(payload, record)
    extension = Path('public/extension')
    with ZipFile(path) as archive:
        expected = {f'Speaki_rpg_mine_patch/{file.relative_to(extension).as_posix()}': file
                    for file in extension.rglob('*') if file.is_file()}
        assert sorted(archive.namelist()) == sorted(expected)
        assert all(archive.read(name) == file.read_bytes() for name, file in expected.items())
    assert json.loads((extension / 'manifest.json').read_text('utf8'))['version'] == version

    tag = f'v{version}'
    title = f'Speaki_rpg_mine_patch {version}'
    releases = api.request('GET', '/releases?per_page=100')
    previous = next(release for release in releases if not release['draft'] and not release['prerelease']
                    and release['tag_name'] != tag and release['name'].startswith('Speaki_rpg_mine_patch ')
                    and any(asset['name'] == f"Speaki_rpg_mine_patch-{release['tag_name'].removeprefix('v')}.zip"
                            for asset in release['assets']))
    previous_version = previous['tag_name'].removeprefix('v')
    assert previous_version == '1.3.6'
    body = '\n'.join(('2026/12/12のアップデートに対応', 'こちらは、Chrome版です。',
                      f'{previous_version}以前の場合、再ダウンロードを行うと対応できます。'))
    assert main_head() == head
    release = next((release for release in releases if release['tag_name'] == tag), None)
    if release is None:
        release = api.request('POST', '/releases', dict(tag_name=tag, target_commitish=head, name=title,
                              body=body, draft=True, prerelease=False, generate_release_notes=False))
    assert release['name'] == title and release['body'].replace('\r\n', '\n') == body
    assert not release['prerelease']
    asset = next((asset for asset in release['assets'] if asset['name'] == path.name), None)
    if asset is None:
        assert release['draft']
        url = release['upload_url'].split('{')[0] + '?name=' + path.name
        asset = api.request('POST', url, payload, binary=True)
    assert (asset['size'], asset['digest']) == (record['bytes'], 'sha256:' + record['sha256'])
    assert main_head() == head
    if release['draft']:
        release = api.request('PATCH', f"/releases/{release['id']}", dict(draft=False, make_latest='true'))
    assert not release['draft']

    download = f'https://github.com/{REPO}/releases/download/{tag}/{path.name}'
    for attempt in range(8):
        try:
            with urlopen(download, timeout=45) as response:
                verify_bytes(response.read(record['bytes'] + 1), record)
            print(download, record['bytes'], record['sha256'])
            return
        except OSError:
            if attempt == 7:
                raise
            time.sleep(5)


if __name__ == '__main__':
    main()
