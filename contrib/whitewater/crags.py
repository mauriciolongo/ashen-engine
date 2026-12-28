"""High Divide adapter. Keep town shadowing at close range, not across distant ridges."""
from ranges import HighPass, HERE, pair
import footing
from scipy.ndimage import gaussian_filter1d
import strata, random
import numpy as np
from reach import landscape,dressing,planting
from reach.mesh import STONE, ROCK, TAU

BASE=landscape.Mesa
TERRACE=landscape.terrace_wall

def profile(p,n,uv,c,center):
    # Broad ribs descend into notches under the spillways. Keep the upper walk independent.
    t=np.arange(p.shape[1])*TAU/p.shape[1]-TAU
    rng=np.random.default_rng(3251)
    def rib(at,width):return np.exp(-((t-at)/width)**2)
    def jag(s):
        a=gaussian_filter1d(rng.standard_normal(t.size),s,mode='wrap');return a/a.std()
    ribs=.94*rib(-2.24,.151)+.57*rib(-2.01,.089)+1.09*rib(-1.52,.165)+.89*rib(-1.13,.139)+.83*rib(-.65,.13)
    exposure=np.clip(.12+.84*ribs+.076*jag(5)+.064*jag(1.1),0,1)
    drop=np.clip(9.21-8.9*exposure+.54*jag(2.5)+.34*jag(.72)+1.45*uv[0,:,1],.39,11.2)
    fade=np.clip(np.minimum(t+3.16,-.13-t)*12,0,1)
    drop*=fade
    roof=footing.bedrock(p,n,uv,c,center,drop,exposure)
    return roof,p[0].copy(),uv[0,:,1].copy()

