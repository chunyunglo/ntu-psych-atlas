"""Deploy with the fewest connector executes the CLI arg limit allows.

Files are partitioned into gzipped bundles of <80KB base64; each execute
uploads one bundle + upserts its hashes; the last also deploys.
(~15 executes for the current site instead of ~90 one-batch-per-100KB-raw.)
"""
import base64, gzip, json, subprocess, sys
sys.path.insert(0, '/tmp/pylibs')
from blake3 import blake3
from pathlib import Path
DIST = Path(__file__).resolve().parent.parent / 'dist'
manifest, contents = {}, {}
for p in sorted(DIST.rglob('*')):
    if p.is_file():
        rel = '/' + p.relative_to(DIST).as_posix()
        raw = p.read_bytes()
        manifest[rel] = blake3(base64.b64encode(raw)
                                + p.suffix.lstrip('.').encode()).hexdigest()[:32]
        contents[rel] = raw

def bundle(paths):
    out = b''.join(f"{p}\t{len(contents[p])}\n".encode() + contents[p]
                   for p in paths)
    return base64.b64encode(gzip.compress(out, 9)).decode()

parts, cur = [], []
for path in sorted(contents):
    if cur and len(bundle(cur + [path])) > 55_000:
        parts.append(cur); cur = []
    cur.append(path)
if cur:
    parts.append(cur)
print(f'{len(parts)} executes planned', flush=True)

JS = """
async () => {
 const manifest = __MANIFEST__;
 const b64 = __BUNDLE__;
 const doDeploy = __DEPLOY__;
 const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
 const stream = new Blob([bin]).stream()
   .pipeThrough(new DecompressionStream('gzip'));
 const buf = new Uint8Array(await new Response(stream).arrayBuffer());
 const dec = new TextDecoder(); const files = {}; let off = 0;
 while (off < buf.length) {
   const nl = buf.indexOf(10, off);
   const head = dec.decode(buf.subarray(off, nl));
   const tab = head.lastIndexOf('\\t');
   const path = head.slice(0, tab), size = parseInt(head.slice(tab + 1));
   files[path] = buf.subarray(nl + 1, nl + 1 + size);
   off = nl + 1 + size;
 }
 const types = {html:'text/html',css:'text/css',js:'text/javascript',
   json:'application/json',xml:'application/xml',txt:'text/plain'};
 const t = await cloudflare.request({method:'GET',
   path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/upload-token`});
 const headers = {Authorization:'Bearer ' + t.result.jwt};
 const body = [];
 for (const [path, raw] of Object.entries(files)) {
   let bin2 = '';
   for (let i = 0; i < raw.length; i += 8192)
     bin2 += String.fromCharCode.apply(null, raw.subarray(i, i + 8192));
   body.push({key:manifest[path], value:btoa(bin2),
     metadata:{contentType:types[path.split('.').pop()]||'application/octet-stream'},
     base64:true});
 }
 const up = await cloudflare.request({method:'POST',
   path:'/pages/assets/upload', headers, body});
 if (!up.success) throw new Error('upload failed');
 await cloudflare.request({method:'POST', path:'/pages/assets/upsert-hashes',
   headers, body:{hashes:Object.keys(files).map(p => manifest[p])}});
 if (!doDeploy) return {uploaded:body.length, deployed:false};
 const form = new FormData();
 form.append('manifest', JSON.stringify(__FULL_MANIFEST__));
 form.append('branch', 'main');
 const r = await cloudflare.request({method:'POST',
   path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/deployments`,
   body:form});
 return {uploaded:body.length, deployed:true, deployment:r.result.id,
   url:r.result.url, env:r.result.environment,
   stage:r.result.latest_stage && r.result.latest_stage.name,
   status:r.result.latest_stage && r.result.latest_stage.status};
}
"""
for i, part in enumerate(parts):
    last = i == len(parts) - 1
    sub_manifest = {p: manifest[p] for p in part}
    code = (JS.replace('__MANIFEST__', json.dumps(sub_manifest))
              .replace('__BUNDLE__', json.dumps(bundle(part)))
              .replace('__DEPLOY__', 'true' if last else 'false')
              .replace('__FULL_MANIFEST__',
                       json.dumps(manifest) if last else '{}'))
    print(f'execute {i+1}/{len(parts)}: {len(part)} files, '
          f'code {len(code)} chars', flush=True)
    r = subprocess.run(['/opt/hatch/bin/cloudflare', 'execute',
                        '--arguments-json',
                        json.dumps({'code': code, 'truncate': False})],
                       capture_output=True, text=True)
    print('exit', r.returncode, r.stdout[:1200], r.stderr[:400], flush=True)
    if r.returncode != 0 or 'isError' in r.stdout:
        raise SystemExit(1)
