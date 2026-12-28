"""Jointed rock face for a closed rim. Coordinates are metres, Z up.
An output ring at depth zero is the exact input boundary. Shoulder plants are
placed separately by the set, using the generated ledge normals and spray mask.
"""
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter

def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-7)
def sat(x):return np.clip(x,0.,1.)

def erode(rim,center,seed,rows=108,sub=2,streams=(),retaining=0.):
    rng=np.random.default_rng(seed)
    segments=len(rim)-1; cols=segments*sub
    j=np.arange(cols)/sub
    x,y,roof=[np.interp(j,np.arange(segments+1),c) for c in rim.T]
    ray=unit(np.stack((x-center[0],y-center[1]),axis=-1))
    circumference=np.linalg.norm(np.diff(rim[:,:2],axis=0),axis=1).sum()
    scale=circumference/(2*np.pi)
    angle=np.arctan2(ray[:,1],ray[:,0])
    wet=np.zeros(cols)
    for theta,width in streams:
        arc=scale*np.abs(np.angle(np.exp(1j*(angle-theta))))
        wet=np.maximum(wet,np.exp(-(arc/(width*.91+2.7))**2))
    t=np.linspace(0,1,rows)[:,None];t=t*(.51+.49*t)
    depth=(roof+68)*t; z=roof-depth
    # Each noise field wraps after one circuit. Offset joints along dip, then
    # let faults from a second system cut these rather than embossing a grid.
    s=np.arange(cols)[None,:]*circumference/cols
    def noise(u,h,span,thickness):
        count=max(3,round(circumference/span))
        u,h=np.broadcast_arrays(u,h)
        return map_coordinates(rng.uniform(-1,1,(157,count)),[h/thickness,u*(count/circumference)],order=1,mode='grid-wrap')
    e=z+.155*x-.09*y+1.38*noise(s,z,19,25)+.31*noise(s,z,5,6)
    u=s+.22*z+1.7*noise(s,z,17,25)+.32*noise(s,z,4,9)
    beds=noise(s+.43*z,e,37,4.5)
    plates=noise(u,e,8,17); spurs=noise(s-.11*z,e,19,32)
    joint=sat(1.-np.abs(plates+.14*noise(u,e,3,5))*6.)
    parting=sat(1.-np.abs(beds)*6.)
    split=noise(u,e,2.6,7.5)
    patina=noise(u,e,4,14)
    flake=noise(u,e,1.8,1.35)
    # Exposed harder beds project beyond undercut seams. Accumulate talus deep below.
    shape=1.2+2.45*spurs+1.1*np.tanh(plates*3.)+.69*np.tanh(5*beds)+.56*split+.24*flake
    shape-=1.55*joint+.69*parting
    shoulder=1.5+1.86*noise(s,z,10,12)+.38*noise(s,z,2.4,5)
    dist=shape*sat(depth/5.)+.083*depth+shoulder*sat(depth/1.5)*sat(1-depth/14.)
    dist+=.34*np.maximum(depth-61.,0.)
    dist=dist*(1-sat(wet*1.7))-wet*sat(depth/1.3)*2.25
    if retaining:
        # Behind a retaining wall the rim is dressed plumb. The stone below
        # the bearings projects beyond the foot, except in waterfall channels.
        plinth=sat((depth-retaining+.95)/1.55)
        ledge=(2.65+.65*spurs)*(1.-wet*.69)
        support=np.maximum(dist,ledge)*sat((retaining+6-depth)/3)+dist*sat((depth-retaining-3)/3)
        dist=plinth*support-(1-plinth)*sat(depth)*.56
    X=x+ray[:,0]*dist; Y=y+ray[:,1]*dist
    pos=np.stack((X,Y,z),axis=-1)
    dx=np.roll(pos,-1,axis=1)-np.roll(pos,1,axis=1)
    normal=unit(np.cross(np.gradient(pos,axis=0),dx))
    cavity=sat(.38*(gaussian_filter(dist,(2.1,3.3),mode=('nearest','wrap'))-dist)+.32*joint+.13*parting)
    tint=np.stack((cavity,.5+.5*patina,.5+.5*beds),axis=-1)
    uv=np.stack((depth,np.broadcast_to(wet,depth.shape)),axis=-1)
    ids=np.arange(cols*rows).reshape(rows,cols)[:-1]; nxt=np.roll(ids,-1,axis=1)
    faces=np.stack([ids,ids+cols,nxt,nxt,ids+cols,nxt+cols],axis=-1).reshape(-1,3)
    assert np.allclose(pos[0,::sub],rim[:-1]) and np.isfinite(pos).all()
    return pos,faces,normal,uv,tint
