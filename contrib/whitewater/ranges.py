"""Bridge composition. Original glacial transects adapted from Nick's reach/relief.py
(Apache 2.0); changed proportions, sampled new divides and weathered faces.
"""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from reach.passes import Reach, matrix, DEM, SUN, fingerprint
from alpine import surface

HERE=Path(__file__).resolve().parent
VERT='''#version 330
in vec3 p,normal,form;out vec3 P,N,F; uniform mat4 vp;
void main(){P=p; N=normal; F=form; gl_Position=vp*vec4(p,1.);}
'''

def divides(path):
    with Image.open(path) as im:
        height=np.asarray(im); _,_,_,west,north,_=im.tag_v2[33922]; sx,sy,_=im.tag_v2[33550]
    def sample(lat,lon):
        return map_coordinates(height,[(north-lat)/sy-.5,(lon-west)/sx-.5],order=1,mode='nearest')
    rng=np.random.default_rng(409)
    for layer,(width,near,far,spacing) in enumerate([(1100,290,750,2.5),(1850,585,1510,2.55),(2600,1450,2260,5.)]):
        x=np.linspace(-width,width,int(2*width/spacing)+1);y=np.linspace(near,far,int((far-near)/spacing)+1)
        X,Y=np.meshgrid(x,y); t=(Y-near)/(far-near)
        def grain(u,v):
            return map_coordinates(rng.standard_normal((256,256)),[v,u],order=1,mode='grid-wrap')
        # Lean and split spurs along strike, keeping the glacial bowls intact.
        U=X+6*grain(X/60,Y/96)+2.1*grain(X/21,Y/44)
        T=t+.012*grain(X/55,Y/62)
        if layer==0:
            h=sample(43.410+U*.00016+T*.015,-110.778-.206*T+.012*np.sin(U*.004))
            z=(h-1840)*.118-28+13*np.cos(U*.014)+27*np.sin(U*.005+.3)
            z+=36*np.exp(-((U+330)/126)**2)
        elif layer==1:
            h=sample(43.754+U*.000134+.013*np.sin(T*4.3),-110.684-.300*T+.012*np.sin(U*.002+.5))
            z=(h-1950)*.133-18+12*np.cos(U*.008+1.55)-79*np.exp(-((U-100)/161)**2)
            z-=35*np.exp(-((U-752)/245)**2)+20*np.exp(-((U+161)/47)**2)
            z-=.52*np.maximum(z-236,0)*np.exp(-((U+173)/52)**2)
        else:
            h=sample(43.686-U*.000109+.019*np.cos(T*5.),-110.72-T*.245)
            z=(h-1950)*.184+8+52*np.sin(.004*U)-159*np.exp(-((U-143)/272)**2)
        # Sharp ribs at several scales: vary across, not just up, the face.
        q=U+.28*Y+.085*z
        scar=sum(w*(.51-np.abs(grain(q/s,(Y-.33*X)/s/1.65))) for s,w in ((25,10.),(11,6.),(5,3.8),(2.7,1.9)))
        z+=scar*np.clip((z+30)/210,.18,.92)
        z=-70+(z+70)*np.clip(np.minimum(t,1.-t)*8.,0.,1.)
        yield surface(x,y,z,SUN)


def tree_line(v):
    # Subpixel to six-pixel crowns. Two crossed profiles rooted on the near grid.
    rng=np.random.default_rng(715)
    x,y,z=v[:,:,:3].transpose(2,0,1)
    pockets=np.sin(.042*x+.018*y)+np.sin(.084*y-.031*x)+np.cos(.126*x+.051*y)
    ok=(v[:,:,5]>.71)&(z>22)&(z<94+13*pockets)&(rng.random(x.shape)<.41+.22*pockets)
    t=v[ok]; length=rng.uniform(1.45,4.0,len(t))
    crown=np.repeat(t[:,None,:],6,axis=1)
    crown[:,:,:3]+=length[:,None,None]*np.array([[-.24,0,-.13],[.24,0,-.13],[0,0,1],[0,-.24,-.13],[0,.24,-.13],[0,0,1]])
    crown[:,:,7]=rng.random(len(t))[:,None]
    return crown,np.arange(len(t)*6,dtype='u4')

def pair(name):
    def layer(key):
        with Image.open(HERE/'maps'/f'{name}_{key}_1k.png') as im:
            return np.asarray(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM))
    return (np.dstack((layer('diff'),layer('rough'))),np.dstack((layer('nor_gl'),(layer('disp')>>8).astype('u1'))))

class HighPass(Reach):
    def __init__(self,**kw):
        super().__init__(**kw)
        self.prepare+= (self.ranges,)
    def upload(self):
        # Retain all stock occluders for identical city lighting, but skip drawing the old range.
        alpine=self.opaque[:,8]==12
        self.start=int(alpine.sum())
        assert alpine[:self.start].all() and not alpine[self.start:].any()
        super().upload()
    def ranges(self):
        prog=self.prog=self.keep(self.c.program(vertex_shader=VERT,fragment_shader=(HERE/'alpine.frag').read_text()))
        self.rocks=[];self.terrain=[]; self.report['divides']=[]
        for i,data in enumerate(pair('rock_face_04')+pair('cliff_side')):
            tex=self.keep(self.c.texture((data.shape[1],data.shape[0]),4,data.tobytes()))
            tex.build_mipmaps();tex.anisotropy=4;self.rocks.append(tex)
            prog[('stone','joint','bed','seam')[i]]=11+i
        prog['sun']=tuple(self.sun);prog['field']=6
        def all_meshes():
            for i,(v,idx) in enumerate(divides(self.paths[DEM])):
                if not i: trees=tree_line(v)
                yield v,idx
            yield trees
        for v,idx in all_meshes():
            vb,ib=[self.keep(self.c.buffer(a.tobytes())) for a in (v,idx)]
            self.terrain.append(self.keep(self.c.vertex_array(prog,[(vb,'3f 3f 3f','p','normal','form')],ib)))
            self.report['divides'].append(dict(vertices=v.size//9,triangles=idx.size//3,geometry=fingerprint(v),peak=float(v[:,:,2].max())))
    def surfaces(self,sample):
        import moderngl as gl
        self.c.enable(gl.DEPTH_TEST); self.c.depth_func='<='
        matrix(self.world,'vp',self.vp)
        self.world['eye'],self.world['clock']=tuple(self.p),sample.seconds
        self.vao.render(first=self.start,vertices=self.vao.vertices-self.start-6) # flat river retained only for the original AO/shadow bake
        matrix(self.prog,'vp',self.vp);self.prog['eye']=tuple(self.p)
        for i,tex in enumerate(self.rocks):tex.use(11+i)
        for i,vao in enumerate(self.terrain):
            self.prog['layer']=i
            vao.render()
