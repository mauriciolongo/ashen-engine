// The falling sheet drives a depressed core, an overturning collar, and
// dispersing wave packets. Positions in metres, time in seconds.
uniform sampler3D field;
uniform vec4 impact[12];uniform int nImpact;
float current(vec3 p){return textureLod(field,p*(1./64.),0.).r-.5;}
float pool(vec2 xy,vec4 hit, float seed){
 vec2 p=xy-hit.xy-vec2(1.2,0.);
 float R=hit.w,s=clamp(R*.31,.54,1.14),d=length(p);
 vec2 dir=p/max(.07,d);
 float t=clock+seed*1.7;
 float fold=current(vec3(p*.51,t*.85+seed));
 float warp=current(vec3(p*1.08+seed,t*1.43));
 float path=d+.96*fold+.42*warp+.31*sin(dot(dir,vec2(4.,7.))+t*.84);
 float r=path/R;
 float core=1.-smoothstep(.08,1.05,r);
 float shoulder=smoothstep(.14,.84,r)*(1.-smoothstep(.87,1.91,r));
 float run=1.-smoothstep(.7,3.85,r);
 float interval=path*2.93-5.66*t+seed+.75*sin(1.21*t+dir.y*5.);
 float roll=sin(interval)+.27*sin(2.*interval-.83);
 float chop=sin(path*5.38-7.34*t+dir.x*7.4+warp*2.65);
 float advect=path*1.42-t*3.85;
 vec3 flow=vec3(dir*5.3+seed,advect);
 float boiling=current(flow)+.6*current(flow*1.76+7.);
 float froth=current(vec3(p*3.98-dir*1.5,t*4.6));
 float spout=smoothstep(-.11,.65,boiling+.4*warp+.29*froth);
 float lift=shoulder*(.09+.62*spout+.09*roll)-.12*core;
 lift+=run*(.109*roll+.066*chop+.24*boiling+.18*warp+.26*froth);
 return lift*s;
}
void disturb(inout vec3 pt, out vec3 normal, out vec2 energy){
 float h=0.;vec2 grad=vec2(0.);energy=vec2(0.);
 for(int i=0;i<12;i++){
  if(i>=nImpact)break;
  vec4 hit=impact[i];float r=length(pt.xy-hit.xy-vec2(1.2,0.))/hit.w;
  if(r>4.7)continue;
  float seed=float(i)*4.189;vec2 stepX=vec2(.075,0.);
  h+=pool(pt.xy,hit,seed);
  grad.x+=pool(pt.xy+stepX,hit,seed)-pool(pt.xy-stepX,hit,seed);
  grad.y+=pool(pt.xy+stepX.yx,hit,seed)-pool(pt.xy-stepX.yx,hit,seed);
  energy.x=max(energy.x,1.-smoothstep(.65,3.7,r));
  energy.y=max(energy.y,1.-smoothstep(.7,1.57,r));
 }
 pt.z+=h;normal=normalize(vec3(-grad,.15));
}
