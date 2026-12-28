"""Soundings. Modified from Nick's Ashen Bridge launcher, Apache 2.0.
Reads the pinned base kit and a separately recorded local terrain pass and camera route.
Ashen Bridge 0.1.0rc6. Run with the installed Core interpreter, -I -B.
Whitewater. Point --bridge at the verified Windows rc6 folder containing pins.json.
"""
import argparse, ctypes, hashlib, json, os, sys, time
from pathlib import Path
start=time.perf_counter()
if not sys.flags.isolated or not sys.dont_write_bytecode:
    raise SystemExit('Use the installed Python with -I -B.')
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('mode',choices=['smoke','test','full','detail','dive'])
ap.add_argument('--path',choices=['cpu','gpu','ring'],default='ring')
ap.add_argument('--writers',type=int,choices=[0,3,4,5,6],default=3)
ap.add_argument('folder',type=Path)
ap.add_argument('--bridge',type=Path,required=True)
ap.add_argument('--device',help='Optional required OpenGL renderer substring, e.g. RTX 3060')
ap.set_defaults(edit=None)
opt=ap.parse_args()
addon=Path(__file__).resolve().parent
if os.name!='nt':ap.error('This launcher uses the Windows rc6 kit and Python layout.')
root=opt.bridge.resolve()
if not (root/'pins.json').is_file():ap.error('--bridge must identify the folder containing pins.json')
if not (addon/'maps').is_dir():ap.error('Run grow.py first. See README.md.')
out=opt.folder.resolve()
if out.exists() or out.is_relative_to(root):
    raise SystemExit('Choose an unused take name outside the pack. Your earlier takes are safe.')
# A private, empty bytecode prefix forces source compilation with no cache writes.
sys.pycache_prefix=str(out/'unused')
site=Path(sys.prefix).resolve()/'Lib/site-packages'
std=Path(sys.base_prefix).resolve()
opened=set()
denied=[]
extra=[addon/p for p in ('flight.py','ranges.py','alpine.py','alpine.frag','Take.json','crags.py','strata.py','escarpment.frag','footing.py','traverse.py','resolve.py','pipeline.py','png_sink.py','weather.py','sky.frag','weather.frag','air.frag','volume.frag','river.glsl','falls.glsl','plunge.glsl','drops.vert','drops.frag')]
extra.extend(addon/'maps'/f'{rock}_{layer}_1k.png' for rock in ('cliff_side','rock_face_04','marble_cliff_03','dark_rock','rock_boulder_cracked','worn_rock_natural_01') for layer in ('diff','disp','nor_gl','rough'))
declared={root/'pins.json',*extra}
if not all(p.is_file() for p in extra):raise SystemExit('Incomplete example. Check source files and generated maps.')
def prohibit(msg):
    denied.append(msg)
    raise PermissionError(msg)
def watch(event,arg):
    if (event.startswith('socket.') and event!='socket.gethostname') or event in ('subprocess.Popen','os.system','os.startfile','os.exec','os.spawn','os.posix_spawn'):
        prohibit(event)
    if event!='open' or not isinstance(arg[0],(str,bytes)):return
    path=Path(os.fsdecode(arg[0])).absolute()
    if path==Path(os.devnull).absolute():return
    path=path.resolve()
    flags=arg[2] or 0
    writing=flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC)
    if writing:
        if path==out:return  # tempfile opens the directory with a custom opener before its .tmp file
        if path.parent==out and path.suffix in ('.tmp','.json','.html'):return
        prohibit('Unexpected output '+path.name)
    if (path.suffix=='.pyc' or path==std/'python314.zip') and not path.exists():return
    runtime=path.is_relative_to(site) or path.is_relative_to(std/'Lib') or path.is_relative_to(std/'DLLs')
    if (path not in declared and not runtime) or path.suffix.lower() in ('.pyc','.npy','.npz','.mp4','.mov','.bin','.pickle'):
        prohibit('Undeclared input '+path.name)
    if path.suffix.lower() in ('.png','.tif','.jpg','.jpeg','.bmp') and path not in declared:
        prohibit('Unexpected media '+path.name)
    opened.add(path)
sys.addaudithook(watch)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def plain(f):
    return f.is_file() and f.resolve()==f and f.stat().st_nlink==1 and not (f.lstat().st_file_attributes & 1024)
if not plain(root/'pins.json') or sha(root/'pins.json')!='64688521e57bd5c8f12ecb09271fd4b161fce00da54bcb3c04c8d8032dff3097':
    raise SystemExit('Changed or linked pins.json. Restore a verified Bridge folder.')
pins=json.loads((root/'pins.json').read_bytes())
for base,table in ((root,pins['files']),(site/'ashen_core',pins['core_files'])):
    for name,digest in table.items():
        path=base/name
        if not plain(path):
            raise SystemExit('Missing or linked '+name+'. Restore the matching Bridge kit and Core in a fresh folder. Meridian still works with Core alone.')
        if base==root:declared.add(path)
        if sha(path)!=digest:raise SystemExit('Changed '+name+'. Restore the matching trusted version.')
