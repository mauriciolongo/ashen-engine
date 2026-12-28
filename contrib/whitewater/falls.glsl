// The broad flow splits into faster streaks and wind-blown drops on the long descent.
uniform bool veil;
vec4 cascade(vec3 P,vec2 uv,float dist){
 float t=uv.y,x=uv.x;float y=pow(max(.0001,t),.775)-clock*(veil?.166:.224);
 float w=smoothstep(.02,.7,t);
 float bend=n3(vec3(x*5.,y*31.,P.y*.12-clock*.56))-.5;
 float drift=n3(vec3(P.x*.41,clock*.71,t*19.))- .5;
 float u=x+(bend*.115+drift*.132)*w+.021*sin(y*89.+x*5.);
 float clump=n3(vec3(u*12.,y*46.,P.x*.29))*.5+n3(vec3(u*27.,y*107.,P.y*.2))*.32+n3(vec3(u*62.,y*221.,P.x*.38))*.18;
 float strand=.54*n3(vec3(u*41.,y*29.,P.x*.14))+.26*n3(vec3(u*91.,y*70.,P.x*.2))+.2*n3(vec3(u*181.,y*143.,P.y*.11));
 float split=n3(vec3(u*10.1,t*5.94-clock*.53,P.x*.13));
 float water=.52*clump+.24*strand+.24*split;
 float edge=smoothstep(.0,.22,min(x,1.-x))*smoothstep(.012,.18,min(u,1.-u)+.49*(water-.5));
 float opacity=edge*smoothstep(.18+.229*w,.615+.04*w,water)*(.93-.35*t*t);
 float value=smoothstep(.2,.75,.53*strand+.2*water+.27*clump);
 vec3 lit=mix(vec3(.075,.165,.20),vec3(.78,.9,.94),value);
 lit+=vec3(.16,.14,.122)*smoothstep(.51,.81,strand)*(.55+.46*sin(x*19.+bend));
 if(veil){opacity=edge*(.06+.28*t)*smoothstep(.28,.74,clump);lit=vec3(.62,.74,.84);}
 lit=mix(lit,vec3(.16,.236,.288),1.-exp(-dist*.004));
 return vec4(lit,opacity);
}
