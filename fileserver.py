#!/usr/bin/env python3
"""Simple local-network file server with a clean web UI and HTTP Range support."""
import argparse
import html
import io
import os
import re
import socket
import sys
import urllib.parse
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

CHUNK = 256 * 1024

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
<style>
:root{
  --bg:#eceff3; --surface:#ffffff; --soft:#f4f6f9; --ink:#14202b; --muted:#637083;
  --line:#dde2e9; --hover:#eef6f7; --accent:#0a7c86; --accent-ink:#ffffff;
  --folder:#b9801a; --img:#2a8a57; --vid:#7d4cc4; --aud:#c4467f;
  --arc:#b35a28; --doc:#2563c9; --code:#475569; --other:#6b7788;
}
@media (prefers-color-scheme:dark){
  :root{
    --bg:#0e1418; --surface:#161e24; --soft:#1b252c; --ink:#e6ecf1; --muted:#8996a5;
    --line:#26323b; --hover:#1a2a30; --accent:#4cc3cf; --accent-ink:#06191c;
    --folder:#e0a63c; --img:#4fbf84; --vid:#b08af0; --aud:#f07bb0;
    --arc:#e58b55; --doc:#6ea0ff; --code:#a3afc2; --other:#8996a5;
  }
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%}
body{
  margin:0; background:var(--bg); color:var(--ink);
  font:16px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
.wrap{max-width:1000px; margin:0 auto; padding:36px 20px 64px}
.crumbs{
  display:flex; flex-wrap:wrap; align-items:baseline;
  font-size:clamp(24px,4.5vw,36px); font-weight:700; letter-spacing:-.02em;
  margin:0 0 4px; word-break:break-word;
}
.crumbs a{color:var(--ink); text-decoration:none}
.crumbs a:hover{color:var(--accent)}
.crumbs .sep{color:var(--muted); font-weight:400; padding:0 .3em}
.summary{color:var(--muted); margin:0 0 20px; font-size:15px}

.bar{
  position:sticky; top:0; z-index:5; background:var(--bg);
  padding:10px 0 12px; display:flex; flex-wrap:wrap; gap:10px; align-items:center;
}
.bar input{
  flex:1 1 220px; min-width:0; padding:10px 14px; font:inherit; color:var(--ink);
  background:var(--surface); border:1px solid var(--line); border-radius:8px;
}
.bar input::placeholder{color:var(--muted)}
.bar input:focus{outline:2px solid var(--accent); outline-offset:1px}
.sortgroup{display:flex; align-items:center; gap:8px}
.sortgroup .lbl{color:var(--muted); font-size:14px}
.seg{display:inline-flex; gap:2px; padding:3px; background:var(--surface); border:1px solid var(--line); border-radius:9px}
.seg button, .dir{
  font:inherit; font-size:14px; font-weight:600; cursor:pointer; border:0; border-radius:6px;
  padding:6px 12px; color:var(--muted); background:transparent;
}
.seg button:hover, .dir:hover{color:var(--ink); background:var(--soft)}
.seg button[aria-pressed="true"]{background:var(--accent); color:var(--accent-ink)}
.dir{background:var(--surface); border:1px solid var(--line); border-radius:9px; padding:8px 12px; color:var(--ink)}
.seg button:focus-visible,.dir:focus-visible,.dl:focus-visible,.cp:focus-visible,th button:focus-visible{
  outline:2px solid var(--accent); outline-offset:2px
}

.card{background:var(--surface); border:1px solid var(--line); border-radius:12px; overflow:hidden}
table{width:100%; border-collapse:collapse}
thead th{
  text-align:left; font-weight:600; font-size:13px; color:var(--muted);
  padding:11px 16px; background:var(--soft); border-bottom:1px solid var(--line); white-space:nowrap;
}
thead th button{all:unset; cursor:pointer; display:inline-flex; gap:6px; align-items:center}
thead th button:focus-visible{outline:2px solid var(--accent); outline-offset:3px; border-radius:3px}
thead th .arrow{opacity:0; font-size:10px}
thead th[aria-sort] button{color:var(--ink)}
thead th[aria-sort] .arrow{opacity:1}
th.size,td.size{text-align:right}
tbody tr{border-bottom:1px solid var(--line)}
tbody tr:last-child{border-bottom:0}
tbody tr.row:hover{background:var(--hover)}
td{padding:9px 16px; vertical-align:middle}
td.name{width:100%; max-width:0}
td.type,td.size,td.date{white-space:nowrap; color:var(--muted); font-size:14px; font-variant-numeric:tabular-nums}
td.act{white-space:nowrap; text-align:right; padding-left:0}
tr.grp td{
  background:var(--soft); color:var(--muted); font-size:13px; font-weight:600; padding:7px 16px;
}
tr.grp .n{font-weight:400; margin-left:6px}
.item{display:flex; align-items:center; gap:12px; min-width:0}
.item a{
  color:var(--ink); text-decoration:none; font-weight:500;
  overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;
}
.item a:hover{color:var(--accent); text-decoration:underline}
.badge{
  flex:none; width:42px; height:32px; border-radius:7px; display:grid; place-items:center;
  font-size:11px; font-weight:700; color:var(--c);
  background:color-mix(in srgb,var(--c) 15%,transparent);
}
.badge svg{width:20px; height:20px; fill:currentColor}
.k-folder{--c:var(--folder)} .k-img{--c:var(--img)} .k-vid{--c:var(--vid)} .k-aud{--c:var(--aud)}
.k-arc{--c:var(--arc)} .k-doc{--c:var(--doc)} .k-code{--c:var(--code)} .k-other{--c:var(--other)}
.dl,.cp{
  display:inline-block; font:inherit; font-size:14px; font-weight:600; cursor:pointer;
  padding:6px 12px; border-radius:7px; text-decoration:none; background:transparent;
  border:1px solid var(--line); color:var(--muted);
}
.dl{color:var(--accent); margin-left:6px}
.dl:hover{background:var(--accent); color:var(--accent-ink); border-color:var(--accent)}
.cp:hover{color:var(--ink); background:var(--soft)}
.empty{padding:44px 16px; text-align:center; color:var(--muted)}

@media (max-width:720px){
  .wrap{padding:22px 12px 48px}
  th.type,td.type,th.date,td.date,.cp{display:none}
  td,thead th{padding-left:10px; padding-right:10px}
  .sortgroup .lbl{display:none}
  .sortgroup{width:100%}
  .seg{flex:1}
  .seg button{flex:1; padding:7px 4px}
}
</style>
</head>
<body>
<div class="wrap">
  <h1 class="crumbs">%%CRUMBS%%</h1>
  <p class="summary">%%SUMMARY%%</p>

  <div class="bar">
    <input id="q" type="search" placeholder="Filter files in this folder" aria-label="Filter files" autocomplete="off">
    <div class="sortgroup">
      <span class="lbl">Sort by</span>
      <div class="seg" id="seg" role="group" aria-label="Sort by">
        <button type="button" data-key="name" aria-pressed="true">Name</button>
        <button type="button" data-key="type" aria-pressed="false">Type</button>
        <button type="button" data-key="size" aria-pressed="false">Size</button>
        <button type="button" data-key="mtime" aria-pressed="false">Date</button>
      </div>
      <button type="button" class="dir" id="dir" aria-label="Toggle sort direction">Ascending</button>
    </div>
  </div>

  <div class="card">
    <table>
      <thead>
        <tr>
          <th data-key="name"><button type="button">Name <span class="arrow">&#9650;</span></button></th>
          <th class="type" data-key="type"><button type="button">Type <span class="arrow">&#9650;</span></button></th>
          <th class="size" data-key="size"><button type="button">Size <span class="arrow">&#9650;</span></button></th>
          <th class="date" data-key="mtime"><button type="button">Modified <span class="arrow">&#9650;</span></button></th>
          <th></th>
        </tr>
      </thead>
      <tbody id="rows">
%%ROWS%%
      </tbody>
    </table>
    <div class="empty" id="empty" %%EMPTY_HIDDEN%%>%%EMPTY_TEXT%%</div>
  </div>
</div>
<script>
(function(){
  var q=document.getElementById('q'), body=document.getElementById('rows'),
      empty=document.getElementById('empty'), emptyDefault=empty.textContent,
      dirBtn=document.getElementById('dir'),
      segBtns=[].slice.call(document.querySelectorAll('#seg button')),
      ths=[].slice.call(document.querySelectorAll('thead th[data-key]'));
  var pinned=body.querySelector('tr[data-pin]');
  var rows=[].slice.call(body.querySelectorAll('tr.row:not([data-pin])'));
  var ORDER=['folder','doc','img','vid','aud','arc','code','other'];
  var PLURAL={folder:'Folders',doc:'Documents',img:'Images',vid:'Videos',aud:'Audio',
              arc:'Archives',code:'Code',other:'Other files'};
  var DEFAULT_DIR={name:1,type:1,size:-1,mtime:-1};
  var state={key:'name',dir:1}, heads={};

  try{
    var saved=JSON.parse(localStorage.getItem('fs-sort')||'null');
    if(saved&&DEFAULT_DIR[saved.key]!==undefined&&(saved.dir===1||saved.dir===-1)) state=saved;
  }catch(e){}

  function byName(a,b){return a.dataset.name.localeCompare(b.dataset.name,undefined,{numeric:true});}

  function render(){
    var k=state.key, d=state.dir;
    var list=rows.slice().sort(function(a,b){
      if(k==='type'){
        var ia=ORDER.indexOf(a.dataset.kind), ib=ORDER.indexOf(b.dataset.kind);
        if(ia!==ib) return (ia-ib)*d;
        var e=a.dataset.ext.localeCompare(b.dataset.ext);
        return e||byName(a,b);
      }
      if(a.dataset.dir!==b.dataset.dir) return a.dataset.dir==='1'?-1:1;
      if(k==='name') return byName(a,b)*d;
      var x=+a.dataset[k], y=+b.dataset[k];
      return (x-y)*d||byName(a,b);
    });
    var counts={};
    list.forEach(function(r){counts[r.dataset.kind]=(counts[r.dataset.kind]||0)+1;});
    body.textContent='';
    heads={};
    if(pinned) body.appendChild(pinned);
    var last=null;
    list.forEach(function(r){
      if(k==='type'&&r.dataset.kind!==last){
        last=r.dataset.kind;
        var tr=document.createElement('tr'); tr.className='grp';
        var td=document.createElement('td'); td.colSpan=5;
        td.appendChild(document.createTextNode(PLURAL[last]||last));
        var n=document.createElement('span'); n.className='n'; n.textContent=counts[last];
        td.appendChild(n); tr.appendChild(td);
        heads[last]=tr; body.appendChild(tr);
      }
      body.appendChild(r);
    });
    syncUI(); filter();
  }

  function filter(){
    var t=q.value.trim().toLowerCase(), n=0;
    rows.forEach(function(r){
      var ok=!t||r.dataset.name.indexOf(t)!==-1; r.hidden=!ok; if(ok) n++;
    });
    if(pinned) pinned.hidden=!!t;
    Object.keys(heads).forEach(function(kind){
      heads[kind].hidden=!rows.some(function(r){return r.dataset.kind===kind&&!r.hidden;});
    });
    if(t&&n===0){empty.textContent='No files match \\u201c'+q.value.trim()+'\\u201d.'; empty.hidden=false;}
    else if(!t&&rows.length===0){empty.textContent=emptyDefault; empty.hidden=false;}
    else empty.hidden=true;
  }

  function syncUI(){
    segBtns.forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.key===state.key));});
    dirBtn.textContent=state.dir===1?'Ascending':'Descending';
    ths.forEach(function(th){
      var arrow=th.querySelector('.arrow');
      if(th.dataset.key===state.key){
        th.setAttribute('aria-sort',state.dir===1?'ascending':'descending');
        arrow.textContent=state.dir===1?'\\u25B2':'\\u25BC';
      }else th.removeAttribute('aria-sort');
    });
  }

  function setSort(key){
    if(key===state.key) state.dir=-state.dir;
    else{state.key=key; state.dir=DEFAULT_DIR[key];}
    try{localStorage.setItem('fs-sort',JSON.stringify(state));}catch(e){}
    render();
  }

  segBtns.forEach(function(b){b.addEventListener('click',function(){setSort(b.dataset.key);});});
  ths.forEach(function(th){th.querySelector('button').addEventListener('click',function(){setSort(th.dataset.key);});});
  dirBtn.addEventListener('click',function(){
    state.dir=-state.dir;
    try{localStorage.setItem('fs-sort',JSON.stringify(state));}catch(e){}
    render();
  });
  q.addEventListener('input',filter);

  function copyText(text){
    if(navigator.clipboard&&window.isSecureContext) return navigator.clipboard.writeText(text);
    var t=document.createElement('textarea'); t.value=text;
    t.style.position='fixed'; t.style.opacity='0'; document.body.appendChild(t); t.select();
    try{document.execCommand('copy');}catch(e){}
    document.body.removeChild(t); return Promise.resolve();
  }
  body.addEventListener('click',function(ev){
    var b=ev.target.closest&&ev.target.closest('.cp'); if(!b) return;
    copyText(new URL(b.dataset.href,location.href).href).then(function(){
      b.textContent='Copied'; setTimeout(function(){b.textContent='Copy link';},1500);
    });
  });

  render();
})();
</script>
</body>
</html>
"""

FOLDER_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true">'
    '<path d="M3 6.5A2.5 2.5 0 0 1 5.5 4h3.9c.6 0 1.2.3 1.6.8L12 6h6.5A2.5 2.5 0 0 1 21 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z"/>'
    "</svg>"
)
UP_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true">'
    '<path d="M12 5l-6 6 1.4 1.4L11 8.8V19h2V8.8l3.6 3.6L18 11z"/>'
    "</svg>"
)

KINDS = {
    "img": {"jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "ico", "heic", "tif", "tiff", "avif"},
    "vid": {"mp4", "mkv", "mov", "avi", "webm", "wmv", "flv", "m4v"},
    "aud": {"mp3", "wav", "flac", "ogg", "m4a", "aac", "opus"},
    "arc": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "tgz", "iso", "dmg"},
    "doc": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md", "odt", "csv", "rtf", "epub"},
    "code": {"py", "js", "ts", "html", "css", "json", "xml", "yml", "yaml", "sh", "c", "cpp", "h",
             "java", "go", "rs", "php", "rb", "sql", "log", "ini", "toml"},
}
KIND_LABEL = {
    "folder": "Folder", "img": "Image", "vid": "Video", "aud": "Audio",
    "arc": "Archive", "doc": "Document", "code": "Code", "other": "File",
}


def kind_of(ext):
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    return "other"


def human_size(n):
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def parse_range(header, size):
    """Return (start, end) for a single satisfiable range, 'bad' for an
    unsatisfiable one, or None to ignore the header and send the whole file."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not m:
        return None
    first, last = m.groups()
    if first == "" and last == "":
        return None
    if first == "":
        n = int(last)
        if n == 0:
            return "bad"
        return max(0, size - n), size - 1
    start = int(first)
    if start >= size:
        return "bad"
    end = int(last) if last else size - 1
    if end < start:
        return None
    return start, min(end, size - 1)


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    _range = None

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError):
            pass

    def send_head(self):
        self._range = None
        path = self.translate_path(self.path)

        if os.path.isdir(path):
            parts = urllib.parse.urlsplit(self.path)
            if not parts.path.endswith("/"):
                new_url = urllib.parse.urlunsplit(
                    (parts.scheme, parts.netloc, parts.path + "/", parts.query, parts.fragment)
                )
                self.send_response(301)
                self.send_header("Location", new_url)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            for index in ("index.html", "index.htm"):
                candidate = os.path.join(path, index)
                if os.path.isfile(candidate):
                    path = candidate
                    break
            else:
                return self.list_directory(path)

        if path.endswith("/"):
            self.send_error(404, "File not found")
            return None
        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None

        try:
            fs = os.fstat(f.fileno())
            size = fs.st_size
            start, end, status = 0, size - 1, 200

            rng = self.headers.get("Range")
            if rng and size > 0:
                parsed = parse_range(rng, size)
                if parsed == "bad":
                    f.close()
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                if parsed:
                    start, end = parsed
                    status = 206

            self.send_response(status)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(max(0, end - start + 1)))
            self.send_header("Last-Modified", self.date_time_string(fs.st_mtime))

            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if "download" in query:
                name = os.path.basename(path)
                ascii_name = name.encode("ascii", "replace").decode().replace('"', "'")
                self.send_header(
                    "Content-Disposition",
                    f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{urllib.parse.quote(name)}",
                )
            self.end_headers()

            self._range = (start, end)
            f.seek(start)
            return f
        except Exception:
            f.close()
            raise

    def copyfile(self, source, outputfile):
        if self._range is None:
            while True:
                chunk = source.read(CHUNK)
                if not chunk:
                    break
                outputfile.write(chunk)
            return
        start, end = self._range
        remaining = end - start + 1
        while remaining > 0:
            chunk = source.read(min(CHUNK, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)

    def list_directory(self, path):
        try:
            names = os.listdir(path)
        except OSError:
            self.send_error(404, "Can’t list this folder")
            return None

        raw = self.path.split("?", 1)[0].split("#", 1)[0]
        display = urllib.parse.unquote(raw, errors="surrogatepass")
        if not display.endswith("/"):
            display += "/"

        crumbs = ['<a href="/">Files</a>']
        parts = [p for p in display.strip("/").split("/") if p]
        acc = ""
        for i, part in enumerate(parts):
            acc += "/" + urllib.parse.quote(part, errors="surrogatepass")
            crumbs.append('<span class="sep">/</span>')
            label = html.escape(part, quote=False)
            if i == len(parts) - 1:
                crumbs.append(f"<span>{label}</span>")
            else:
                crumbs.append(f'<a href="{acc}/">{label}</a>')

        entries = []
        total_size = n_files = n_dirs = 0
        for name in names:
            full = os.path.join(path, name)
            try:
                st = os.stat(full)
            except OSError:
                continue
            is_dir = os.path.isdir(full)
            if is_dir:
                n_dirs += 1
            else:
                n_files += 1
                total_size += st.st_size
            entries.append((name, is_dir, st.st_size, st.st_mtime))

        rows = []
        if parts:
            rows.append(
                '<tr class="row" data-pin="1" data-name=".." data-kind="folder" data-ext="" '
                'data-dir="1" data-size="0" data-mtime="0">'
                '<td class="name"><div class="item"><span class="badge k-folder">' + UP_SVG + "</span>"
                '<a href="../">Parent folder</a></div></td>'
                '<td class="type"></td><td class="size"></td><td class="date"></td><td class="act"></td></tr>'
            )

        for name, is_dir, size, mtime in entries:
            href = urllib.parse.quote(name, errors="surrogatepass") + ("/" if is_dir else "")
            label = html.escape(name, quote=False)
            when = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            if is_dir:
                kind, ext = "folder", ""
                badge = f'<span class="badge k-folder">{FOLDER_SVG}</span>'
                size_txt, action = "", ""
            else:
                ext = os.path.splitext(name)[1].lstrip(".").lower()
                kind = kind_of(ext)
                badge = f'<span class="badge k-{kind}">{html.escape(ext[:4].upper() or "FILE")}</span>'
                size_txt = human_size(size)
                action = (
                    f'<button type="button" class="cp" data-href="{href}">Copy link</button>'
                    f'<a class="dl" href="{href}?download=1" download>Download</a>'
                )
            rows.append(
                f'<tr class="row" data-name="{html.escape(name.lower())}" data-kind="{kind}" '
                f'data-ext="{html.escape(ext)}" data-dir="{1 if is_dir else 0}" '
                f'data-size="{size}" data-mtime="{int(mtime)}">'
                f'<td class="name"><div class="item">{badge}'
                f'<a href="{href}" title="{html.escape(name)}">{label}</a></div></td>'
                f'<td class="type">{KIND_LABEL[kind]}</td>'
                f'<td class="size">{size_txt}</td><td class="date">{when}</td>'
                f'<td class="act">{action}</td></tr>'
            )

        bits = []
        if n_dirs:
            bits.append(f"{n_dirs} folder{'s' if n_dirs != 1 else ''}")
        if n_files:
            bits.append(f"{n_files} file{'s' if n_files != 1 else ''}, {human_size(total_size)} total")
        summary = ", ".join(bits) if bits else "Empty folder"

        empty = not entries
        doc = (
            PAGE.replace("%%TITLE%%", html.escape(display, quote=False))
            .replace("%%CRUMBS%%", "".join(crumbs))
            .replace("%%SUMMARY%%", summary)
            .replace("%%ROWS%%", "\n".join(rows))
            .replace("%%EMPTY_HIDDEN%%", "" if empty else "hidden")
            .replace("%%EMPTY_TEXT%%", "This folder is empty." if empty else "")
        )

        data = doc.encode("utf-8", "surrogateescape")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        return io.BytesIO(data)


def main():
    ap = argparse.ArgumentParser(description="Simple, nicer local file server")
    ap.add_argument("port", nargs="?", type=int, default=8000)
    ap.add_argument("-d", "--directory", default=os.getcwd(), help="folder to share (default: current)")
    ap.add_argument("-b", "--bind", default="0.0.0.0", help="address to bind (default: all interfaces)")
    args = ap.parse_args()

    handler = partial(Handler, directory=args.directory)
    try:
        server = ThreadingHTTPServer((args.bind, args.port), handler)
    except (OSError, OverflowError) as e:
        sys.exit(f"Could not start on port {args.port}: {e}")

    print(f"Sharing: {os.path.abspath(args.directory)}")
    print(f"  This computer:   http://localhost:{args.port}")
    print(f"  Local network:   http://{lan_ip()}:{args.port}")
    print("Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
