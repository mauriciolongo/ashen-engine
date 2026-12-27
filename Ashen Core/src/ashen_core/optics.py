# SPDX-License-Identifier: Apache-2.0
"""Local post-process experiment. Input: linear HDR RGB, positive view depth (metres) in A.
No set, shot, material or asset dependencies. All targets owned by the caller's Renderer.
"""
import moderngl as gl
import math
VS='''#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}'''
HEADER='''#version 330
in vec2 uv;
out vec4 result;
uniform sampler2D source;
uniform float focal, focus, aperture, strength, exposure;
vec2 size=vec2(textureSize(source,0));
const mat2 turn=mat2(-.737369,.67549,-.67549,-.737369);
float hash(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
'''
AO=HEADER+'''
vec3 point(vec2 x){float z=texture(source,x/size).a;return vec3((x-size*.5)/focal,-1.)*z;}
vec3 tangent(vec2 c,vec2 step0,vec3 p){vec3 a=point(c+step0)-p,b=p-point(c-step0);return abs(a.z)<abs(b.z)?a:b;}
void main(){
 vec2 c=gl_FragCoord.xy;vec3 p=point(c);
 vec3 n=normalize(cross(tangent(c,vec2(1,0),p),tangent(c,vec2(0,1),p)));
 float h=hash(c)*6.283185;vec2 dir=vec2(cos(h),sin(h));float ao=0.;
 float radius=clamp(.072*focal/-p.z,8.,110.);
 for(int i=0;i<32;i++){
  dir=turn*dir;float r=(float(i)+.5)/32.;
  vec3 d=point(c+round(dir*(1.5+radius*r*r)))-p;
  float l=length(d)+1.e-5;
  ao+=max(0.,dot(d,n)/l-.065)*(1.-smoothstep(.003,.082,l));
 }
 result=vec4(exp(-strength*ao/32.),0.,0.,1.);
}'''
COMBINE=HEADER+'''
uniform sampler2D ao;
void main(){
 vec4 p=texture(source,uv);float s=0.,w=0.;
 for(int y=-2;y<=2;y++) for(int x=-2;x<=2;x++){
  vec2 v=uv+vec2(x,y)/size;
  float a=1./(1.+abs(texture(source,v).a-p.a)*175./p.a+.25*float(x*x+y*y));
  w+=a;s+=texture(ao,v).r*a;
 }
 result=vec4(p.rgb*s/w,p.a);
}'''
LENS=HEADER+'''
float coc(float z){return min(size.y*.018,aperture*focal*abs(1./max(.025,z)-1./focus));}
void main(){
 vec4 p=texture(source,uv);
 float r=coc(p.a);vec3 col=p.rgb;float wt=1.;
 if(r>.45){
  float phase=hash(gl_FragCoord.xy)*6.283185;
  vec2 dir=vec2(cos(phase),sin(phase));
  for(int i=0;i<80;i++){
   dir=turn*dir;float d=r*sqrt((float(i)+.5)/80.);
   vec4 t=texture(source,uv+d*dir/size);
   float w= t.a>p.a ? 1. : smoothstep(d-.8,d+.8,coc(t.a));
   col+=t.rgb*w;wt+=w;
  }
 }
 result=vec4(col/wt,1.);
}'''
GRADE=HEADER+'''
vec3 glow(float lod){return max(textureLod(source,uv,lod).rgb-.32,vec3(0.));}
void main(){
 vec3 c=textureLod(source,uv,0.).rgb;
 c+=.085*glow(3.)+.15*glow(5.)+.24*glow(6.);
 vec2 p=uv-.5;c*=exposure*(1.04-.93*dot(p,p));
 c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);
 c=pow(clamp(c,0.,1.),vec3(1./2.2));
 result=vec4(c+vec3(.012,.021,.038)*(1.-c)+(hash(gl_FragCoord.xy)-.5)*.006,1.);
}'''
class Optics:
    """Allocate once per Renderer. The calling pass supplies linear HDR and z."""
    def __init__(self, engine, samples):
        self.engine = engine
        ctx, keep = engine.ctx, engine._keep
        size = (engine.width, engine.height)
        if min(size) < 64 or samples not in (1, 2, 4):
            raise ValueError('Use at least 64x64 and 1, 2 or 4 samples')
        # Normal reconstruction from neighboring depths needs full precision.
        color = keep(ctx.texture(size, 4, dtype='f4'))
        color.repeat_x = color.repeat_y = False
        self.hdr = keep(ctx.framebuffer([color]))
        self.buffer = keep(ctx.simple_framebuffer(size, components=4, samples=samples, dtype='f4'))
        self.steps = []
        source = color
        for i, fragment in enumerate((AO, COMBINE, LENS, GRADE)):
            program = keep(ctx.program(vertex_shader=VS, fragment_shader=fragment))
            vao = keep(ctx.vertex_array(program, []))
            if i == 3:
                target = engine.resolved
            else:
                dst = keep(ctx.texture(size, 1 if i == 0 else 4, dtype='f2'))
                dst.repeat_x = dst.repeat_y = False
                target = keep(ctx.framebuffer([dst]))
            self.steps.append((program, vao, source, target))
            if i == 0:
                self.ao = dst
            elif i != 3:
                source = dst

    def finish(self, fov, focus, aperture, strength=3.5, exposure=1.):
        """Vertical FOV in degrees, focus and effective aperture in scene metres."""
        if (not all(map(math.isfinite, (fov, focus, aperture, strength, exposure)))
                or not 1 < fov < 175 or focus <= 0 or min(aperture, strength, exposure) < 0):
            raise ValueError('Invalid lens or grade')
        e = self.engine
        e.ctx.enable_only(0)
        e.ctx.scissor = None
        e.ctx.copy_framebuffer(self.hdr, self.buffer)
        self.ao.use(1)
        settings = dict(source=0, ao=1, focal=.5*e.height/math.tan(math.radians(fov*.5)),
                        focus=focus, aperture=aperture, strength=strength, exposure=exposure)
        for i, (program, vao, source, target) in enumerate(self.steps):
            target.use()
            source.use(0)
            if i == 3:
                source.build_mipmaps(0, 6)
            for key, value in settings.items():
                if key in program:
                    program[key].value = value
            vao.render(vertices=3)
