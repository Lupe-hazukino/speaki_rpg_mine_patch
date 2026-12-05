"""Publish the exact archives verified in the Windows test environment."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import Struct
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile
import json
import os

REPO = "Lupe-hazukino/speaki_rpg_mine_patch"
COMMIT = "18f5e4a542976f1e80b7ea93c26507966a1706d4"
API = "https://api.github.com/repos/" + REPO
DOWNLOAD = "https://github.com/" + REPO + "/releases/download/"
CHROME = ("v1.3.4", "Speaki_rpg_mine_patch-1.3.4.zip", 90677,
          "05a81412baedc95cfc8314fe3cbc085c4ce5fdd75c31d74215fbd70f09b4ce2a")
PLUS = ("v1.3.4-Plus", "SpeakiCraft-Plus-1.3.4-Plus-Windows-patch.zip", 4053241,
        "1da7b1d490632a595188bc583c1d99b6124affecc3a13d8a0ae4260e2e2bb04e")

def get_public(url):
    with urlopen(Request(url, headers={"User-Agent": "SpeakiCraft-release"}), timeout=45) as response:
        return response.read(6_000_000)

def api(method, url, value=None):
    assert urlsplit(url).hostname in {"api.github.com", "uploads.github.com"}
    binary = isinstance(value, bytes)
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
               "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "Content-Type": "application/zip" if binary else "application/json",
               "User-Agent": "SpeakiCraft-release"}
    data = value if binary else None if value is None else json.dumps(value).encode()
    with urlopen(Request(url, data=data, headers=headers, method=method), timeout=75) as response:
        return json.load(response)

def make_plus():
    previous = get_public(DOWNLOAD + "v1.3.3-Plus/SpeakiCraft-Plus-1.3.3-Plus-Windows-patch.zip")
    assert len(previous) == 4052578
    assert sha256(previous).hexdigest() == "68d8d4868738c31743a6ff66013c830565e573863649800b8c10def3f912fb61"
    delta = Path("release-delivery/plus-1.3.4.delivery").read_bytes()
    assert sha256(delta).hexdigest() == "38057c7ee943d5863bb262b20c0c983857d663a031e2950d04cadfd2ea4dfd4a"
    header = Struct("<BII")
    position = 0
    result = bytearray()
    while position < len(delta):
        kind, offset, size = header.unpack_from(delta, position)
        position += header.size
        if kind == 0:
            result.extend(delta[position:position + size])
            position += size
        else:
            assert kind == 1 and offset + size <= len(previous)
            result.extend(previous[offset:offset + size])
        assert len(result) <= PLUS[2]
    assert position == len(delta)
    return bytes(result)

def verify(item, payload):
    _, _, size, digest = item
    assert len(payload) == size and sha256(payload).hexdigest() == digest
    with ZipFile(BytesIO(payload)) as archive:
        assert archive.testzip() is None
        if item == CHROME:
            manifest = json.loads(archive.read("Speaki_rpg_mine_patch/manifest.json"))
            assert manifest["version"] == "1.3.4"
        else:
            package = json.loads(archive.read("bundle/build.json"))
            assert package["version"] == "1.3.4-Plus"
            assert package["runtimeSHA256"] == "721279f0454ac09fb0138dd6a29f4b0c723d6049cd43dea77f4e585ea785f1dd"
            assert json.loads(archive.read("pc/desktop.json"))["revision"] == 8

def stage(item, payload):
    tag, name, size, digest = item
    try:
        release = api("GET", API + "/releases/tags/" + tag)
    except HTTPError as error:
        if error.code != 404:
            raise
        release = next((entry for entry in api("GET", API + "/releases?per_page=100")
                        if entry["tag_name"] == tag), None)
    if release is None:
        release = api("POST", API + "/releases",
                      {"tag_name": tag, "target_commitish": COMMIT,
                       "name": "1.3.4-Plus" if item == PLUS else "Speaki_rpg_mine_patch 1.3.4",
                       "body": "", "draft": True, "prerelease": False, "generate_release_notes": False})
    asset = next((entry for entry in release["assets"] if entry["name"] == name), None)
    if asset is None:
        assert release["draft"], "Published release lacks the expected asset"
        asset = api("POST", release["upload_url"].split("{", 1)[0] + "?name=" + quote(name), payload)
    assert asset["state"] == "uploaded" and asset["size"] == size and asset["digest"] == "sha256:" + digest
    return release

if __name__ == "__main__":
    assert api("GET", API + "/branches/main")["commit"]["sha"] == COMMIT
    packages = [(CHROME, Path("releases", CHROME[1]).read_bytes()), (PLUS, make_plus())]
    for item, payload in packages:
        verify(item, payload)
    staged = [(item, stage(item, payload)) for item, payload in packages]
    for item, release in staged:
        if release["draft"]:
            api("PATCH", release["url"], {"draft": False})
        tag, name, size, digest = item
        assert api("GET", API + "/git/ref/tags/" + tag)["object"]["sha"] == COMMIT
        verify(item, get_public(DOWNLOAD + tag + "/" + name))
        print(f"{tag} published and downloaded: {size} bytes, SHA-256 {digest}", flush=True)
