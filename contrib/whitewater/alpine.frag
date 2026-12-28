#version 330
in vec3 P,N,F; uniform vec3 sun,eye; uniform int layer;
uniform sampler3D field; uniform sampler2D stone,joint,bed,seam;
out vec4 colour;
float noiseAt(vec3 p){return texture(field,p/64.).r-.5;}
vec4 tri(sampler2D tex,vec3 p,vec3 w){
 return texture(tex,p.yz)*w.x+texture(tex,p.xz)*w.y+texture(tex,p.xy)*w.z;
}
vec4 detail(sampler2D tex,vec3 p,vec3 w){
 vec4 x=texture(tex,p.yz), y=texture(tex,p.xz), z=texture(tex,p.xy);
 vec3 g=vec3(0.,x.rg-.5)*w.x+vec3(y.r-.5,0.,y.g-.5)*w.y+vec3(z.rg-.5,0.)*w.z;
 return vec4(g*2.,dot(vec3(x.a,y.a,z.a),w));
}
void main(){
 vec3 n=normalize(N),w=pow(abs(n),vec3(3.)); w/=dot(w,vec3(1));
 float d=length(eye-P),s=F.x;
 float drift=noiseAt(P*.030),grain=noiseAt(P*.16),frost=noiseAt(P*.49),scree=noiseAt(P*.8);
 vec3 q=P+vec3(.18*P.z,0.,-.29*P.x+.11*P.y)+vec3(drift,grain,drift)*vec3(7.,3.,7.);
 vec3 a=q/vec3(107.,111.,125.),b=q/vec3(62.,80.,34.)+vec3(.2,.6,.31);
 vec4 col=tri(stone,a,w), strata=tri(bed,b,w),r=detail(joint,a,w),u=detail(seam,b,w);
 float relief=(r.a-.39)*1.55+(u.a-.23)*.52;
 vec3 slope=r.xyz*1.38+u.xyz*.67;
 vec3 normal=normalize(n+slope-dot(n,slope)*n);
 float ledge=clamp(.72*n.z+.28*normal.z,0.,1.);
 float cold=P.z+35.*drift+18.*grain+11.*frost+6.*scree-26.*relief+32.*F.y+20.*F.z;
 float snow=smoothstep(113.,165.,cold)*smoothstep(.26,.43,ledge+.25*F.y+.21*grain+.24*frost-.46*relief+max(0.,cold-164.)*.00245);
 float moss=(1.-smoothstep(63.,132.,cold))*smoothstep(.43,.8,ledge+grain*.4);
 float rock=clamp(.116+.52*col.g+.28*strata.g+.27*relief+.094*drift,.16,.62);
 vec3 albedo=mix(rock*vec3(.96,.965,1.),vec3(.19,.225,.173)*(.96+grain*.46+scree*.73),moss);
 albedo=mix(albedo,vec3(.86,.91,.97),snow);
 normal=normalize(mix(normal,n,snow*.76));
 float lam=max(0.,dot(normal,sun));
 float openness=clamp(.84-.48*F.z-.36*F.y,.32,1.);
 float sunbreak=smoothstep(70.,236.,P.z+drift*22.-F.z*35.);
 float beam=s*lam*(.186+.814*sunbreak);
 vec3 bounce=vec3(.198,.27,.395)*openness*(.5+.5*ledge);
 vec3 lit=pow(albedo,vec3(2.2))*(bounce+vec3(2.66,1.47,.62)*beam);
 lit+=vec3(.93,.62,.4)*beam*pow(max(0.,dot(reflect(-sun,normal),normalize(eye-P))),8.)*(1.-.5*(col.a+strata.a))*.24;
 if(layer==3)lit=vec3(.009,.018,.016)*(.5+F.y)*(.75+.6*s);
 float low=exp(-max(0.,P.z+8.+drift*19.+grain*8.)*.013);
 float band=exp(-pow(abs(P.z-68.+drift*35.+grain*12.)/23.,2.))*(.28+.47*noiseAt(P*vec3(.009,.019,.042)));
 float depth=max(d-120.,0.)*(.00046+low*.0018)+band;
 if(layer==0||layer==3)depth*=.66-.24*smoothstep(43.,91.,P.z)+.13*drift;
 float haze=1.-exp(-depth-(layer==2?.80:0.));
 vec3 air=mix(vec3(.148,.223,.318),vec3(.346,.344,.343),smoothstep(.14,.74,dot(normalize(P-eye),sun)));
 air+=vec3(.104,.101,.095)*band;
 if(layer==2) air+=vec3(.089,.092,.102);
 colour=vec4(mix(lit,air,haze),1.);
}
