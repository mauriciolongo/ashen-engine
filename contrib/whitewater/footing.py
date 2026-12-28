"""Bedrock comes first. Fit masonry from the actual sampled contact line up to a walk.
No renderer dependency: Z-up, rim samples run CCW without a duplicated end point.
"""
import numpy as np
from strata import unit, sat


def bedrock(p,n,uv,tint,center,drop,exposure):
    # Preserve the original plateau *behind* the fortification. Below the edge,
    # displace each buttress independently; the lower gorge remains untouched.
    rim=p[0].copy(); ray=unit(rim[:,:2]-center)
    h=uv[:,:,0].copy(); wet=uv[0,:,1]
    # Graded resampling: monotone elevation along every column.
    advance=drop[None,:]*np.maximum(0.,1.-h/31.)**2
    shift=h+advance
    p[:,:,2]=rim[:,2]-shift
    orig=np.sum((p[:,:,:2]-rim[None,:,:2])*ray,axis=2)
    swell=sat(h/(1.05+.64*tint[:,:,1]))
    relief=1.05+1.97*exposure+.92*(tint[:,:,2]-.5)+1.54*(tint[:,:,1]-.5)-1.27*tint[:,:,0]
    lip=(.79+drop*.042)*(1.-wet*.79)
    lip[drop==0]=0.
    projection=lip+swell*(relief*(1.-wet)**2-1.35*wet)
    fac=sat(1.-h/(6.+exposure*4.))
    # Retain the bed elevations on either side of changes in rock height.
    bed=np.stack([np.interp(q,a,b) for q,a,b in zip(shift.T,h.T,orig.T)],axis=1)
    dist=bed*(1.-fac)+projection*fac
    p[:,:,:2]=rim[None,:,:2]+dist[:,:,None]*ray[None,:,:]
    uv[:,:,0]=shift
    dx=np.roll(p,-1,axis=1)-np.roll(p,1,axis=1)
    n[:]=unit(np.cross(np.gradient(p,axis=0),dx))
    assert np.all(np.diff(p[:,:,2],axis=0)<0)
    return rim


def infill(contact,walk,indices):
    """One ruled facing with its lower edge on the surveyed rock, not below it."""
    foot=contact[indices];top=walk[indices];count=len(indices)
    height=top[:,2]-foot[:,2]
    assert np.all(height>0.)
    verts=np.concatenate([foot,top]); i=np.arange(count-1)
    faces=np.stack([i,i+1,i+count,i+count,i+1,i+1+count],axis=-1).reshape(-1,3)
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(top[:,:2],axis=0),axis=1))]
    uv=np.column_stack([np.tile(arc,2),np.r_[np.zeros(count),height]])
    assert np.array_equal(verts[:count],contact[indices])
    return verts,faces,uv
