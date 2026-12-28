#version 330
// Based on world.frag, Ashen Reach by Nick, Apache 2.0. Added weathered escarpment material 17.
uniform sampler2D stoneMap, jointMap, bedMap, seamMap;
uniform sampler2DArray veins;
vec4 family(int i,vec3 p,vec3 w){
 vec4 a=texture(veins,vec3(p.yz,i)),b=texture(veins,vec3(p.xz,i)),c=texture(veins,vec3(p.xy,i));
 if(i%2==0)return a*w.x+b*w.y+c*w.z;
 vec3 v=vec3(0.,a.rg-.5)*w.x+vec3(b.r-.5,0.,b.g-.5)*w.y+vec3(c.rg-.5,0.)*w.z;
 return vec4(v*2.,dot(w,vec3(a.a,b.a,c.a)));
}
in float skyVisibility;in vec3 pos,nrm,tint; in vec2 uv; flat in int material;
uniform vec3 eye,sun; uniform float clock, surfaceZ;
uniform sampler2D masonry,cliff,facades,sky,shadowFar,shadowNear;
uniform sampler3D field;
uniform sampler2D slates,paving,leaves;
uniform mat4 lightFar,lightNear;
uniform vec4 fires[24]; uniform int fireCount;
out vec4 colour;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n3(vec3 p){return texture(field,p/64.).r;}
vec3 skyCol(vec3 ray){
 float u=.50+atan(ray.x,ray.y)/2.4+clock*.00052;
 float v=clamp(.15+asin(clamp(ray.z,-1.,1.))/.99,.018,.985);
 u=1.-abs(mod(u,2.)-1.);return pow(texture(sky,vec2(u,v)).rgb,vec3(2.2))*1.35;
}
float lookup(sampler2D sm,vec4 l,float bias,float soft){
 vec3 p=l.xyz/l.w*.5+.5; if(any(lessThan(p,vec3(.001)))||any(greaterThan(p,vec3(.999))))return 1.;
 float sum=0.;vec2 texel=soft/vec2(textureSize(sm,0));
 for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++)sum+=step(p.z-bias,texture(sm,p.xy+vec2(i,j)*texel).r);
 return sum/9.;
}
vec3 triMap(sampler2D tex,vec3 p,vec3 n){
 vec3 w=pow(abs(n),vec3(5.));w/=max(.001,w.x+w.y+w.z);
 return texture(tex,p.yz).rgb*w.x+texture(tex,p.xz).rgb*w.y+texture(tex,p.xy).rgb*w.z;
}
vec4 stratum(sampler2D tex,vec3 p,vec3 w){
 return texture(tex,p.yz)*w.x+texture(tex,p.xz)*w.y+texture(tex,p.xy)*w.z;
}
vec4 relief(sampler2D tex,vec3 p,vec3 w){
 vec4 x=texture(tex,p.yz),y=texture(tex,p.xz),z=texture(tex,p.xy);
 vec3 v=vec3(0.,x.rg-.5)*w.x+vec3(y.r-.5,0.,y.g-.5)*w.y+vec3(z.rg-.5,0.)*w.z;
 return vec4(2.*v,dot(w,vec3(x.a,y.a,z.a)));
}
// Map course offsets and block variation to the actual twelve rows of ashlar.
float salt(vec2 id){vec3 p=fract(id.xyx*vec3(.1031,.103,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
vec3 course(vec2 st){
 const float limits[12]=float[12](116.,235.,346.,464.,566.,674.,783.,878.,974.,1060.,1156.,1254.);
 const vec4 seams[12]=vec4[12](vec4(368,510,956,1254),vec4(187,590,876,1030),vec4(375,710,1120,1254),vec4(250,559,822,1007),vec4(290,724,883,1254),vec4(204,405,847,986),vec4(248,449,795,957),vec4(283,550,799,1010),vec4(340,713,1014,1254),vec4(221,490,845,1170),vec4(117,298,553,936),vec4(275,450,778,899));
 float y=fract(-st.y)*1254.;int k=0;for(int j=0;j<11;j++)if(y>=limits[j])k++;
 float row=floor(-st.y)*12.+float(k);
 float x=st.x+salt(vec2(15.,row));
 float key=5.*floor(x)+dot(step(seams[k],vec4(1254.*fract(x))),vec4(1));
 float stone=salt(vec2(key,row))-.5;
 vec3 base=textureGrad(masonry,vec2(x,st.y),dFdx(st),dFdy(st)).rgb;
 return base*(1.+stone*vec3(.27,.26,.22))*mix(vec3(.94,.975,1.06),vec3(1.04,1.,.92),salt(vec2(key+153.,row)));
}
void main(){
 vec3 V=normalize(eye-pos),N=normalize(nrm);
 if(dot(N,V)<0.)N=-N;
 float dist=length(eye-pos),mottle=n3(pos*.18)*.7+n3(pos*.72)*.3;
 vec3 tex=vec3(.6),light=vec3(1); int m=material;float spec=.0;
 if(m==0||m==1||m==16){
   tex=triMap(masonry,pos/(m==1?2.4:4.4),N);
   tex*=m==1?vec3(1.19,1.12,.98):vec3(1.02,.99,.97);
   if(m==16 || (m==0 && N.z>.95 && pos.y<.4 && abs(pos.z-54.)<.04))tex=texture(paving,pos.xy/4.6).rgb*.87;
   else if(m==1)tex=mix(tex,vec3(dot(tex,vec3(.27,.52,.21))),.39)*.92;
 }else if(m>=8&&m<=11){
   vec2 cell=vec2((m==9||m==11)?1.:0.,m<=9?1.:0.);
   tex=texture(facades,(cell+clamp(uv,.006,.994))*.5).rgb;
   tex*=vec3(1.04,1.0,.94);
 }else if(m==2){
   vec2 st=abs(N.y)>abs(N.x)?pos.xz:pos.yz;
   float row=floor(st.y/.235);vec2 u=vec2(st.x/.46+.5*mod(row,2.),st.y/.235);
   float mm=clamp(max(fwidth(u.x),fwidth(u.y)),0.,1.);
   float edge=smoothstep(.02,.14,fract(u.y))*smoothstep(.01,.09,fract(u.x));
   tex=vec3(.245,.278,.285)*(.78+.29*mottle)*mix((.79+.23*edge)*(.82+.29*hash(floor(u))),1.,mm);
   tex=texture(slates,st/vec2(4.8,3.6)).rgb*vec3(.69,.74,.82);
   spec=.065;
 }else if(m==18){
   // The wet line and stains are measured from the actual stone/mortar junction.
   vec3 block=course(vec2(uv.x,pos.z)/4.35);
   float joint=smoothstep(.03,1.36,uv.y+.58*(mottle-.53));
   float damp=n3(pos*vec3(.46,.46,.048));
   tex=block*vec3(.985,.965,.931)*(.68+.32*joint)*(.78+.27*mottle+.084*damp);
   tex=mix(tex,tex*vec3(.58,.65,.38),smoothstep(.42,.76,damp)*(1.-smoothstep(.08,3.8,uv.y)));
 }else if(m==17){
   vec3 facet=normalize(cross(dFdx(pos),dFdy(pos)));
   N=normalize(mix(N,facet,.33));
   vec3 w=pow(abs(N),vec3(3.));w/=dot(w,vec3(1));
   float fold=n3(pos*.088)-.5,slip=n3(pos*.39)-.5,grit=n3(pos*1.36)-.5;
   vec3 q=pos+vec3(.13*pos.z,.21*pos.z,.16*pos.x-.062*pos.y)+vec3(fold,slip,fold)*vec3(1.7,.72,1.3);
   // Slowly dipping, interrupted limestone, shale and ochre seams; stable world coordinates.
   float fault=n3(pos*vec3(.031,.039,.009)+11.)-.5;
   float dip=pos.z+.149*pos.x-.071*pos.y+3.6*fault+fold*.83+slip*.18;
   vec3 beds=vec3(pos.xy,dip);
   float bed=n3(beds*vec3(.024,.021,.205)+7.);
   float clay=n3(beds*vec3(.063,.046,.39)+13.);
   float oxide=smoothstep(.53,.76,.51*clay+.29*bed+.2*tint.y+.15*slip);
   float seam=smoothstep(.57,.8,n3(beds*vec3(.071,.086,1.23)+.02*grit))*(.35+.65*clay);
   float shaly=smoothstep(.43,.68,1.-bed+.13*slip+.06*grit);
   vec3 A=q/vec3(14.8,15.7,24.5)+fault*.13,B=beds/vec3(13.2,14.6,4.21)+.11;
   B.z+=.06*slip+.016*grit;
   vec4 c=stratum(stoneMap,A,w),e=stratum(bedMap,B,w),r=relief(jointMap,A,w),u=relief(seamMap,B,w);
   float chips=r.a-.39+.42*(u.a-.23);
   float shelf=uv.x, wet=uv.y;
   float water=n3(pos*vec3(.47,.47,.032)+fold*.25)*.66+n3(pos*vec3(1.66,1.66,.12))*.34;
   float streak=smoothstep(.56,.79,water+.12*(tint.y-.5)-.26*chips);
   float level=q.z*.83+.14*slip;
   float vein=seam*smoothstep(.39,.59,mottle+.17*grit);
   float value=.135+.54*c.g+.25*e.g+.28*chips+.061*fold+.066*grit+.054*(tint.z-.5);
   tex=vec3(1.035,1.,.955)*value+vec3(.085,.068,.042)*vein;
   tex*=mix(vec3(1.06,.99,.88),vec3(.85,.94,1.03),smoothstep(.27,.76,tint.y+.3*slip));
   // Fracture and weathering histories: old dark beds, light cuts, cracked blocks and washed gullies.
   float mineral=.56*n3(q*vec3(.043,.046,.15)+.08*slip)+.44*bed;
   vec4 a0=family(0,q/vec3(8.9,11.,12.2),w),a1=family(1,q/vec3(8.9,11.,12.2),w);
   vec4 d0=family(2,q/vec3(21.,17.,13.),w),d1=family(3,q/vec3(21.,17.,13.),w);
   vec4 b0=family(4,q/vec3(6.7,7.2,9.),w),b1=family(5,q/vec3(6.7,7.2,9.),w);
   vec4 f0=family(6,pos/vec3(7.,7.,16.),w),f1=family(7,pos/vec3(7.,7.,16.),w);
   float dark=smoothstep(.56,.71,1.-mineral+.19*fold+.16*tint.x);
   float fresh=smoothstep(.59,.75,mineral+.18*slip+.21*chips+.12*abs(facet.z));
   float cracked=smoothstep(.61,.77,tint.z+slip*.16+.22*tint.x);
   float washed=smoothstep(.21,.83,wet+streak*.29);
   tex=mix(tex,vec3(.91,.97,1.04)*(.104+d0.g*1.18+.28*(d1.a-.35)),.86*dark);
   tex=mix(tex,vec3(1.01,.985,.951)*(.145+a0.g*.63+.28*(a1.a-.1)),.79*fresh);
   tex=mix(tex,vec3(.985,.918,.83)*(.025+b0.g*.69+.6*(b1.a-.08)),.69*cracked);
   tex=mix(tex,vec3(.89,.96,1.)*(.07+.53*f0.g+.26*(f1.a-.27)),washed*.87);
   vec3 g0=mix(mix(mix(mix(r.xyz*.77+u.xyz*.38,d1.xyz,dark),a1.xyz,fresh),b1.xyz,cracked),f1.xyz*.59,washed);
   float rough=mix(mix(mix(mix(.5*(c.a+e.a),d0.a,dark),a0.a,fresh),b0.a,cracked),f0.a,washed);
   // Local mineralisation follows the strata; oxidation is weaker where spray washes the face.
   tex*=mix(vec3(1.07,1.04,1.01),vec3(.75,.84,.935),shaly*.87);
   tex*=mix(vec3(1.),vec3(1.115,.976,.833),oxide*(1.-washed)*(.96-.36*cracked));
   tex+=vec3(.058,.055,.049)*seam*(.43+fresh);
   tex*=1.+.17*(clay-.5)+.24*(e.g-.32)+.11*grit;
   g0+=u.xyz*(.17+.52*shaly)+r.xyz*.21;
   float soil=(1.-smoothstep(0.,3.1,shelf+fold*4.+slip*1.6));
   float keep=smoothstep(.09,.67,N.z+.36*slip+.41*grit-.39*chips+.25*soil);
   float moss=clamp(soil*.35+keep*smoothstep(.32,.66,mottle+.21*wet+.33*slip)+.48*streak*wet,0.,1.);
   tex=mix(tex,vec3(.19,.207,.107)*(.83+.68*mottle+.48*grit),moss);
   tex*=1.-.31*streak-.29*wet;tex*=1.-.41*tint.r;
   spec=(1.-rough)*.16+wet*.105+streak*.025;
   N=normalize(N+(g0-N*dot(N,g0))*(1.-.5*moss));
 }else if(m==3||m==12||m==4){
   vec3 a=triMap(cliff,pos/(m==12?33.:9.6),N),b=triMap(cliff,pos*.032+vec3(.36,1.1,.04),N);
   tex=a*(.65+.61*b)*(m==12?vec3(.94,.99,1.04):vec3(.86,.89,.90));
   float patches=n3(pos*.085)*.59+n3(pos*.31)*.29+n3(pos*1.3)*.12;
   float moss=smoothstep(.29,.68,N.z+patches*.53-.26)*smoothstep(.36,.58,patches);
   tex=mix(tex,tex*vec3(.83,.82,.46),moss*.84);
   if(m==4)tex=mix(tex,vec3(.34,.325,.205)*(.52+patches*.94),.50);
   if(m==12){
     float snow=smoothstep(140.,247.,pos.z+n3(pos*.09)*26.+N.z*36.)*smoothstep(.05,.72,N.z+(patches-.51)*2.8);
     tex=mix(tex,vec3(.81,.83,.83),snow*.88);
   }
 }else if(m==5)tex=vec3(.23,.162,.102)*(.8+.3*mottle);
 else if(m==6){tex=vec3(.57,.405,.202);spec=.39;}
 else if(m==7)tex=vec3(.070,.078,.074);
 else if(m==13||m==19){
    tex=(m==13?vec3(.14,.215,.175):vec3(.35,.329,.196))*(.66+.6*mottle);
 }else if(m==14){
   float rip=n3(pos*vec3(.22,.9,1)+vec3(0,clock*.3,0));
   vec3 wn=normalize(vec3((rip-.5)*.19,(n3(pos*.38+clock*.38)-.5)*.21,1));
   vec3 refl=skyCol(reflect(-V,wn));float fr=pow(1.-max(dot(wn,V),0.),3.);
   vec3 water=mix(vec3(.028,.072,.088),refl,.07+.24*fr);
   colour=vec4(mix(water,vec3(.14,.19,.23),1.-exp(-dist*.006)),1);return;
 }else if(m==15){
   float a=n3(vec3(uv.x*24.,uv.y*5.-clock*3.9,pos.x*.17))*.66+n3(vec3(uv.x*69.,uv.y*13.-clock*7.5,pos.y*.2))*.34;
   float edge=smoothstep(0.,.20,min(uv.x,1.-uv.x)+(a-.5)*.18);
   if(edge<.008)discard;
   tex=mix(vec3(.40,.53,.55),vec3(.83,.86,.82),smoothstep(.34,.69,a)*edge);
 }else if(m>=21){
   int id=m-21;vec2 cell=vec2(id%2,id<2?1:0);
   vec2 lu=clamp(uv,vec2(.006,.012),vec2(.994,.985));
   if(id<2)lu.y=lu.y*1.043-.046;
   vec4 leaf=texture(leaves,(cell+lu)*.5);
   if(leaf.a<.38)discard;tex=leaf.rgb*vec3(.87,.91,.92);
   N=normalize(vec3(N.xy*.50,.67));
 }else if(m==20)tex=vec3(.30,.082,.054)*(.73+.4*mottle);
 else tex=vec3(.73,.47,.22);
 if((m<=2 || (m>=8 && m<=11) || m==16) && pos.y<0. && pos.z>34.){
   float stain=0.;
   for(int k=0;k<24;k++){if(k>=fireCount)break; vec3 q=pos-fires[k].xyz;
     if(q.z>-.8)stain=max(stain,exp(-length(q.xy)/(2.2+max(q.z,0.)*.12))*exp(-max(q.z,0.)*.059));}
   tex*=mix(vec3(1),vec3(.14,.11,.10),clamp(stain*(.52+mottle),0.,.96));
 }
 float mottled=n3(pos*.31)+.56*n3(pos*.083);
 if(m==0||m==1||(m>=8&&m<=11))tex*=mix(vec3(.70,.72,.70),vec3(1.08,1.03,.93),smoothstep(.35,1.08,mottled));
 if(m<21 && m!=15 && m!=13 && m!=19){
   vec3 px=dFdx(pos),py=dFdy(pos);vec3 rx=cross(py,N),ry=cross(N,px);float det=dot(px,rx);
   float height=dot(tex,vec3(.3,.5,.2))*(m==3?.19:(m==12?.95:.045));
   vec3 grad=sign(det)*(dFdx(height)*rx+dFdy(height)*ry)/max(abs(det),.00001);
   N=normalize(N-clamp(grad,vec3(-.29),vec3(.29)));
 }
 float lam=max(dot(N,sun),0.);
 float bias=.00025+.00055*(1.-lam);
 float shadow=lookup(shadowFar,lightFar*vec4(pos,1),bias,.98);
 vec4 closeL=lightNear*vec4(pos,1);
 if(all(lessThan(abs(closeL.xy/closeL.w),vec2(.96))))shadow=lookup(shadowNear,closeL,bias*.61,1.24);
 if(m==17){
   vec3 p=(lightFar*vec4(pos,1)).xyz*.5+.5;
   if(all(greaterThan(p,vec3(.008)))&&all(lessThan(p,vec3(.992)))){
     float farShade=0.;
     for(int j=0;j<24;j++){
       float theta=float(j)*2.39996323;
       vec2 off=vec2(cos(theta),sin(theta))*.0039*sqrt((float(j)+.5)/24.);
       farShade+=smoothstep(.017,.041,p.z-texture(shadowFar,p.xy+off).r);
     }
     float edge=4.*farShade/24.*(1.-farShade/24.);
     shadow=mix(shadow,1.-farShade/24.,edge*.91);
   }
 }
 shadow=mix(.045,1.,shadow);
 // High broken cloud shades the outer ward; the far abbey sits in a sunbreak.
 float cloud=mix(.39,1.,smoothstep(0.,82.,pos.y))+smoothstep(-.15,.48,n3(vec3(pos.xy*.034+clock*.007,3.))-.52)*.16;
 shadow*=min(cloud,1.0);
 float ambient=.60+.40*clamp(N.z*.72+.37,0.,1.);
 vec3 stainTint=mix(vec3(dot(tint,vec3(.27,.52,.21))),tint,.37);
 if(m==17)stainTint=vec3(1.);
 vec3 base=pow(max(tex*stainTint,.001),vec3(2.2));
 vec3 skyfill=vec3(.28,.34,.435)*ambient*mix(.18,1.,skyVisibility);
 // Light scattered from the open channel and reflected by the pool. This
 // acts on albedo, never on empty air. Let the lit facets stand out in the mirror.
 float high=pos.z-surfaceZ;
 float canyon=1.-smoothstep(36.,98.,high);
 float outward=max(0.,dot(N,normalize(vec3(-.48,-.65,.48))));
 float down=max(0.,dot(N,normalize(vec3(.2,-.2,-.8))));
 float patch=.5+.5*smoothstep(.29,.66,n3(pos*.038));
 skyfill+=canyon*(vec3(.155,.214,.297)*(.47+.81*outward)*patch+vec3(.054,.139,.163)*down*exp(-abs(high)*.055));
 if(m==17){
   float damp=1.-smoothstep(.16,1.92,high+.6*(mottle-.5));
   base*=1.-.37*damp;spec+=.16*damp;
 }
 vec3 lit=base*(skyfill + vec3(2.72,1.76,.91)*lam*shadow);
 lit+=spec*vec3(.80,.65,.45)*pow(max(dot(reflect(-sun,N),V),0.),19.)*shadow;
 if(m==15)lit=mix(lit,pow(tex,vec3(2.2))*.96,.70);
 for(int k=0;k<24;k++){
   if(k>=fireCount)break;
   vec3 d=fires[k].xyz+vec3(0,0,2.3)-pos;float r=length(d);float falloff=fires[k].w;
   if(r<falloff*20.)lit+=base*vec3(5.3,1.26,.19)*max(.12,dot(N,normalize(d)))*exp(-r/(3.9*falloff))*(.88+.14*sin(clock*5.+k));
 }
 // Only distant aerial perspective. No altitude-driven white wash on rock or its reflection.
 float haze=1.-exp(-max(0.,dist-75.)*.00096);
 vec3 air=mix(vec3(.155,.190,.224),vec3(.40,.318,.223),smoothstep(.08,.81,dot(normalize(pos-eye),sun))*.67);
 float alpha=1.;
 if(m==15){
   float freq=n3(vec3(uv.x*36.+.67*sin(uv.y*26.-clock*2.9),uv.y*11.-clock*3.75,pos.x*.07));
   float curl=n3(vec3(uv.x*9.,uv.y*12.-clock*1.5,pos.x*.07))-.5;
   alpha=smoothstep(.015,.29,min(uv.x,1.-uv.x)+curl*.34)*smoothstep(.19,.78,freq)*(.30+.48*freq)*(1.-.70*smoothstep(.54,1.,uv.y));
 }
 colour=vec4(mix(lit,air,min(.93,haze)),alpha);
}