def build_wall(m,isle,r,start,stop,depth):
    if isle.seed!=15 or r!=1.:return TERRACE(m,isle,r,start,stop,depth)
    roof,contact,wet=isle.witness
    ray=strata.unit(roof[:,:2]-[isle.x,isle.y]); walk=roof.copy()
    walk[:,:2]+=ray*.76;walk[:,2]+=.36
    idx=np.arange(len(roof)//2-3,len(roof)-14)
    v,f,uv=footing.infill(contact,walk,idx)
    m.triangles(v,f,18,uv=uv)
    # Round the backs of the two terminal sections into the natural bank.
    for i,j in zip(idx[:-1],idx[1:]):
        m.quad(walk[i],walk[j],roof[j],roof[i],1)
    for i in (idx[0],idx[-1]): m.triangles([roof[i],contact[i],walk[i]],[[0,1,2]],0)
    # Narrow coping and merlons, broken at the water chutes. Deeper buttresses only in clefts.
    for k in range(0,len(idx)-6,7):
        seq=idx[k:k+8];a,b=walk[seq[0]],walk[seq[-1]]; d=b-a;mid=(a+b)*.5;w=np.linalg.norm(d[:2]);az=np.arctan2(d[1],d[0]);j=seq[len(seq)//2]
        if wet[j]>.86:continue
        with m.place(*mid,angle=az):
            m.box(0,.66,-.35,w+.18,1.73,.59,1)
            m.box(w*.17,.59,.24,w*.48,1.36,.86,0)
            m.box(w*.17,.59,1.10,w*.48+.10,1.45,.14,1)
            plunge=mid[2]-contact[j,2]
            if plunge>5.5 and wet[j]<.4 and (k//7)%3==1:
                m.box(.0,.04,-plunge,1.22,1.5,plunge-.45,0)
                m.box(.0,-.04,-.82,1.46,1.7,.34,1)
DRESS=dressing.dress
PLANT=planting.planting

def slab(m,point,theta,w,h,d,depth,rr):
    # Interlocking wedges: outside facets along the fracture, back buried in the host bed.
    outline=[(-1,-1.4),(-1,.31),(-.78,.81),(-.35,1.),(.63,.88),(1,.45),(1,-1.3)]
    face=[];vertices=[];ct=len(outline)
    angle=theta+rr.uniform(-.31,.31);u,v=np.cos(angle),np.sin(angle)
    dip=rr.uniform(-.23,.08);tilt=rr.uniform(-.28,.32)
    rim=[(x+rr.uniform(-.11,.11),y+rr.uniform(-.13,.13),rr.uniform(-.13,.13)) for x,y in outline]
    for k,(level,shrink) in enumerate([(-.98,.63),(-.66,.97),(-.15,1.),(0,.76)]):
        for j,(x,y,chip) in enumerate(rim):
            a=w*(x*shrink+level*tilt); b=d*(y*shrink+rr.uniform(-.08,.08)-.17)
            vertices.append(point+[b*u-a*v,b*v+a*u,level*h+dip*a+.12*b+chip*min(w,h)])
            if k:
                i=k*ct+j;t=k*ct+(j+1)%ct;face.extend([(i,t,i-ct),(t,t-ct,i-ct)])
    for j in range(1,ct-1):face.extend([(3*ct,3*ct+j,3*ct+j+1),(0,j+1,j)])
    m.triangles(vertices,face,17,(.07,rr.uniform(.2,.87),rr.uniform(.22,.76)),[(depth,0)]*len(vertices))

class Bluff(BASE):
    def build(self,m):
        super().build(m)
        old=m.parts.pop(); assert (old[:,8]==ROCK).all()
        falls={15:[(-2.42,3.6),(-2.54,1.45),(-1.78,2.8),(-.86,2.8),(-.81,1.2)],22:[(-.68,3.7)]}.get(self.seed,[])
        level=(166,4) if self.seed in (15,41) else ((108,2) if self.seed in (22,8,66,52,83) else (65,1))
        rim=np.column_stack(self.point(1.,np.linspace(0,TAU,191)))
        p,f,n,uv,c=strata.erode(rim,(self.x,self.y),self.seed,*level,streams=falls)
        if self.seed==15:self.witness=profile(p,n,uv,c,[self.x,self.y])
        # Correct surface normals for the set's northward and vertical stretch.
        yy=p[:,:,1];zz=p[:,:,2];a=np.clip((yy-18.)/40.,0.,1.);b=6*a*(1-a)/40.
        n[:,:,2]/=1.+18./33*(1.-a*a*(3-2*a))*((zz>-52)&(zz<-19))
        n[:,:,1]=(n[:,:,1]+18*b*np.clip((zz+52.)/33.,0,1)*n[:,:,2])/(1.+28*b)
        n=strata.unit(n)
        m.triangles(p.reshape(-1,3),f,17,c.reshape(-1,3),uv.reshape(-1,2),n.reshape(-1,3))
        rr=random.Random(441+self.seed)
        ok=(n[:,:,2]>.56)&(uv[:,:,0]<54)&(uv[:,:,1]<.23)&(c[:,:,1]>.47)
        if self.seed==15:
            ok[:3,:]=False
            # Broken shelves keyed to the shoulder of the outcrop, never just hung from the masonry.
            for j in range(382,742,3):
                if uv[0,j,1]>.45 or rr.random()<.43:continue
                zrow=rr.randint(2,6); x,y,z=p[zrow,j]; theta=np.arctan2(y-self.y,x-self.x)
                size=rr.uniform(.55,1.59)
                slab(m,p[zrow,j],theta,size,size*rr.uniform(.94,2.24),rr.uniform(.31,.69),uv[zrow,j,0],rr)
                if rr.random()<.41:planting.plant(m,x,y,z-.15,rr.uniform(.68,1.47),23,rr)
        places=list(zip(*np.where(ok)));rr.shuffle(places)
        for i,j in places[:(410 if self.seed in (41,15) else 120)]:
            x,y,z=p[i,j]; h=rr.uniform(.75,2.16);k=23
            if rr.random()<.31 and n[i,j,2]>.68:k=21; h*=2.05
            planting.plant(m,x,y,z-.12*h,h,k,rr)
        if self.seed in (41,15,8,22,52,66):
            for i,j in places[::max(1,len(places)//212)]:
                if uv[i,j,0]<2 or uv[i,j,1]>.07:continue
                x,y,z=p[i,j]; theta=np.arctan2(y-self.y,x-self.x)
                w=rr.uniform(.82,3.5);h=w*rr.uniform(.76,2.1); d=rr.uniform(.66,1.7)
                if self.seed==15 and i<13:w*=.62;d*=.56
                slab(m,p[i,j],theta,w,h,d,uv[i,j,0],rr)
                if rr.random()<.39:planting.plant(m,x,y,z-.2,rr.uniform(1,2.6),23,rr)
        for j in range(0,p.shape[1],level[1]):
            if rr.random()<.38 or uv[0,j,1]>.17: continue
            x,y,z=p[0,j];w=rr.uniform(.42,1.82)
            if self.seed in (41,66,52,83,22):
                theta=np.arctan2(y-self.y,x-self.x)
                slab(m,p[0,j]+[0,0,w*.28],theta,w*1.62,rr.uniform(1.3,4.1),w*1.25,rr.uniform(.8,4),rr)
                if rr.random()<.67:planting.plant(m,x,y,z,rr.uniform(.8,3.35),rr.choice([23,23,21]),rr)

def dress(m,*args):
    # Preserve the seeded random stream, discard only the old wall spalls and attached plants.
    start=len(m.parts);DRESS(m,*args)
    stop=next(i for i in range(start,len(m.parts)) if m.parts[i][0,8]==STONE)
    del m.parts[start:stop]

def plant(m,isles):
    start=len(m.parts);PLANT(m,isles)
    i=start
    # In rc6 each island's old slope pass starts with a stone and has 37 stones and 110 three-card plants.
    for _ in isles:
        while m.parts[i][0,8]!=ROCK: i+=1
        assert sum(p[0,8]==ROCK for p in m.parts[i:i+367])==37
        del m.parts[i:i+367]


class Coast(HighPass):
    def geometry(self):
        landscape.Mesa,dressing.dress,planting.planting=Bluff,dress,plant
        landscape.terrace_wall=build_wall
        try: super().geometry()
        finally:
            landscape.terrace_wall=TERRACE
            landscape.Mesa,dressing.dress,planting.planting=BASE,DRESS,PLANT
    def ranges(self):
        super().ranges()
        pack=np.stack([tex for name in ('marble_cliff_03','dark_rock','rock_boulder_cracked','worn_rock_natural_01') for tex in pair(name)])
        self.types=self.keep(self.c.texture_array((1024,1024,len(pack)),4,pack.tobytes()))
        self.types.build_mipmaps();self.types.anisotropy=4
        self.world['veins']=15
        for i,key in enumerate(('stoneMap','jointMap','bedMap','seamMap')): self.world[key]=11+i
    def surfaces(self,sample):
        for i,tex in enumerate(self.rocks):tex.use(11+i)
        self.types.use(15)
        super().surfaces(sample)
    def programs(self):
        super().programs()
        post=self.paths['shaders/post.frag'].read_text()
        assert post.count('c*=1.-.48*occ/12.;')==1
        post=post.replace('c*=1.-.48*occ/12.;','c*=1.-.48*occ/12.*(1.-smoothstep(130.,325.,d));')
        self.post=self.keep(self.c.program(vertex_shader=self.paths['shaders/screen.vert'].read_text(),fragment_shader=post))
        self.postvao=self.keep(self.c.vertex_array(self.post,[]))
        self.world=self.keep(self.c.program(vertex_shader=self.paths['shaders/world.vert'].read_text(),fragment_shader=(HERE/'escarpment.frag').read_text()))
