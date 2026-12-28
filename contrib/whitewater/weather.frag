#version 330
// A high sheet of wind-combed ice above a broken deck of small fair-weather cumulus.
in vec2 st;out vec4 colour; uniform sampler3D field;uniform vec3 sun;
float n(vec3 p){vec3 i=floor(p),f=fract(p);return textureLod(field,(i+f*f*(3.-2.*f)+.5)/64.,0.).r;}
float billow(vec3 p){
 return .49*n(p)+.246*n(p*2.03+15.)+.139*n(p*4.11-7.)+.076*n(p*8.29+3.)+.049*n(p*16.5);}
float density(vec3 p){
 float h=p.z;vec3 q=p*vec3(.85,1.31,1.6)+vec3(2.18,5.51,4.24);q.x-=.48*h;
 float veil=n(q*vec3(.41,.32,0.)+11.);
 float b=billow(q*1.73)+.29*(veil-.5);
 float shape=.592+.055*abs(h-.39)+.29*h*h+.24*(1.-smoothstep(-.04,.22,h));
 return clamp((b-shape)*7.3,0.,1.)*smoothstep(0.,.07,h)*(1.-smoothstep(.66,.95,h));
}
void main(){
 vec2 a=(st-.5)*2.16;float r=dot(a,a);vec3 d=vec3(2.*a,1.-r)/(1.+r);
 float mu=max(0.,dot(d,sun));float el=max(0.,d.z);
 vec3 blue=mix(vec3(.035,.155,.375),vec3(.43,.611,.745),exp(-el*4.6));
 blue+=vec3(.34,.21,.112)*exp(-el*8.)+vec3(1.,.74,.46)*(.21*pow(mu,5.)+.42*pow(mu,30.)+.6*pow(mu,190.));
 vec2 ice=d.xy/(.16+el);ice.y+=.29*ice.x+.077*sin(ice.x*4.3)+.072*n(vec3(ice*3.,4.));
 float silk=billow(vec3(ice*vec2(1.2,8.),12.))*.7+.3*n(vec3(ice*.78,1.));
 blue=mix(blue,vec3(.92,.94,.97),.26*smoothstep(.5,.74,silk)*smoothstep(.02,.3,el));
 float glow=pow(mu,36.);vec3 light=vec3(0);float tr=1.;
 if(el>.025){
   float stepZ=.94/76.;float stride=stepZ/el;
   float jitter=fract(dot(gl_FragCoord.xy,vec2(.75487766,.56984030)));
   for(int i=0;i<76;i++){
     float h=(float(i)+jitter)*stepZ;
     vec3 p=vec3(d.xy*(1.93+h)/el,h);
     float den=density(p);if(den<.001)continue;
     float tau=.055*density(p+sun*.048)+.12*density(p+sun*.145)+.24*density(p+sun*.32)+.38*density(p+sun*.61)+.58*density(p+sun*.94);
     float beam=exp(-tau*7.);float alpha=1.-exp(-den*stride*18.);
     vec3 lit=mix(vec3(.17,.248,.356),vec3(.63,.724,.81),smoothstep(.03,.47,h));
     lit+=vec3(1.,.852,.64)*((.68+glow*1.2)*beam+.17*exp(-tau*1.6));
     light+=lit*tr*alpha; tr*=1.-alpha;if(tr<.008)break;
   }
 }
 vec3 sky=mix(blue,light+tr*blue,smoothstep(.035,.21,el)*exp(-.026/max(.018,el)));
 colour=vec4(sky,tr);
}
