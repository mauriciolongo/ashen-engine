"""Soundings: high air and the river. Local extension of Ashen Reach rc6 by Nick.
The water plane is drawn last in the opaque pass. Its reflection sees a wider
frustum and the same time, rocks, shadow maps, sky and ribbons as the camera.
"""
from traverse import Flight
from ranges import HERE
from reach.passes import matrix,fingerprint
from scipy.ndimage import distance_transform_edt
import numpy as np
import moderngl as gl


def shoreline(mesh, z, center, span, size=2048):
    # Slice the final deformed surface, not an approximation from island radii.
    tri=mesh.reshape(-1,3,12)
    h=tri[:,:,2]
    tri=tri[(h.min(1)<=z)&(h.max(1)>z)&(tri[:,0,8]<21),:,:3]
    a,b=tri,np.roll(tri,1,axis=1)
    ok=(a[:,:,2]<=z)!=(b[:,:,2]<=z)
    a,b=a[ok],b[ok]
    xy=a[:,:2]+(b-a)[:,:2]*((z-a[:,2:3])/(b-a)[:,2:3])
    seg=((xy-center)*(size/span)+size*.5-.5).reshape(-1,2,2)
    shore=np.ones((size,size),bool)
    u,v=seg[:,0],seg[:,1]
    n=np.ceil(np.max(abs(u-v),axis=1)*1.7).astype(int)+1
    for i in range(n.max()+1):
        use=n>=i
        x,y=np.rint(u[use]+(v[use]-u[use])*(i/n[use,None])).astype(int).T
        valid=(x>=0)&(x<size)&(y>=0)&(y<size)
        shore[y[valid],x[valid]]=False
    return (distance_transform_edt(shore)*span/size).astype('f2')

