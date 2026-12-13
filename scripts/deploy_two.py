"""Deploy in 2 connector executes (minimise approval cards).

Each execute carries half the site as a gzipped bundle split into
<100KB string literals (per-arg limit), uploads its assets, upserts
hashes; the second also creates the production deployment.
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
paths = sorted(contents, key=lambda x: -len(contents[x]))
halves = [[], []]
sizes = [0, 0]
for path in paths:
    i = 0 if sizes[0] <= sizes[1] else 1
    halves[i].append(path); sizes[i] += len(contents[path])

def bundle_b64(paths):
    out = b''
    for path in paths:
        raw = contents[path]
        out += f"{path}\t{len(raw)}\n".encode() + raw
    return base64.b64encode(gzip.compress(out, 9)).decode()

JS = """
async () => {
 const manifest = __MANIFEST__;
 const chunks = __CHUNKS__;
 const doDeploy = __DEPLOY__;
 const bin = Uint8Array.from(atob(chunks.join('')), c => c.charCodeAt(0));
 const stream = new Blob([bin]).stream()
   .pipeThrough(new DecompressionStream('gzip'));
 const buf = new Uint8Array(await new Response(stream).arrayBuffer());
 const dec = new TextDecoder();
 const files = {}; let off = 0;
 while (off < buf.length) {
   let nl = buf.indexOf(10, off);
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
 const hashes = Object.keys(files).map(p => manifest[p]);
 let batch = [], size = 0, uploaded = 0;
 async function flush() {
   if (!batch.length) return;
   const r = await cloudflare.request({method:'POST',
     path:'/pages/assets/upload', headers, body:batch});
   if (!r.success) throw new Error('upload failed');
   uploaded += batch.length; batch = []; size = 0;
 }
 for (const [path, raw] of Object.entries(files)) {
   let bin2 = '';
   for (let i = 0; i < raw.length; i += 8192)
     bin2 += String.fromCharCode.apply(null, raw.subarray(i, i + 8192));
   const b64 = btoa(bin2);
   batch.push({key:manifest[path], value:b64,
     metadata:{contentType:types[path.split('.').pop()]||'application/octet-stream'},
     base64:true});
   size += b64.length;
   if (size > 4000000) await flush();
 }
 await flush();
 await cloudflare.request({method:'POST', path:'/pages/assets/upsert-hashes',
   headers, body:{hashes}});
 if (!doDeploy) return {uploaded, deployed:false};
 const form = new FormData();
 form.append('manifest', JSON.stringify(manifest));
 form.append('branch', 'main');
 const r = await cloudflare.request({method:'POST',
   path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/deployments`,
   body:form});
 return {uploaded, deployed:true, deployment:r.result.id, url:r.result.url,
   env:r.result.environment,
   stage:r.result.latest_stage && r.result.latest_stage.name,
   status:r.result.latest_stage && r.result.latest_stage.status};
}
"""
for i, half in enumerate(halves):
    b64 = bundle_b64(half)
    chunks = [b64[j:j+90000] for j in range(0, len(b64), 90000)]
    code = (JS.replace('__MANIFEST__', json.dumps(manifest))
              .replace('__CHUNKS__', json.dumps(chunks))
              .replace('__DEPLOY__', 'true' if i == 1 else 'false'))
    print(f'half {i+1}: {len(half)} files, bundle b64 {len(b64)}, '
          f'code {len(code)} chars', flush=True)
    r = subprocess.run(['/opt/hatch/bin/cloudflare', 'execute',
                        '--arguments-json',
                        json.dumps({'code': code, 'truncate': False})],
                       capture_output=True, text=True)
    print('exit', r.returncode, r.stdout[:2000], r.stderr[:500], flush=True)
    if r.returncode != 0 or 'isError' in r.stdout:
        raise SystemExit(1)
