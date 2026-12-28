"""Soundings. The original flight until the lookout; then follow the western channel."""
import numpy as np
from scipy.interpolate import CubicSpline
from reach import route
from reach.passes import PATTERN,Sample
from crags import Coast
# seconds, east, north, height, look east of north, elevation, bank, vertical field
marks=np.array([
[8,1.02,-7,58,-4.4,1.3,0,54.7],
[9.3,0,1,58,-12,-8,3,56],
[10.3,-4,15,54,-23,-24,7,59],
[12,-21,42,29,-34,-36,4,62],
[14,-44,70,-16,-32,-23,-2,64],
[15.6,-62,90,-42,-22,2,-4,64],
[16.8,-73,106,-47.5,-13,21,-3,64],
[18,-79,121,-43,-8,49,-2,67],
[19,-81,134,-34,-5,63,-1,70],
[20,-82,147,-23,7,65,-4,70],
[21,-84,159,-12,43,57,-7,68],
[22,-83,166,-2,92,45,-8,65],
[23,-78,168,7,138,37,-6,63],
[24,-77,164,16,170,32,0,61],
[25,-80,156,22,181,23,3,63],
[26,-82,146,24,162,7,6,65],
[27,-81,134,21,133,-5,7,62],
[28.5,-72,116,13,98,-2,4,59],
[30,-56,98,12,72,14,3,57],
[31.5,-36,83,22,45,26,3,58],
[33,-20,71,44,20,24,2,60],
[34.5,-12,61,67,9,11,1,59],
[36,-9,56,83,5,3,0,57],
[37,-8.5,55,87,4,1,0,56],
])
duration=int(marks[-1,0]); count=duration*30
trajectory=CubicSpline(marks[:,0],marks[:,1:],bc_type=((1,[.1,.44,-.02,.1,.12,0,-.04]),(1,[0,.45,.1,0,0,0,0])))
proof=[239,240,280,299,320,360,401,440,480,505,540,565,590,610,640,660,690,720,740,760,785,805,840,870,900,930,960,990,1020,1050,1109]
class Flight(Coast):
    def programs(self):
        super().programs()
        # Nick's mirrored sky spans 2.4 radians; ease only the back hemisphere
        # to a whole period. Both the sky and its reflection must meet at south.
        def close_sky(src,ray):
            old=f'atan({ray}.x,{ray}.y)/2.4'
            assert src.count(old)==1
            fn='''float longitude(vec3 ray){
                float a=atan(ray.x,ray.y), u=abs(a);
                if(u<1.30)return a/2.4;
                float t=(u-1.30)/(3.14159265-1.30);
                return sign(a)*(1.30/2.4+t*(.45833333+.309*(1.-t)*(1.-t)));
            }\n'''
            if ray=='d':
                # Use a tangent-plane projection for the cloud ceiling; a panorama
                # clamped at the top stretches its last row into radial streaks.
                src=src.replace('float lum=', '''
                    vec2 cap=vec2(.49+clock*.00052,.647)+vec2(.18,-.37)*d.xy;
                    vec3 ceiling=texture(sky,cap).rgb;
                    c=mix(c,ceiling,smoothstep(.49,.735,d.z)*smoothstep(8.,10.,clock));
                    float lum=''')
            return src.replace('#version 330\n','#version 330\n'+fn,1).replace(old,f'longitude({ray})')
        from ranges import HERE
        def pair(name,src,ray):
            vertex=self.paths['shaders/'+name+'.vert'].read_text()
            return self.keep(self.c.program(vertex_shader=vertex,fragment_shader=close_sky(src,ray)))
        self.sky_p=pair('screen',self.paths['shaders/sky.frag'].read_text(),'d')
        self.skyvao=self.keep(self.c.vertex_array(self.sky_p,[]))
        self.world=pair('world',(HERE/'escarpment.frag').read_text(),'ray')
    def samples(self,k):
        if not 0<=k<count:raise ValueError(k)
        return tuple(Sample(max(0.,(k+((i+.5)/8-.5)*.39)/30),x,y) for i,(x,y) in enumerate(PATTERN))
    def camera(self,sample):
        if sample.seconds<=8:return super().camera(sample)
        point=trajectory(sample.seconds)
        self.p=point[:3];az,el,bank=np.radians(point[3:6]);co=np.cos(el)
        self.d=np.array([np.sin(az)*co,np.cos(az)*co,np.sin(el)])
        view=route.view(self.p,self.d,bank)[0]
        proj=route.perspective(point[6],self.w/self.h)
        proj[:2,2]+=np.array([2*sample.dx/self.w,2*sample.dy/self.h])
        self.vp=proj@view;self.inv=np.linalg.inv(self.vp)
