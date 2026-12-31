"""Two transports for the same append-only Flow Studio workspace on Google Drive."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from uuid import uuid4

from flow_plan import require, sha256_file

FOLDER = "TikTok Shop - Flow Studio"
SCOPE = "https://www.googleapis.com/auth/drive.file"
NAME = re.compile(r"(?:state-[a-f0-9]{64}\.json|[a-f0-9]{64}\.mp4)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def document(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


class Desktop:
    """Only read and create Studio objects in the selected mounted directory."""
    def __init__(self, base):
        require(base and Path(base).is_absolute() and Path(base).is_dir(),
                "Chọn đường dẫn tuyệt đối tới thư mục Google Drive trên máy.")
        self.folder = Path(base).resolve() / FOLDER
        require(not self.folder.is_symlink() and self.folder.resolve().parent == Path(base).resolve(),
                "Thư mục đích không hợp lệ.")

    def listing(self):
        if not self.folder.exists():
            return {}
        return {p.name: p for p in self.folder.iterdir()
                if NAME.fullmatch(p.name) and p.is_file() and not p.is_symlink()}

    def get(self, key, dest):
        with key.open("rb") as inp:
            shutil.copyfileobj(inp, dest)

    def put(self, name, src):
        require(NAME.fullmatch(name), "Tên tệp không hợp lệ.")
        self.folder.mkdir(exist_ok=True)
        path = self.folder / name
        # Publish only complete data. Concurrent identical uploads have the same name.
        tmp = self.folder / f".{uuid4().hex}.part"
        with tmp.open("xb") as output:
            shutil.copyfileobj(src, output)
        try:
            if path.exists():
                require(sha256_file(path) == sha256_file(tmp), "Có xung đột tệp trên Drive.")
            else:
                tmp.rename(path)
        finally:
            tmp.unlink(missing_ok=True)


class Google:
    """Drive v3 files created by this application. No persisted OAuth access or refresh token."""
    def __init__(self, service):
        self.files = service.files()
        found = self.search("mimeType='application/vnd.google-apps.folder' and "
                            f"name='{FOLDER}' and 'root' in parents")
        require(len(found) < 2, "Có nhiều thư mục Flow Studio trùng tên trên Drive.")
        self.folder = found[0]["id"] if found else None

    @classmethod
    def login(cls, base):
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        client = Path(os.getenv("FLOW_DRIVE_CLIENT") or base / "drive-client.json")
        require(client.is_file(), "Cần cấu hình drive-client.json của OAuth Desktop hoặc dùng Drive trên máy.")
        flow = InstalledAppFlow.from_client_secrets_file(str(client), [SCOPE])
        auth = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=180,
                                     authorization_prompt_message="",
                                     success_message="Flow Studio: Da ket noi. Ban co the dong tab nay.")
        require(auth, "Chưa nhận được xác nhận từ Google.")
        return cls(build("drive", "v3", credentials=auth, cache_discovery=False))

    def search(self, query):
        items, token = [], None
        while True:
            page = self.files.list(q=f"trashed=false and {query}", spaces="drive",
                                   fields="nextPageToken,files(id,name)", pageSize=500,
                                   pageToken=token).execute()
            items.extend(page.get("files", []))
            token = page.get("nextPageToken")
            if not token:
                return items

    def listing(self):
        if not self.folder:
            return {}
        return {r["name"]: r["id"] for r in self.search(f"'{self.folder}' in parents")
                if NAME.fullmatch(r["name"])}

    def get(self, key, dest):
        from googleapiclient.http import MediaIoBaseDownload
        transfer = MediaIoBaseDownload(dest, self.files.get_media(fileId=key), chunksize=4*1024**2)
        done = False
        while not done:
            _, done = transfer.next_chunk(num_retries=2)

    def put(self, name, src):
        from googleapiclient.http import MediaIoBaseUpload
        require(NAME.fullmatch(name), "Tên tệp không hợp lệ.")
        if not self.folder:
            self.folder = self.files.create(body={"name": FOLDER, "parents": ["root"],
                                                  "mimeType": "application/vnd.google-apps.folder"},
                                            fields="id").execute()["id"]
        mime = "video/mp4" if name.endswith(".mp4") else "application/json"
        media = MediaIoBaseUpload(src, mimetype=mime, chunksize=4*1024**2, resumable=True)
        self.files.create(body={"name": name, "parents": [self.folder]},
                          media_body=media, fields="id").execute(num_retries=2)


def sync(store, remote, videos, *, preview=True, revision=None):
    """Reconcile per-record versions, including cancellations. Never replace or delete Drive files."""
    listing = remote.listing()
    records = store.read()
    # P-codes and their photos belong to this machine. Do not publish their dependent records.
    private = {k: r for k, r in records.items() if r["code"] in store.custom}
    current = {k: r for k, r in records.items() if k not in private}
    merged = dict(current)
    for name in sorted(listing):
        if not name.startswith("state-"):
            continue
        cache = store.root / "snapshots" / name
        if cache.is_file():
            contents = cache.read_bytes()
        else:
            buf = io.BytesIO()
            remote.get(listing[name], buf)
            contents = buf.getvalue()
        require(name == f"state-{digest(contents)}.json", "Dữ liệu đồng bộ không khớp, đã dừng.")
        obj = json.loads(contents)
        require(obj.get("version") == 1 and isinstance(obj.get("records"), dict), "Sai định dạng dữ liệu.")
        for key, row in obj["records"].items():
            store.validate(key, row)
            require(key not in private and row["code"] not in store.custom,
                    "Dữ liệu Drive trùng với dữ liệu sản phẩm riêng trên máy.")
            old = merged.get(key)
            if not old or old["modified"] < row["modified"]:
                merged[key] = row
            elif old["modified"] == row["modified"]:
                require(old == row, "Phát hiện hai bản chỉnh sửa cùng lúc. Cần kiểm tra thủ công.")
        if not cache.exists():
            cache.parent.mkdir(exist_ok=True)
            cache.write_bytes(contents)
    store.validate_calendar({**private, **merged})
    content = document(dict(version=1, records=merged))
    target = f"state-{digest(content)}.json"
    upload, download = [], []
    for k, row in merged.items():
        if row["kind"] == "video" and videos:
            name = k + ".mp4"
            local = store.media / name
            if local.is_file():
                require(sha256_file(local) == k, "Tệp video trên máy đã thay đổi.")
                if name not in listing:
                    upload.append(name)
            elif name in listing:
                download.append(name)
    changed = sum(1 for k in merged if merged[k] != current.get(k))
    fingerprint = digest(document([target, sorted(listing), upload, download, digest(document(records))]))
    summary = dict(local_changes=changed, snapshot=bool(merged and target not in listing), revision=fingerprint,
                   upload=len(upload), download=len(download), total=len(merged))
    if preview:
        return summary
    require(revision == fingerprint, "Dữ liệu đã thay đổi. Hãy xem trước lại.")
    for name in download:
        with tempfile.NamedTemporaryFile(dir=store.media, delete=False) as tmp:
            path = Path(tmp.name)
            try:
                remote.get(listing[name], tmp)
                tmp.close()
                require(sha256_file(path) == name[:-4],
                        "Video trên Drive không khớp dấu kiểm.")
                path.rename(store.media / name)
            finally:
                tmp.close()
                path.unlink(missing_ok=True)
    for name in upload:
        with (store.media / name).open("rb") as src:
            remote.put(name, src)
    if summary["snapshot"]:
        remote.put(target, io.BytesIO(content))
    if changed:
        store.write({**private, **merged})
    return summary
