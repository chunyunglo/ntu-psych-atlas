"""Direct Upload deploy to Cloudflare Pages via Muse connector CLI.

Usage: pip install blake3 && python3 scripts/deploy.py
Asset hash = blake3(base64(content)+extension)[:32] (wrangler-compatible).
"""
import base64, gzip, json, mimetypes, subprocess, sys
sys.path.insert(0, '/tmp/pylibs')
from blake3 import blake3
from pathlib import Path
DIST = Path(__file__).resolve().parent.parent / 'dist'
files = sorted(p for p in DIST.rglob('*') if p.is_file())
manifest, assets = {}, {}
for p in files:
    rel = '/' + p.relative_to(DIST).as_posix()
    content = p.read_bytes()
    h = blake3(base64.b64encode(content) + p.suffix.lstrip('.').encode()).hexdigest()[:32]
    manifest[rel] = h
    assets[h] = {'content': content,
                 'type': mimetypes.guess_type(p.name)[0] or 'application/octet-stream'}
print('files', len(files), 'unique assets', len(assets), flush=True)

def execute(code):
    r = subprocess.run(['/opt/hatch/bin/cloudflare', 'execute', '--arguments-json',
                        json.dumps({'code': code, 'truncate': False})],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print('EXEC FAIL', r.stdout[:1500], r.stderr[:500]); raise SystemExit(1)
    return json.loads(json.loads(r.stdout)['content'][0]['text'])

JWT = ("const t=await cloudflare.request({method:'GET',"
       "path:`/accounts/${accountId}/pages/projects/ntu-psych-atlas/upload-token`});"
       "const jwt=t.result.jwt;")
hashes = list(assets.keys())
missing = execute(f"""async () => {{ {JWT}
 const r=await cloudflare.request({{method:'POST',path:'/pages/assets/check-missing',
  headers:{{Authorization:'Bearer '+jwt}},body:{{hashes:{json.dumps(hashes)}}}}});
 return r.result; }}""")
print('missing', len(missing), flush=True)
batch, size, batches = [], 0, []
for h in missing:
    raw = assets[h]['content']
    if len(raw) > 55_000:
        gz = base64.b64encode(gzip.compress(raw, 9)).decode()
        item = {'__gz': gz, 'key': h, 'type': assets[h]['type']}
        item_size = len(gz)
    else:
        b64 = base64.b64encode(raw).decode()
        item = {'key': h, 'value': b64,
                'metadata': {'contentType': assets[h]['type']}, 'base64': True}
        item_size = len(b64)
    if size + item_size > 100_000 and batch:
        batches.append(batch); batch, size = [], 0
    batch.append(item); size += item_size
if batch: batches.append(batch)
for i, b in enumerate(batches):
    res = execute(f"""async () => {{ {JWT}
 const items={json.dumps(b)}; const body=[];
 for (const it of items) {{
   if (it.__gz) {{
     const bin=Uint8Array.from(atob(it.__gz),c=>c.charCodeAt(0));
     const stream=new Blob([bin]).stream()
       .pipeThrough(new DecompressionStream('gzip'));
     const buf=new Uint8Array(await new Response(stream).arrayBuffer());
     let bin2='';
     for (let i=0;i<buf.length;i+=8192)
       bin2+=String.fromCharCode.apply(null,buf.subarray(i,i+8192));
     body.push({{key:it.key,value:btoa(bin2),
       metadata:{{contentType:it.type}},base64:true}});
   }} else body.push(it);
 }}
 const r=await cloudflare.request({{method:'POST',path:'/pages/assets/upload',
  headers:{{Authorization:'Bearer '+jwt}},body}});
 return {{ok:r.success}}; }}""")
    print('uploaded batch', i + 1, '/', len(batches), res, flush=True)
print('upsert', execute(f"""async () => {{ {JWT}
 const r=await cloudflare.request({{method:'POST',path:'/pages/assets/upsert-hashes',
  headers:{{Authorization:'Bearer '+jwt}},body:{{hashes:{json.dumps(hashes)}}}}});
 return {{ok:r.success}}; }}"""), flush=True)
res = execute(f"""async () => {{
 const form=new FormData();
 form.append('manifest', {json.dumps(json.dumps(manifest))});
 form.append('branch','main');
 const r=await cloudflare.request({{method:'POST',
  path:`/accounts/${{accountId}}/pages/projects/ntu-psych-atlas/deployments`,body:form}});
 return {{id:r.result.id,url:r.result.url,env:r.result.environment,
  stage:r.result.latest_stage&&r.result.latest_stage.name,
  status:r.result.latest_stage&&r.result.latest_stage.status}}; }}""")
print('deployment', res, flush=True)
