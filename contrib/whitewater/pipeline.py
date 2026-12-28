"""Local experimental ordered harness. Adapted from Ashen Core ordered_v1 (Nick, Apache 2.0).
One binding, no interleaving of OpenGL calls from worker threads. Three optional
paths: original NumPy resolve, GL resolve with immediate read, GL with three PBOs.
The production pack must begin each sample from its own GL state.
"""
from contextlib import ExitStack
from time import perf_counter as now
from pathlib import Path
import numpy as np
from ashen_core.ordered_v1 import Host,Sample,_reset,VERSION
from png_sink import PngSink
from resolve import Resolve,Downloads

def render(renderer,pack,jobs,variant,writers=3):
    if pack.version!=VERSION or variant not in ('cpu','gpu','ring'):raise ValueError('version or path')
    init,draw=tuple(pack.prepare),tuple(pack.stages)
    names=[getattr(f,'__name__','') for f in init+draw]
    if not draw or not all(names) or len(set(names))!=len(names) or not all(map(callable,init+draw)):raise ValueError('stages')
    plan=[];paths=set()
    for k,path in jobs:
        p=Path(path).resolve()
        if type(k)!=int or k<0 or p.suffix.lower()!='.png':raise ValueError(k)
        if p in paths or p.exists():raise FileExistsError(p)
        samples=tuple(pack.samples(k))
        if not 1<=len(samples)<=8 or not all(isinstance(s,Sample) for s in samples):raise ValueError('samples')
        plan.append((k,p,samples));paths.add(p)
    if not plan:raise ValueError('No frames')
    c=renderer.ctx;display=renderer.resolved;size=(renderer.height,renderer.width,3)
    trace=dict(device=renderer.device,setup={},frames=[],variant=variant)
    sink=PngSink(writers);timings=[]
    with ExitStack() as stack:
        def keep(x):stack.callback(x.release);return x
        _reset(renderer)
        try:
            pack.bind(Host(c,display,keep))
            for f in init:
                start=now();f();trace['setup'][f.__name__]=now()-start
            start=now();reducer=Resolve(c,display,keep) if variant!='cpu' else None
            downloads=Downloads(c,display,keep) if variant=='ring' else None
            c.finish();trace['setup']['reducer_and_sync']=now()-start
            def submit(pair):
                if pair is None:return
                key,rgb=pair;timings.append((key,sink.submit(key,rgb)))
            start_batch=now()
            with sink:
                for k,p,samples in plan:
                    fr=now();steps=[];read=0.;capture=0.
                    if not reducer:acc=np.zeros(size,dtype=np.float32)
                    for s in samples:
                        display.use();display.clear(depth=1)
                        step=dict(t=s.seconds,dx=s.dx,dy=s.dy,stages=[])
                        for stage in draw:
                            stage(s);step['stages'].append(stage.__name__)
                        display.use();tick=now()
                        if reducer:reducer.add()
                        else:
                            data=display.read(components=3,alignment=1);read+=now()-tick
                            acc+=np.frombuffer(data,dtype='u1').reshape(size)[::-1]
                        capture+=now()-tick;steps.append(step)
                    tick=now()
                    if reducer:
                        reducer.finish();rd=now()
                        if downloads:pair=downloads.submit(p)
                        else:
                            data=display.read(components=3,alignment=1)
                            pair=p,np.frombuffer(data,'u1').reshape(size)[::-1]
                        read+=now()-rd
                    else:pair=p,(acc/len(samples)+.5).astype('uint8')
                    fin=now();capture+=fin-tick
                    submit(pair)
                    trace['frames'].append(dict(frame=k,png=p.name,samples=steps,producer_s=fin-fr,capture_s=capture,read_s=read))
                tick=now()
                if downloads:
                    while downloads.busy:submit(downloads.collect())
                c.finish();trace['flush_s']=now()-tick
            trace['batch_s']=now()-start_batch
        finally:_reset(renderer)
    for frame,(p,rec) in zip(trace['frames'],timings,strict=True):
        if p.name!=frame['png']:raise RuntimeError('completion order')
        frame.update(rec)
    trace['writer']=dict(writers=writers,wait_s=sink.wait_s,drain_s=sink.drain_s,peak_pending=sink.peak_pending)
    return trace
