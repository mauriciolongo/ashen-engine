"""Indexed height field with directional horizon and local topography. Z up.
Inputs: monotonic regular x and y axes in metres, height array [y,x], sun vector.
No scene geometry, renderer or geographic dependencies.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates


def exposure(z, dx, dy, sun):
    # Shear the grid so the rays run along rows, then sweep away from the sun.
    sx, sy, sz = sun
    if abs(sy/dy)>abs(sx/dx):
        return exposure(z.T, dy, dx, (sy,sx,sz)).T
    if sx==0: return np.ones_like(z)
    if sx>0: return exposure(z[:,::-1],dx,dy,(-sx,sy,sz))[:,::-1]
    h,w=z.shape
    shift=np.arange(w,dtype='f4')*(sy/sx*dx/dy)
    shift-=shift.min()
    pad=int(np.ceil(shift.max()))+1
    row,col=np.indices((h+pad,w),dtype='f4')
    inclined=map_coordinates(z,[row+shift-pad,col],order=1,cval=-1e4)-col*(sz/sx*dx)
    excess=np.maximum.accumulate(inclined,axis=1)-inclined
    # Slight softness at the terminator; ignore outside the grid.
    shade=np.clip((excess-.45)/3.8,0.,1.)
    return 1.-map_coordinates(shade,[row[:h]+pad-shift,col[:h]],order=1)


def surface(x,y,z,sun):
    dx,dy=float(x[1]-x[0]),float(y[1]-y[0])
    z=np.asarray(z,'f4'); h,w=z.shape
    assert (h,w)==(len(y),len(x)) and dx>0 and dy>0 and np.isfinite(z).all()
    data=np.empty((h,w,9),'f4');data[:,:,0]=x;data[:,:,1]=y[:,None];data[:,:,2]=z
    b,a=np.gradient(z,dy,dx); n=data[:,:,3:6];n[:,:,0]=-a;n[:,:,1]=-b;n[:,:,2]=1
    n/=np.linalg.norm(n,axis=2,keepdims=True)
    data[:,:,6]=exposure(z,dx,dy,sun)
    for i,width in enumerate((6.,25.)):
        data[:,:,7+i]=np.clip((gaussian_filter(z,(width/dy,width/dx))-z)/width,-1.,1.)
    k=np.arange(h*w,dtype='u4').reshape(h,w)[:-1,:-1]
    idx=k[:,:,None]+np.array([0,1,w,1,w+1,w],dtype='u4')
    return data,idx