from importlib import metadata
for package,version in pins['runtime'].items():
    try:installed=metadata.version(package)
    except metadata.PackageNotFoundError:installed='absent'
    if installed!=version:raise SystemExit(f'Expected {package} {version}, found {installed}. Follow the setup in BRIDGE.md.')
settings=dict(lower_metres=0,sun_xyz=[-.88,-.31,.38],stone_rgb=[1,1,1],slate_blocks=False)
sys.path[:0]=[str(root),str(addon)]
if opt.edit or settings!=json.loads((addon/'Take.json').read_bytes()): raise ValueError('Study locks original direction')
from traverse import count
from weather import Weather as HighPass
from ashen_core import Renderer
from pipeline import render
indices={'detail':[360,413,433,440,442,446,450,464,474],'dive':range(330,510),'smoke':[0,239,330,360,386,399,413,420,425,430,433,435,440,442,444,446,448,450,454,464,474,480,490,501,519,550,609,765,815,894,944,995,1109],'test':list(range(415,511,4))+[1,142,240,325,375,588,650,710,750,782,805,845,870,905,917,945,969,990,1020,1108],'full':range(count)}[opt.mode]
size=(1920,1080)
kind=HighPass
scene=kind(stone=settings['stone_rgb'])
scene.report.update(sun=settings['sun_xyz'],settings=settings)
# Empty take, one binding, no resume, no reference file or fallback branch.
out.mkdir(parents=True,exist_ok=False)
if any(out.iterdir()):raise RuntimeError('Expected empty take')
with Renderer(*size,samples=1,shadow_size=64) as r:
    gl=r.device['GL_RENDERER']
    if (opt.device and opt.device.lower() not in gl.lower()) or any(k in gl.lower() for k in ('llvmpipe','swiftshader','basic render','gdi generic')):
        raise SystemExit('Wrong graphics adapter for this take. Check the active OpenGL device.')
    print(gl,opt.mode,len(indices),flush=True)
    data=render(r,scene,[(k,out/f'F{k:03}.png') for k in indices],opt.path,opt.writers)
    if r.ctx.error!='GL_NO_ERROR':raise RuntimeError('OpenGL error')
if denied or not set(scene.paths.values()).issubset(opened) or len(scene.paths)!=17 or not set(extra[1:]).issubset(opened):
    message='Incomplete take. Resource audit failed. Keep this folder out of comparisons. Check the failure before retrying under a fresh name. Never bypass an audit.'
    print(message, file=sys.stderr, flush=True)
    (out/'Incomplete.html').write_text('<!doctype html><title>Incomplete take</title><h1>Incomplete take</h1><p>'+message+'</p>', encoding='utf8')
    raise RuntimeError(('Resource audit incomplete',sorted(set(denied))))
class Memory(ctypes.Structure):
    _fields_=[('cb',ctypes.c_ulong),('faults',ctypes.c_ulong),('peak',ctypes.c_size_t),('other',ctypes.c_size_t*7)]
m=Memory()
m.cb=ctypes.sizeof(m)
if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(m),m.cb):raise OSError('Memory counters')
def label(p):
    for key,base in [('pack',root),('env',site),('python',std),('study',addon)]:
        if p.is_relative_to(base):return key+'/'+p.relative_to(base).as_posix()
    raise ValueError(p)
data['extensions']={p.name:sha(p) for p in extra}
data.update(elapsed_s=time.perf_counter()-start,cpu_s=time.process_time(),peak_working_set_bytes=m.peak,
            scene=scene.report,mode=opt.mode,edit=str(opt.edit) if opt.edit else None,pid=os.getpid(),
            fps=6 if opt.mode=='preview' else 30,kit=pins['kit'],manifest=pins['manifest'],pins_sha256=sha(root/'pins.json'),
            opened=sorted(label(p) for p in opened),denied=denied,resources=sorted(scene.paths))
(out/'receipt.json').write_text(json.dumps(data,indent=2))
(out/'settings.json').write_text(json.dumps(settings,indent=2))
names=[f'F{k:03}.png' for k in indices]
(out/'View.html').write_text('''<!doctype html><meta charset="utf-8"><title>Bridge take</title>
<style>body{background:#111618;color:#eee;font:17px system-ui;margin:3vw}img{max-width:100%;max-height:78vh;display:block;margin:15px 0}button{padding:.5em 1em}</style>
Ashen Reach &nbsp; / &nbsp; '''+(opt.edit.stem if opt.edit and opt.edit.stem.isalnum() else 'Bridge')+''' &nbsp; <span></span>
<img alt="Rendered frame"><button>Play / pause</button> &nbsp; <a style="color:#fc9" href="settings.json">Saved settings</a>
<script>let f='''+json.dumps(names)+''',i=0,t;const show=()=>{document.querySelector("img").src=f[i];document.querySelector("span").textContent=f[i]};show();
let b=document.querySelector("button");b.hidden=f.length===1;b.onclick=()=>{if(t){clearInterval(t);t=null}else t=setInterval(()=>{i=(i+1)%f.length;show()},1000/'''+str(data['fps'])+''')};</script>''',encoding='utf8')
print('Saved',len(names),'in',round(data['elapsed_s'],2),'seconds',flush=True)
