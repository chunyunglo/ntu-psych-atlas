"""One-execute Cloudflare Pages deploy: JS fetches dist.zip from a temporary
URL, unzips in-memory, uploads missing assets, upserts hashes and creates
the production deployment -- a single connector call / approval."""
import base64, json, subprocess, sys
sys.path.insert(0, '/tmp/pylibs')
from blake3 import blake3
from pathlib import Path
DIST = Path(__file__).resolve().parent.parent / 'dist'
ZIP_URL = sys.argv[1]
manifest = {}
for p in sorted(DIST.rglob('*')):
    if p.is_file():
        rel = '/' + p.relative_to(DIST).as_posix()
        manifest[rel] = blake3(base64.b64encode(p.read_bytes())
                                + p.suffix.lstrip('.').encode()).hexdigest()[:32]
JS = """
async () => {
 const manifest = __MANIFEST__;
 const zipUrl = __ZIPURL__;
 const buf = new Uint8Array(await (await fetch(zipUrl)).arrayBuffer());
 const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
 // locate End Of Central Directory
 let eocd = -1;
 for (let i = buf.length - 22; i >= 0; i--) {
   if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; } }
 const count = dv.getUint16(eocd + 10, true);
 let off = dv.getUint32(eocd + 16, true);
 const files = {};
 const dec = new TextDecoder();
 for (let n = 0; n < count; n++) {
   const method = dv.getUint16(off + 10, true);
   const compSize = dv.getUint32(off + 20, true);
   const nameLen = dv.getUint16(off + 28, true);
   const extraLen = dv.getUint16(off + 30, true);
   const commentLen = dv.getUint16(off + 32, true);
   const localOff = dv.getUint32(off + 42, true);
   const name = dec.decode(buf.subarray(off + 46, off + 46 + nameLen));
   const lNameLen = dv.getUint16(localOff + 26, true);
   const lExtraLen = dv.getUint16(localOff + 28, true);
   const dataStart = localOff + 30 + lNameLen + lExtraLen;
   const comp = buf.subarray(dataStart, dataStart + compSize);
   let raw;
   if (method === 0) raw = comp;
   else {
     const stream = new Blob([comp]).stream()
       .pipeThrough(new DecompressionStream('deflate-raw'));
     raw = new Uint8Array(await new Response(stream).arrayBuffer());
   }
   if (!name.endsWith('/')) files['/' + name] = raw;
   off += 46 + nameLen + extraLen + commentLen;
 }
 const types = {html:'text/html',css:'text/css',js:'text/javascript',
   json:'application/json',xml:'application/xml',txt:'text/plain',
   png:'image/png',jpg:'image/jpeg',svg:'image/svg+xml'};
 const t = await cloudflare.request({method:'GET',
   path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/upload-token`});
 const jwt = t.result.jwt;
 const headers = {Authorization:'Bearer ' + jwt};
 const hashes = [...new Set(Object.values(manifest))];
 const missing = (await cloudflare.request({method:'POST',
   path:'/pages/assets/check-missing', headers, body:{hashes}})).result;
 const byHash = {};
 for (const [path, h] of Object.entries(manifest)) byHash[h] = path;
 let batch = [], size = 0, uploaded = 0;
 async function flush() {
   if (!batch.length) return;
   const r = await cloudflare.request({method:'POST',
     path:'/pages/assets/upload', headers, body:batch});
   if (!r.success) throw new Error('upload failed');
   uploaded += batch.length; batch = []; size = 0;
 }
 for (const h of missing) {
   const path = byHash[h]; const raw = files[path];
   if (!raw) throw new Error('missing file in zip: ' + path);
   let bin = '';
   for (let i = 0; i < raw.length; i += 8192)
     bin += String.fromCharCode.apply(null, raw.subarray(i, i + 8192));
   const b64 = btoa(bin);
   const ext = path.split('.').pop();
   batch.push({key:h, value:b64,
     metadata:{contentType: types[ext] || 'application/octet-stream'},
     base64:true});
   size += b64.length;
   if (size > 4000000) await flush();
 }
 await flush();
 await cloudflare.request({method:'POST', path:'/pages/assets/upsert-hashes',
   headers, body:{hashes}});
 const form = new FormData();
 form.append('manifest', JSON.stringify(manifest));
 form.append('branch', 'main');
 const r = await cloudflare.request({method:'POST',
   path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/deployments`,
   body:form});
 return {files:Object.keys(files).length, missing:missing.length, uploaded,
   deployment:r.result.id, url:r.result.url, env:r.result.environment,
   stage:r.result.latest_stage && r.result.latest_stage.name,
   status:r.result.latest_stage && r.result.latest_stage.status};
}
"""
code = JS.replace('__MANIFEST__', json.dumps(manifest)) \
         .replace('__ZIPURL__', json.dumps(ZIP_URL))
r = subprocess.run(['/opt/hatch/bin/cloudflare', 'execute', '--arguments-json',
                    json.dumps({'code': code, 'truncate': False})],
                   capture_output=True, text=True)
print('exit', r.returncode)
print(r.stdout[:3000]); print(r.stderr[:1000])