class Weather(Flight):
    def programs(self):
        super().programs()
        def pair(v,f):
            return self.keep(self.c.program(vertex_shader=self.paths['shaders/'+v+'.vert'].read_text(),fragment_shader=f))
        def screen(name):
            p=pair('screen',(HERE/name).read_text());return p,self.keep(self.c.vertex_array(p,[]))
        self.bake,self.baker=screen('weather.frag')
        self.sky_p,self.skyvao=screen('sky.frag')
        self.vol,self.volvao=screen('volume.frag')
        self.air_p,self.airvao=screen('air.frag')
        self.air_p['depthTex'],self.air_p['field']=7,6
        frag=(HERE/'escarpment.frag').read_text()
        frag=frag.replace('void main(){',(HERE/'river.glsl').read_text()+'\n'+(HERE/'falls.glsl').read_text()+'\nvoid main(){')
        frag=frag.replace('colour=vec4(mix(lit,air,min(.93,haze)),alpha);','if(reflected && pos.z<surfaceZ)discard; colour=vec4(mix(lit,air,min(.93,haze)),alpha);')
        a=frag.index('float rip=');b=frag.index('}else if(m>=21)',a)
        frag=frag[:a]+'''colour=vec4(river(pos,V,dist),1);return;
 }else if(m==15){if(reflected && pos.z<surfaceZ)discard;colour=cascade(pos,uv,dist);return;
 '''+frag[b:]
        # Do not discard below the water line until AFTER the rock normal derivatives.
        vert=self.paths['shaders/world.vert'].read_text().replace('void main(){','uniform bool veil;void main(){')
        vert=vert.replace('if(material>=21)', '''if(material==15 && veil){
            float s=uv.y;pos.xy+=s*vec2(.38+.68*sin(uv.x*14.+s*13.-clock*2.1),.43*cos(uv.x*24.+s*9.-clock*1.9));
        }
        if(material>=21)''')
        vert=vert.replace('void main(){',(HERE/'plunge.glsl').read_text()+'\nvoid main(){').replace('if(material==15){','if(material==14)disturb(pos,nrm,uv);\n if(material==15){')
        self.world=self.keep(self.c.program(vertex_shader=vert,fragment_shader=frag))
        self.drops=self.keep(self.c.program(vertex_shader=(HERE/'drops.vert').read_text(),fragment_shader=(HERE/'drops.frag').read_text()))
    def geometry(self):
        super().geometry()
        # Western ledge flares by 12 m near the foot. Carry the outflow clear of it.
        west=self.ribbons[:,0]<-90.
        assert west.sum()==len(self.ribbons)//6
        launch=np.array([12.2,-3.7],dtype='f4')
        self.ribbons[west,:2]+=self.ribbons[west,7:8]**.81*launch
        self.spray[-1,:2]+=launch
        self.report.update(fall=fingerprint(self.ribbons),spray=self.spray.tolist())
    def upload(self):
        surface=self.opaque[self.opaque[:,8]==14]
        assert len(surface)==6 and np.all(self.opaque[-6:,8]==14)
        self.z=float(surface[0,2]);assert np.all(surface[:,2]==self.z)
        center=(0.,70.); span=400.
        field=shoreline(self.opaque,self.z,center,span)
        self.coast=self.keep(self.c.texture(field.shape,1,field.tobytes(),dtype='f2'))
        self.coast.repeat_x=self.coast.repeat_y=False
        self.world['bankUV']=(*center,span)
        self.world['surfaceZ']=self.z
        self.world['banks']=7
        hits=np.zeros((12,4),'f4');hits[:len(self.spray)]=self.spray
        self.world['impact'].write(hits.tobytes()); self.world['nImpact']=len(self.spray)
        self.air_p['hits'].write(hits.tobytes()); self.air_p['streams']=len(self.spray)
        # Fit each column of drifting spray to the actual throw of its parent stream.
        tips=np.zeros_like(hits)
        for i,r in enumerate(self.ribbons.reshape(len(self.spray),-1,12)):
            tips[i,:3]=r[r[:,7]==0,:3].mean(0)
        self.air_p['tips'].write(tips.tobytes())
        self.drops['hits'].write(hits.tobytes());self.drops['level']=self.z
        self.build_breakers(surface)
        super().upload()
    def build_breakers(self,surface):
        # One sheet; never stack a displaced crest on a still water plane. Sample
        # at 8 cm near the hits. Beyond the runout the grid returns to level.
        def knots(dim):
            lo,hi=surface[:,dim].min(),surface[:,dim].max()
            c=self.spray[:,dim]+(1.2 if dim==0 else 0.)
            axis=np.arange(np.floor((c-4.8*self.spray[:,3]).min()),np.ceil((c+4.8*self.spray[:,3]).max()),.08)
            use=(np.abs(axis[:,None]-c)<self.spray[:,3]*4.8).any(axis=1)
            return np.r_[lo,axis[use],hi]
        x,y=knots(0),knots(1);w=len(x)
        xyz=np.empty((len(y),w,4),'f4');xyz[:,:,0]=x;xyz[:,:,1]=y[:,None];xyz[:,:,2:]=[self.z,14.]
        i=np.arange(w*len(y),dtype='u4').reshape(len(y),w)[:-1,:-1].reshape(-1,1)
        idx=i+np.array([0,1,w,1,w+1,w],'u4')
        def buf(a):return self.keep(self.c.buffer(a.tobytes()))
        self.poolvao=self.keep(self.c.vertex_array(self.world,[(buf(xyz),'3f 1f','in_pos','in_mat')],buf(idx),skip_errors=True))
        rng=np.random.default_rng(8612);fans=[]
        for j,(_,_,_,width) in enumerate(self.spray):
            n=int(104*width);groups=rng.random((n,4));groups[:,0]=j;groups[:,2]*=2*np.pi
            group=np.repeat(groups,16,axis=0);scatter=rng.random(group.shape);scatter[:,[0,2]]-=.5
            fans.append(np.hstack([group,scatter]))
        cloud=np.concatenate(fans).astype('f4')
        self.dropvao=self.keep(self.c.vertex_array(self.drops,[(buf(cloud),'4f 4f','groupData','dropData')]))
        self.report.update(pool_grid=[w,len(y)],droplets=len(cloud))
    def ranges(self):
        super().ranges()
        c=self.c
        # Stereographic cloud dome; tile the one-off volume integration for laptop GPUs.
        dim=3072
        self.dome=self.keep(c.texture((dim,dim),4,dtype='f2'))
        self.dome.repeat_x=self.dome.repeat_y=False
        target=self.keep(c.framebuffer([self.dome]));target.use()
        c.disable(gl.BLEND|gl.DEPTH_TEST);self.field.use(6);self.bake['field']=6;self.bake['sun']=tuple(self.sun)
        for y in range(0,dim,256):
            c.scissor=(0,y,dim,256);self.baker.render(vertices=3)
        c.scissor=None
        self.dome.build_mipmaps();self.maps[3]=self.dome
        self.sky_p['sun']=tuple(self.sun)
        resolution=(1152,648)
        self.mirror=self.keep(c.texture(resolution,4,dtype='f2'))
        self.mirror.repeat_x=self.mirror.repeat_y=False
        self.glass=self.keep(c.framebuffer([self.mirror],self.keep(c.depth_renderbuffer(resolution))))
        self.glass.use();self.glass.clear();self.mirror.build_mipmaps()
        self.world['mirrorScale']=.78
        self.out.use()
    def surfaces(self,sample):
        c=self.c; w=self.world
        for i,tex in enumerate(self.rocks):tex.use(11+i)
        self.types.use(15);self.coast.use(7)
        # Reflection is needed only if the viewport includes a downward ray.
        bottom=self.inv@np.array([[-1,1,-1,1],[-1,-1,1,1],[0]*4,[1]*4])
        visible=np.min(bottom[2]/bottom[3])<self.p[2]
        if visible:
            self.glass.use();self.glass.clear(0,0,0,1,depth=1)
            mirror=np.eye(4);mirror[2,2]=-1;mirror[2,3]=2*self.z
            view=self.vp@mirror;view[:2]*=.78
            eye=self.p.copy();eye[2]=2*self.z-eye[2]
            matrix(self.sky_p,'invVP',np.linalg.inv(view));self.sky_p['eye']=tuple(eye)
            self.skyvao.render(vertices=3)
            c.enable(gl.DEPTH_TEST);c.depth_func='<='
            w['reflected']=True;w['eye']=tuple(eye);w['clock']=sample.seconds
            matrix(w,'vp',view)
            self.vao.render(first=self.start,vertices=self.vao.vertices-self.start-6)
            c.enable(gl.BLEND);c.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
            self.glass.depth_mask=False;self.fallvao.render();self.glass.depth_mask=True
            c.disable(gl.BLEND);self.scene.use();self.mirror.build_mipmaps()
        w['reflected']=False; self.mirror.use(3);w['screen']=self.out.size
        super().surfaces(sample)
        self.draw_pool=visible
        if visible:self.poolvao.render()
    def waterfalls(self,sample):
        # Fine spindrift separates from the main sheet on the long drop.
        self.world['veil']=True;super().waterfalls(sample)
        self.world['veil']=False;super().waterfalls(sample)
        if self.draw_pool:
            matrix(self.drops,'vp',self.vp);self.drops['clock']=sample.seconds
            self.drops['pixels']=self.h*.5*float(np.linalg.norm(self.vp[1,:3]))
            self.c.enable(gl.PROGRAM_POINT_SIZE)
            self.scene.depth_mask=False;self.dropvao.render(mode=gl.POINTS);self.scene.depth_mask=True
