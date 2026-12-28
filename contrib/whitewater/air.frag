#version 330
// Ashen Reach (Nick, Apache 2.0): keep high air over the town, no valley fog.
in vec2 st;out vec4 colour;uniform mat4 invVP;uniform vec3 eye;
uniform sampler2D depthTex;uniform sampler3D field;uniform float clock;
uniform vec4 hits[12],tips[12]; uniform int streams;
float n(vec3 p){return texture(field,p/64.).r;}
void main(){
 vec4 wh=invVP*vec4(st*2.-1.,texture(depthTex,st).r*2.-1.,1.);
 vec3 delta=wh.xyz/wh.w-eye;float reach=min(length(delta),420.);
 vec3 ray=normalize(delta);float stride=reach/30.;
 float jitter=fract(dot(gl_FragCoord.xy,vec2(.324717957,.75487766)));
 vec3 sum=vec3(0);float tr=1.;
 for(int i=0;i<30;i++){
  vec3 p=eye+ray*(float(i)+jitter)*stride;
  float local=n(p*vec3(.030,.022,.060)+vec3(-clock*.165,0,0));
  float curl=.55*local+.30*n(p*vec3(.066,.049,.116)+vec3(-clock*.26,0,.2))+.15*n(p*.122);
  float veil=exp(-pow(abs(p.z-49.)/19.,2.))*.0011*smoothstep(.38,.65,curl)*smoothstep(23.,45.,p.z);
  vec2 castXY=vec2(p.x+2.31*p.z,p.y+.82*p.z);
  float shaft=smoothstep(.48,.69,n(vec3(castXY*.024+clock*.004,12.))*.73+n(vec3(castXY*.049,21.))*.27);
  float a=1.-exp(-stride*veil*(.66+.78*shaft));
  vec3 fog=mix(vec3(.162,.218,.267),vec3(.50,.39,.278),shaft*.61);
  sum+=tr*a*fog;tr*=1.-a;
 }
 // A thin wind-blown fringe, not a second fog bank. Approximate the optical
 // path across each tapered column, clipped to the scene and to the camera.
 for(int j=0;j<12;j++){
  if(j>=streams)break;
  vec3 h=hits[j].xyz+vec3(1.3,0.,0.);vec3 lift=tips[j].xyz-h;
  vec3 axis=normalize(lift);vec3 radial=ray-dot(ray,axis)*axis;
  float speed=max(.04,length(radial));float t=dot(h-eye,radial)/(speed*speed);
  float z=(eye.z+ray.z*t-h.z)/lift.z;
  if(z<-.14||z>.92||t< -14.||t>reach+14.)continue;
  vec3 p=eye+ray*t;vec2 offset=p.xy-(h.xy+lift.xy*z);
  float r=(1.2+hits[j].w*1.47)*(1.-.63*clamp(z,0.,1.));
  float s=length(offset);if(s>r*2.5)continue;
  vec3 q=p*.38-vec3(clock*.48,0.,clock*.37);
  float wind=.62*n(q)+.25*n(q*2.21)+.13*n(q*4.7);
  float width=r*(.73+.88*wind);offset.x-=r*(wind-.18);
  float k=length(offset)/width;
  float span=width/max(.4,speed);
  float path=max(0.,min(reach,t+span)-max(0.,t-span));
  float density=.021*exp(-1.95*k*k)*(1.-smoothstep(.04,.79,z))*smoothstep(.17,.8,wind);
  float opacity=1.-exp(-path*density);
  sum+=tr*opacity*vec3(.37,.495,.58);tr*=1.-opacity;
 }
 colour=vec4(sum,1.-tr);
}
