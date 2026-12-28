// Displaced plunge pools with a flat reference plane for the mirrored camera.
uniform mat4 vp;
uniform vec2 screen;
uniform bool reflected;
uniform float mirrorScale;
uniform sampler2D banks;
uniform vec3 bankUV;
uniform vec4 impact[12];uniform int nImpact;
float wnoise(vec2 p){return n3(vec3(p,13.45));}
float froth(vec2 p){return .47*wnoise(p)+.29*wnoise(p*2.13+4.)+.16*wnoise(p*4.34)+.08*wnoise(p*9.21);}
vec2 slope(vec2 p){return vec2(wnoise(p),wnoise(p+vec2(13.3,-5.6)))-.5;}
vec3 river(vec3 P,vec3 V,float dist){
 vec2 st=gl_FragCoord.xy/screen;
 float bank=textureLod(banks,.5+(P.xy-bankUV.xy)/bankUV.z,0.).r;
 vec2 drift=vec2(.32,-.94);vec2 p=P.xy-drift*clock*.84;
 vec2 crossflow=vec2(dot(p,drift),dot(p,vec2(-drift.y,drift.x)));
 vec2 twist=slope(P.xy*.21+clock*.07);
 float pixel=max(length(dFdx(P)),length(dFdy(P)));
 float detail=1.-smoothstep(.03,.25,pixel);
 float middle=1.-smoothstep(.12,.67,pixel);
 vec2 waves=.033*slope(crossflow*vec2(.65,.35)+twist*.5);
 waves+=.048*slope(crossflow*vec2(2.9,1.4)-clock*.56+twist*1.1)*middle;
 waves+=.038*slope(crossflow*vec2(9.6,4.9)+clock*2.22+twist*2.)*detail;
 waves+=.019*slope(crossflow*vec2(23.,12.)-clock*1.45)*detail;
 float surf=0.,white=0.,rolling=0.;vec2 run=vec2(0.);
 for(int i=0;i<12;i++){
   if(i>=nImpact)break;
   vec2 dp=P.xy-impact[i].xy-vec2(1.2,0.);float radius=impact[i].w;
   float len=length(dp);vec2 radial=dp/max(len,.01);
   float r=len/radius;float outflow=exp(-.39*r);
   surf+=outflow;
   float pulse=sin(len*4.8-clock*6.+twist.x*4.);
   waves+=radial*outflow*(.027*pulse+.056*twist.y);
   run+=outflow*radial;
   if(r<4.){
     // Follow expanding fronts instead of translating a white disk downstream.
     float s=clock+float(i)*4.189*1.7;
     vec2 dir=radial+.16*twist;
     float adv=len*1.36-3.65*s+twist.y*1.7;
     vec3 roll=vec3(dir*7.+.35*slope(P.xy),adv);
     float stripe=.47*n3(roll)+.28*n3(roll*2.27)+.16*n3(roll*4.63)+.09*n3(roll*9.11);
     rolling=max(rolling,(stripe+.24*(P.z-surfaceZ))*(1.-smoothstep(1.28,3.95,r)));
   }
   float wake=length(dp-drift*min(9.,radius*1.35))/radius;
   white=max(white,.96*exp(-.13*r*r)+.19*exp(-wake*.36)+.08*pulse*outflow);
 }
 float churn=clamp(surf,0.,1.);
 vec2 foamP=p+twist*1.7-run*1.6*sin(clock*1.37)+slope(p*.83)*.74;
 float crest=froth(foamP*1.36),fleck=froth(foamP*4.11+clock*.47);
 float lip=exp(-bank*2.3);
 white+=lip*(.155+.56*crest)+.07*smoothstep(.4,.77,crest);
 float bubbles=smoothstep(.855,1.19,white+.77*crest+.38*fleck)*smoothstep(.06,.42,white);
 bubbles*=.28+.7*smoothstep(.18,.77,fleck);
 waves+=slope(foamP*3.9+clock*.69)*(.08*churn+.036*lip)*middle;
 // Smooth stretches between impacts hold the silhouettes; leave the pools turbulent.
 waves*=mix(.28,1.,smoothstep(.08,.68,churn));
 vec3 face=normalize(nrm);
 float height=P.z-surfaceZ;
 float wavePower=uv.x, collar=uv.y;
 waves+=wavePower*(slope(foamP*6.31-clock*1.9)*.29+face.xy*.28);
 vec3 N=normalize(vec3(waves,1));float angle=clamp(dot(N,V),.0,1.);
 vec3 ray=reflect(-V,N);vec4 shift=vp*vec4(ray.xy,-ray.z,0.);
 vec2 dst=shift.xy/max(shift.w,.3)*.5+.5;
 vec2 proj=.5+mirrorScale*(st-.5+clamp(dst-st,-.11,.11)*smoothstep(.0,.84,bank)*.81);
 vec3 reflection=textureLod(sky,proj,.12+1.05*churn).rgb;
 float f=.115+.867*pow(1.-angle,2.24);
 float open=smoothstep(.0,9.,bank);
 vec3 body=mix(vec3(.006,.025,.028),vec3(.003,.021,.033),open);
 body*=.53+.47*crest+.12*twist.x;
 body+=vec3(.028,.045,.052)*middle*smoothstep(.014,.052,dot(waves,vec2(-.63,.78)));
 body+=vec3(.006,.049,.047)*churn*churn*(.45+crest);
 vec3 c=mix(body,reflection,f);
 c+=vec3(.025,.055,.059)*white*crest;
 float grain=froth(foamP*10.3+height*2.+clock*.8)-.5;
 float seethe=smoothstep(.38,.81,rolling+.035*collar+.59*(fleck-.5)+.38*grain);
 float brake=smoothstep(.24,.61,rolling+.33*(crest-.5));
 float aerated=clamp(.51*brake+.38*collar+.25*wavePower,0.,1.);
 c=mix(c,vec3(.045,.145,.182)*(.58+.69*crest),aerated);
 float whitecap=clamp(mix(bubbles,.36*bubbles+.81*seethe,wavePower)+.12*brake,0.,1.);
 float rim=max(dot(face,normalize(vec3(-.8,-.36,.54))),0.);
 float tintLight=clamp(.57+.45*rim+.21*height+.85*(fleck-.5)+.76*grain,.21,1.65);
 vec3 foam=mix(vec3(.33,.46,.48)*(.56+.63*fleck),vec3(.42,.578,.65)*tintLight,wavePower);
 c=mix(c,foam,whitecap);
 c+=wavePower*vec3(.26,.36,.4)*smoothstep(.46,.92,face.z)*smoothstep(.47,.79,fleck)*max(0.,height);
 c*=1.-.48*exp(-bank*3.2);
 return mix(c,vec3(.136,.180,.22),1.-exp(-max(0.,dist-75.)*.00096));
}
