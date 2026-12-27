#version 330
// Modified for The Night Shift. Ashen Core 0.1.0rc6, Copyright 2026 Nick, Apache-2.0.
in vec3 world_pos;
in vec3 world_normal;
in vec3 albedo;
in vec3 material;
in float reflectivity;
uniform sampler2D mirror_map;
uniform bool mirror_pass, mirror_enabled;
uniform float plane_z, surface_time;
uniform vec2 viewport_px;
centroid in vec4 light_clip;
uniform sampler2D caster_slope_map;
uniform sampler2D shadow_map;
uniform vec3 light_dir, light_color, eye, horizon;
uniform float power, ambient, fog_density;
uniform bool shadows_on;
out vec4 out_color;
centroid in vec2 texcoord;
uniform vec3 forward0;
uniform int mode, maps;
uniform sampler2D pigment_map, orm_map, bump_map;
uniform float clock0;
float boxlight(vec3 r,vec3 x,vec3 y,float w,float h,float blur){
 vec3 z=cross(x,y);float f=dot(r,z);vec2 p=abs(vec2(dot(r,x),dot(r,y)))/max(.01,f)-vec2(w,h);
 return smoothstep(-blur,blur,-max(p.x,p.y))*step(.0,f);
}

in vec3 rest_p;uniform mat4 model;uniform vec3 extent_mm;uniform float seed;

float nick(vec2 p,vec2 a,vec2 b,float w){
 vec2 d=b-a;float k=clamp(dot(p-a,d)/dot(d,d),0.,1.);
 return 1.-smoothstep(w*.35,w,length(p-a-k*d));
}
float band(float x,float width){return 1.-smoothstep(.22*width,width,abs(x));}

in vec3 op; uniform sampler2D punch;

uniform sampler2D asset_plate;

uniform sampler2D soft_mask; uniform vec4 soft_bounds;

vec2 score(vec2 p,vec2 start,vec2 finish,float width,float amount){
 vec2 axis=finish-start;float len=length(axis);axis/=len;
 vec2 v=p-start;float s=dot(axis,v)/len;
 float d=dot(vec2(-axis.y,axis.x),v);
 float aa=clamp(.5*fwidth(d),.08,1.1);
 float taper=smoothstep(0.,.11,s)*(1.-smoothstep(.81,1.,s));
 float w=width*(.4+.6*taper);
 vec2 dist=abs(vec2(d,d-.92*w));
 vec2 groove=1.-smoothstep(vec2(-aa),vec2(aa),dist-w*vec2(.59,.46));
 return amount*taper*groove*clamp(w/aa,.22,1.);
}


float grain(vec3 p) {
    vec3 cell = floor(p);
    vec3 f = fract(p);
    f = f*f*(3.0-2.0*f);
    float result = 0.0;
    for (int i = 0; i < 8; ++i) {
        vec3 o = vec3(i & 1, (i >> 1) & 1, (i >> 2) & 1);
        vec3 k = mix(1.0-f, f, o);
        vec3 h = fract((cell+o)*vec3(.1031,.11369,.13787));
        h += dot(h,h.yzx+19.19);
        result += k.x*k.y*k.z*fract((h.x+h.y)*h.z);
    }
    return result;
}
float visibility() {
    vec3 uv = light_clip.xyz / light_clip.w * 0.5 + 0.5;
    // The receiver triangle is a plane in orthographic shadow coordinates.
    // Compute derivatives before branching so helper lanes remain defined.
    vec3 plane = cross(dFdx(uv), dFdy(uv));
    if (!shadows_on || any(lessThan(uv, vec3(0))) || any(greaterThan(uv, vec3(1))))
        return 1.0;
    ivec2 size = textureSize(shadow_map, 0);
    vec2 texelPosition = uv.xy * vec2(size);
    ivec2 center = ivec2(floor(texelPosition));
    vec2 depthPerTexel = vec2(0);
    if (abs(plane.z) > 1e-6 * length(plane))
        depthPerTexel = -plane.xy / plane.z / vec2(size);

    // Allow for subpixel raster snapping and depth roundoff. The slope term
    // is a fraction of a texel, independent of surface material and shading normal.
    float tolerance = 0.000002 + min(dot(abs(depthPerTexel), vec2(1.0 / 128.0)), 0.00008);
    float sum = 0.0;
    for (int j = -1; j <= 1; ++j) {
        for (int i = -1; i <= 1; ++i) {
            ivec2 texel = center + ivec2(i, j);
            if (any(lessThan(texel, ivec2(0))) || any(greaterThanEqual(texel, size))) {
                sum += 1.0;
                continue;
            }
            vec2 delta = vec2(texel) + 0.5 - texelPosition;
            // At a facet join the receiver and the winning caster can be
            // different planes. Require occlusion at both ends of this tap.
            // A coplanar tap has the same depth offset in either direction.
            vec2 casterSlope = texelFetch(caster_slope_map, texel, 0).rg;
            float offset = min(dot(depthPerTexel, delta), dot(casterSlope, delta));
            float receiverDepth = clamp(uv.z + offset, 0.0, 1.0);
            sum += step(receiverDepth - tolerance, texelFetch(shadow_map, texel, 0).r);
        }
    }
    return sum / 9.0;
}

void main() {
    float lit = visibility();

 vec3 p=world_pos;
 vec3 n=normalize(world_normal);vec3 v=normalize(eye-p);
 vec3 base=albedo; float rough=material.x;float metal=material.y;float occ=1.;
 if(maps>0){
  base=pow(texture(pigment_map,texcoord).rgb,vec3(2.2));
  if(maps>=2){vec3 orm=texture(orm_map,texcoord).rgb;occ=orm.x;rough=clamp(orm.y,.23,.85);metal=orm.z;}
  if(maps==3){
   vec3 t=texture(bump_map,texcoord).rgb*2.-1.;vec2 x=dFdx(texcoord),y=dFdy(texcoord);
   vec3 a=cross(dFdy(p),n),b=cross(n,dFdx(p));vec3 u=a*x.x+b*y.x, w=a*x.y+b*y.y;
   n=normalize(n+(.6*(u*t.x-w*t.y))/max(.000000001,max(length(u),length(w))));
  }
 }
 if(mode==3){
  float dent=grain(vec3(p.x*15.,p.y*460.,.3));float grit=grain(p*330.);
  base*=.62+.6*dent+.52*(grit-.5)+.45*grain(p*16.);
  rough=.43+.22*grit;n=normalize(n+vec3(.015*(grit-.5),.035*(dent-.5),0.));
 }
 if(mode==5){
  vec2 g=abs(fract(p.xy*45.+.5)-.5);float h=min(g.x,g.y);
  base*=.62+.38*smoothstep(0.,.055,h)+.48*(grain(p*200.)-.5);
 }
 if(mode==6){base*=.83+.28*grain(p*570.);rough+=.09*grain(p*500.);}

 if(mode>=10 && mode<=13){
  vec3 mm=rest_p*1000.;
  vec3 sample_p=mode==10?mm:1000.*world_pos;
  float micro=grain(sample_p*.31)-.5;
  float satin=grain(sample_p*.072)-.5;
  float wipe=grain(sample_p*.023)-.5;
  float tooth=clamp(.68+micro*1.25+satin*.43,.12,1.);
  float cut=0.,rub=0.,pit=0.;
  vec3 exposed=vec3(.44,.48,.49);
  vec3 perturb=vec3(satin,grain(mm*.066+8.)-.5,grain(mm*.089-6.)-.5);
  if(mode==10){
   // Robot coordinates in a frozen pose. Micro-finish varies the reflection,
   // not the pigment. A glancing crescent in the wrist enamel, two drag marks.
   n=normalize(n+.035*perturb);rough+=.115*wipe+.083*satin+.045*micro;
   vec2 q=mm.xz;
   vec2 bowl=(q-vec2(845.,365.))*vec2(1.,1.18);
   float edge=length(bowl)-22.;
   float rim0=band(edge,3.2)*smoothstep(6.,19.,-bowl.y)*(1.-smoothstep(13.,21.,abs(bowl.x+5.)));
   float wrist=1.-smoothstep(45.,66.,abs(mm.y-1206.));
   cut=rim0*wrist;rub=wrist*band(edge,8.)*smoothstep(5.,15.,-bowl.y);
   cut+=nick(q,vec2(855,334),vec2(863,337),2.)*wrist;
   float arm=1.-smoothstep(92.,140.,abs(mm.y-1912.));
   cut+=arm*(nick(q,vec2(765,253),vec2(796,263),3.1)+nick(q,vec2(774,251),vec2(784,254),1.8));
   rub+=arm*nick(q,vec2(762,253),vec2(796,264),8.);
   rub+=nick(q,vec2(688,389),vec2(702,383),3.)*(1.-smoothstep(40.,90.,abs(mm.y-1330.)));
   rub+=nick(q,vec2(585,18),vec2(619,11),9.)*step(1900.,mm.y);
   cut+=nick(q,vec2(588,16),vec2(602,13),2.5)*step(1900.,mm.y);
   cut*=.76;exposed=vec3(.125,.144,.159);
  }else{
   vec3 d=extent_mm-abs(mm);
   float e=min(max(d.x,d.y),min(max(d.x,d.z),max(d.z,d.y)));
   float w=mode==11?1.3:3.3;
   vec3 bevel=(1.-smoothstep(vec3(0.),vec3(w),d))*sign(mm);
   n=normalize(n+mat3(model)*(bevel*.75+.038*perturb));
   float corner=band(e,w*1.2);
   rough+=.11*satin+.15*wipe+.072*micro;
   if(mode==11){
    // Fixture. Parallel milling lines and a knock against the top front edge.
    vec2 q=mm.xy;float mill=grain(vec3(q.x*.034,q.y*1.5,mm.z*1.75));
    base*=.93+.14*mill; rough+=.13*(mill-.5);
    float lip=band(d.y,3.)*step(0.,-q.y);
    float hit=length(vec2((q.x-46.)*.47,mm.z-6.5));
    pit=lip*(1.-smoothstep(.35,2.7,hit));
    rub=corner*.65+nick(q,vec2(57,-62),vec2(76,-17),4.);
    cut=corner*.65+nick(q,vec2(36,-69),vec2(25,-44),.84)+nick(q,vec2(38,-68),vec2(34,-58),.56);
    cut+=nick(q,vec2(68,-35),vec2(77,-29),.93);
    cut+=nick(mm.xz,vec2(61,-3),vec2(67,2),.77)*lip;
    if(extent_mm.z>20.){rub=corner;cut=corner*.62+band(mm.z+2.,1.2)*.35;}
   }else if(mode==12){
    // Storage case rims, pulls, front corners and the channels cases slide along.
    float slide=step(200.,extent_mm.x);
    float front=step(0.,-mm.y);
    rub=corner*.8;
    cut=corner*(.35+.48*satin);
    if(extent_mm.z>60.){
     rub+=nick(mm.xz,vec2(-43,5),vec2(43,5),19.)*front;
     float low=1.-smoothstep(0.,12.,d.z);
     cut+=low*front*step(0.,-mm.z)*smoothstep(.16,.39,satin+wipe);
     if(seed>.5 && world_pos.z<.62)cut+=nick(mm.xz,vec2(-77,-49),vec2(-56,-61),2.7)*front;
    }else if(slide>.5){
     cut+=front*nick(mm.xz,vec2(-192,1),vec2(-150,-5),2.8)*seed;
     rub+=band(abs(mm.x)-177.,10.);
    }else cut+=.48*band(d.z,3.5);
   }else{
    // Wall, return and rack upright. One joint and two small countersunk heads.
    vec2 q=mm.xz;float front=step(0.,-mm.y);
    float joint=band(q.y+110.,3.1);
    float bolt=length(vec2(abs(q.x)-extent_mm.x+16.,q.y+127.));
    pit=front*(joint*.78+band(bolt-5.,2.7)+band(bolt,2.4));
    cut=corner*.31+front*band(bolt-3.6,2.)*.7;
    if(extent_mm.x<35.)cut+=front*band(d.x,6.)*.43;
    if(world_pos.x>1.5 && world_pos.x<1.6)cut+=front*nick(q,vec2(-21,73),vec2(6,59),2.7);
    rub=corner*.54;
   }
  }
  float scuff=clamp(cut*tooth,0.,1.);float polish=clamp(rub*tooth,0.,1.);
  base=mix(base,exposed,scuff*.85)*max(.21,1.-pit*.8);
  rough=clamp(mix(rough,mode==10?.71:.29,scuff)-.12*polish,.17,.88);
  metal=mix(metal,.63,scuff);
 }

 if(mode>=20 && mode<=26){
  vec3 a=op*1000.;float r0=length(a.xy);float z=a.z;
  float theta=atan(a.y,a.x+.000001);
  float chip=grain(a*1.98);float fine=grain(a*.94);float coarse=grain(a*.28);
  vec3 bump=mat3(model)*(vec3(fine,grain(a*1.2+7.),grain(a*1.91-24.))-.5);
  float lathe=grain(vec3(r0*3.7,z*.9,theta*.78));
  if(mode==20){
   // Aluminium: rough as cast, cleaner on machined faces, rubbed where washers seat.
   float face=smoothstep(189.,194.,z);
   float hole=min(length(vec2(a.x+138.7,abs(a.y)-103.5)),length(a.xy-vec2(105.,-115.)));
   float ring0=band(hole-13.,4.6)*smoothstep(148.,152.,z);
   float brushed=mix(fine,lathe,face);
   float nick0=nick(a.xy,vec2(-152.,-101.),vec2(-145.,-91.),.74)+nick(a.xy,vec2(-149.,-103.),vec2(-145.,-96.),.54);
   float rub=clamp(ring0*(.44+.6*coarse)+nick0,0.,1.);
   base*=.85+.25*(coarse-.5)+.55*(brushed-.5)+.14*grain(a*.08);
   base=mix(base,vec3(.59,.61,.62),rub);
   n=normalize(n+bump*mix(.29,.075,max(face,rub)));
   rough=.58+.21*(chip-.5)-.15*face-.21*rub;metal=.46+.27*rub;
  }
  if(mode==21){
   // Blued steel pulley. Recessed grooves get polished on the sides by a belt.
   float track=smoothstep(194.,198.,z)*(1.-smoothstep(235.,239.,z))*smoothstep(40.,42.6,r0);
   float edge=band(r0-50.,.92)*smoothstep(242.,246.,z);
   float turns=grain(vec3(r0*3.6,theta*.8,z*3.));
   float rub=clamp(.65*track+edge*(.26+.54*coarse)+.24*band(r0-38.8,.58),0.,1.);
   base=mix(vec3(.032,.039,.048),vec3(.23,.235,.245),rub)*(.65+.44*turns+.3*coarse);
   rough=.44+.13*(coarse-.5)-rub*.24;metal=.71;
   n=normalize(n+.048*bump);
   // A dab pulled toward the centre with a nearly dry brush. Grain follows the bristles.
   float x=a.x;float y=a.y+.092*(x-40.)-.28*sin(x*.38);
   float bristle=grain(vec3(.13*x,4.5*y,.82));
   float width=1.05+1.31*smoothstep(29.,45.,x)+.61*(fine-.5);
   float lead=31.8+4.6*(bristle-.5)-1.4*y;
   float end=48.-.64*y*y+.84*(chip-.5);
   float paint=smoothstep(lead-1.,lead+.8,x)*(1.-smoothstep(end-.7,end+.25,x))*(1.-smoothstep(width-.48,width+.22,abs(y)));
   paint*=smoothstep(232.,235.,z)*smoothstep(.24,.54,.41*chip+.35*bristle+.24*coarse+.07);
   paint*=1.-.92*nick(a.xy,vec2(42.,-2.),vec2(40.,.4),.49);
   base=mix(base,vec3(.77,.324,.072)*(.71+.35*fine),paint);rough=mix(rough,.73,paint);metal=mix(metal,.04,paint);
  }
  if(mode==22){
   // Socket impressions along the hex and hairline scores in the machined face.
   float flats=max(abs(a.x),max(abs(a.x*.5+a.y*.866025),abs(a.x*.5-a.y*.866025)));
   float edge=band(flats-20.32,1.42)*smoothstep(234.,242.,z);
   float br=grain(vec3(a.x*.093,a.y*3.1,z*.68));
   float rub=edge*smoothstep(.34,.65,coarse*.63+fine*.37);
   float score=nick(a.xy,vec2(-16.,8.),vec2(-12.,13.),.38)+nick(a.xy,vec2(18.,-4.),vec2(16.,6.),.47)+nick(a.xy,vec2(18.5,-2.),vec2(17.,4.),.29);
   base*=.69+.17*br+.21*(coarse-.5)+.29*(lathe-.5);
   base=mix(base,vec3(.68,.65,.57),rub);base*=1.-.6*score;
   rough=.39+.17*(fine-.5)-.16*rub;metal=.71;n=normalize(n+.084*bump);
  }
  if(mode==23){
   float enamel=grain(vec3(r0*.42,z*.23,theta*18.));
   base*=vec3(.89,.79,.74)*(.66+.64*enamel);rough=.26+.13*coarse;
  }
  if(mode==24){
   // An old brass weight. Dim turned grooves, burnished knob, impressed mass mark.
   float handle0=smoothstep(74.,80.,z);float neck=band(z-68.,11.);
   float groove=band(z-6.,1.4)+band(z-9.,1.2)+band(z-54.,1.3);
   float bruise=nick(a.yz,vec2(-16.,17.),vec2(-9.,21.),1.45)*step(0.,a.x);
   float patina=grain(a*.085);float polish=clamp(.7*handle0+.41*band(z-57.,3.)+.28*patina,0.,1.);
   vec2 uv=vec2(.5+(theta+.39)*.69,.5+(z-32.)/21.);
   float ink=texture(punch,uv).r;
   base=mix(vec3(.327,.176,.042),vec3(.64,.39,.102),polish)*(.77+.29*patina+.16*lathe);
   base*=1.-.46*neck-.59*groove-.45*bruise;
   base=mix(base,vec3(.022,.011,.004),ink*.99);
   rough=.58-.21*polish+.11*(coarse-.5);metal=.49+.17*polish;n=normalize(n+.034*bump);
  }
  if(mode==25 || mode==26){
   float burn=mode==25?smoothstep(2.69,3.,r0):smoothstep(5.42,5.98,r0);
   float dull=grain(p*385.);
   base*=.72+.36*dull;base=mix(base,vec3(.26,.28,.29),burn*(.21+.52*dull));
   metal=.59;rough=.54-.17*burn+.13*(fine-.5);
   n=normalize(n+.075*bump);
  }
 }

 float floorContact=1.;
 if(mode>=30 && mode<=36){
  vec3 mm=p*1000.;vec2 xy=mm.xy;
  vec2 u=xy-vec2(616,2050);
  float fine=grain(mm*.36);float mid=grain(mm*.071);float broad=grain(mm*.014);
  float tooth=clamp(.18+.85*fine+.53*(mid-.5),0.,1.);
  float brush=grain(vec3(.008,.42,.48)*mm);
  vec3 pebble=vec3(fine,grain(mm*.41+8.),grain(mm*.3-21.))-.5;
  float wear=0.;
  if(mode==30){
   // Powder-coated steel, with a few directional traces of fixtures being moved.
   float a=length(xy-vec2(106,1490)),b=length(xy-vec2(846,1230));
   vec2 d=abs(u)-vec2(192.,171.);
   float sd=max(max(d.x,d.y),(d.x+d.y+31.)*.707);
   float gap=min(sd,min(a,b)-127.);
   floorContact=1.-.67*exp(-max(0.,gap)/13.)-.12*exp(-max(0.,gap)/80.);
   float edge=length(vec2(mm.y-1074.5,mm.z+143.));
   float bruise=band(edge,5.)*smoothstep(.28,.65,mid*.52+broad*.48);
   float drag=nick(xy,vec2(223,1377),vec2(336,1271),2.7)+nick(xy,vec2(243,1373),vec2(326,1293),1.7);
   drag+=nick(xy,vec2(617,1313),vec2(747,1354),2.1)+nick(xy,vec2(669,1325),vec2(694,1333),1.5);
   drag+=nick(xy,vec2(971,1307),vec2(1028,1353),2.8)+nick(xy,vec2(986,1326),vec2(1014,1345),2.1);
   float arc=band(length(xy-vec2(286.,1485.))-34.,2.7)*smoothstep(276.,311.,xy.x);
   float scar=band(length(xy-vec2(699.,1463.))-34.,2.6)*smoothstep(1460.,1488.,xy.y);
   float buff=(band(a-151.,32.)+band(b-148.,26.))*(.23+.54*broad);
   wear=tooth*(.45*drag+.21*arc+.23*scar+.67*bruise+.27*buff);
   base*=.816+.123*broad+.102*mid+.123*fine;
   rough=.62+.061*(mid-.5)+.085*(broad-.5)-.14*buff;
   n=normalize(n+.026*pebble);
   if(edge<4.)n=normalize(n+vec3(0,-1.,1.)*band(edge,4.)*.78);
  }
  if(mode==31){
   // Pocket rims on a milled plate. Light scuffing where the spanner turned.
   float mount=length(u);
   float h=length(vec2(min(abs(u.x),abs(abs(u.x)-144.)),abs(abs(u.y)-126.)));
   float tool=band(h-27.,3.1)*smoothstep(.31,.73,broad)*tooth;
   float gouge=nick(u,vec2(-93,-163),vec2(-111,-126),1.8)+nick(u,vec2(-96,-165),vec2(-108,-139),1.6);
   wear=.4*tool+.57*gouge*tooth+.23*band(mm.z+119.,2.4)*tooth;
   base*=.71+.37*brush+.14*mid;
   rough=.45+.15*(brush-.5)+.2*(broad-.5);n=normalize(n+.039*pebble);
   floorContact=(1.-.74*exp(-max(0.,mount-99.)/8.))*(.3+.7*smoothstep(20.,25.,h));
  }
  if(mode==32){
   float r0=length(op.xy)*1000.;
   wear=tooth*(.38*smoothstep(14.,17.,r0)+.25*band(op.z*1000.-16.,2.));
   n=normalize(n+.068*pebble);rough=.43+.22*(fine-.5);
  }
  if(mode==33){
   // Worn lines: local breaks where something crossed the safety paint.
   float scrape=nick(xy,vec2(1050.,1251.),vec2(1187.,1183.),9.)+nick(xy,vec2(1103.,1216.),vec2(1147.,1197.),6.);
   float loss=smoothstep(.59,.85,mid*.5+fine*.3+broad*.2+scrape*.47);
   base=mix(base,vec3(.014,.026,.041),loss);rough=.67;
  }
  if(mode==34){
   // Identification plate, printed in the metal rather than luminous text.
   float stamp=texture(asset_plate,vec2(.5+op.x/.137,op.z/.032)).r;
   base=mix(base*(.61+.61*brush),vec3(.009,.014,.018),stamp);
  }
  if(mode==35){
   float radius=length(op.xy)*1000.;wear=.34*tooth*band(radius-126.,2.4);
   rough+=.12*(fine-.5);floorContact=.57+.43*smoothstep(-143.,-121.,mm.z);
  }
  if(mode==36){
   // Folded enamel wears through first on the radiused corners and rolled lips.
   vec3 q=op*1000.;vec2 side=abs(q.xy);
   float front=smoothstep(89.,98.,side.x);
   float endcap=smoothstep(211.,225.,side.y);
   float corner=front*endcap;
   float lip=max(max(band(q.z-65.,3.2),band(q.z-119.,2.5)),max(band(q.z-174.,3.5),band(q.z-204.,2.8)));
   float scrape=nick(q.yz,vec2(218.,85.),vec2(198.,72.),1.65)+nick(q.yz,vec2(207.,80.),vec2(197.,74.),.82);
   float edge=corner*(.51+.43*band(q.z-152.,9.)+.32*band(q.z-183.,8.))+.33*lip*front+.42*band(q.z,4.)*front;
   float chipped=edge+mid*.42+fine*.54+broad*.15+front*scrape*.56;
   float primer=smoothstep(1.07,1.29,chipped);float bare=smoothstep(1.2,1.52,chipped);
   base=mix(base*(.88+.16*broad+.09*mid),vec3(.069,.049,.036),primer);
   base=mix(base,vec3(.434,.431,.412)*(.61+.56*fine),bare);
   metal=mix(.31,.68,bare);rough=.43+.13*(mid-.5)+.18*primer-.29*bare;
   n=normalize(n+(.032+.11*bare)*pebble);
  }
  base=mix(base,vec3(.29,.316,.325),clamp(wear,0.,1.));
  rough=clamp(rough-.18*wear,.22,.82);
 }

 if(mode==3){
  vec2 st=(p.xy-soft_bounds.xy)/soft_bounds.zw;
  floorContact*=1.-texture(soft_mask,st).r;
 }
 if(mode==40 || mode==41 || mode==42){
  vec3 a=op*1000.;float x=a.x;
  float tooth=grain(a*1.1);float g=grain(a*.28);
  vec3 n0=vec3(tooth,grain(a*.59+31.),g)-.5;
  if(mode==40){
   // Flatsawn hickory. Growth bands, long pores and two small overstrike marks.
   vec2 section=a.yz-vec2(-17.,8.);
   section+=vec2(2.8*sin(.039*x+.4),1.45*cos(.052*x));
   float pitch=length(section)+1.88*grain(vec3(x*.018,section*.079));
   float grain0=grain(vec3(x*.014,pitch*.24,.13));
   float lines=grain(vec3(x*.058,pitch*1.4,section.y*.26));
   float wood=clamp(.06+.98*grain0+.4*(lines-.5)-.18*band(fract(pitch*.169)-.47,.10),0.,1.);
   float knock=nick(a.xy,vec2(-129.,-16.),vec2(-122.,6.),3.3)+nick(a.xy,vec2(-119.,-15.),vec2(-116.,-5.),1.6);
   float worn=clamp(.43*band(x+151.,27.)+.86*knock+.45*smoothstep(158.,176.,x),0.,1.);
   base=mix(vec3(.24,.082,.023),vec3(.89,.494,.189),wood);
   base*=1.06+.18*tooth-.73*worn;
   rough=.46+.15*lines+.18*worn;metal=.018;n=normalize(n+mat3(model)*vec3(.003*n0.x,.044*(lines-.5),.04*n0.y));
  }else if(mode==41){
   float palm=band(x-92.,72.);float rub=band(x-7.,7.)+.65*band(x-140.,11.);
   base=vec3(.009,.012,.014)*(.87+.55*g+.58*palm+rub);
   rough=.79-.34*palm+.07*g;n=normalize(n+mat3(model)*n0*.066);
  }else{
   float face=smoothstep(51.,64.,abs(a.y));
   float dink=nick(a.xz,vec2(-192,12),vec2(-195,21),2.)+band(length(a.xz-vec2(-203,29))-3.,1.6);
   base*=.74+.22*g+.21*tooth-.38*dink*face;
   metal=.64;rough=.52+.09*g-.15*face+.17*dink;
   n=normalize(n+mat3(model)*n0*(.10+.16*face));
  }
 }

 if(mode==3 && n.z>.95){
  // Drag scars interrupt the finish rather than laying bright ridges on the wood.
  vec2 q=p.xy*1000.;
  float fiber=grain(vec3(q*vec2(.145,1.14),.35));
  float broken=grain(vec3(q*.128,.64));
  float long0=grain(vec3(q*vec2(.031,.54),.3));
  vec2 t=q+vec2(.29*(broken-.5),.84*(fiber-.5)+.52*(broken-.5));
  float drag=nick(t,vec2(-94,-64),vec2(-47,-87),2.05)+.7*nick(t,vec2(-79,-67),vec2(-62,-76),1.48);
  drag+=.6*nick(t,vec2(-148,-138),vec2(-112,-126),1.7)+.6*nick(t,vec2(-85,106),vec2(-42,78),2.4);
  drag+=.63*nick(t,vec2(86,338),vec2(149,309),2.)+.51*nick(t,vec2(687,-188),vec2(717,-170),1.6);
  float rub=nick(q,vec2(-107,-56),vec2(-38,-87),10.)+.42*nick(q,vec2(-143,-128),vec2(-95,-117),5.);
  float patchy=smoothstep(.24,.72,.46*broken+.32*long0+.22*fiber);
  float crush=clamp((drag+.26*rub)*patchy,0.,1.);
  base*=1.-crush*(.25+.19*fiber);
  base=mix(base,base*vec3(1.18,1.08,.95),rub*long0);
  rough=clamp(rough+.25*crush-.11*rub,.3,.88);
 }
 if(mode==50 || mode==51){
  // Surface coordinates in mm. Align wear to the two inner faces, not to screen space.
  vec3 a=op*1000.;vec2 q=a.xy;
  float micro=grain(a*1.72);float dint=grain(a*.58);float cloud=grain(a*.138);
  float milling=grain(vec3(a.x*.14,a.y*2.3,a.z*1.9));
  float lower=nick(q,vec2(94,-11.3),vec2(117.,-4.1),3.9);
  float upper=nick(q,vec2(89.8,10.4),vec2(109.2,17.2),3.7);
  float bite=max(lower,upper);
  float tip=max(band(length(q-vec2(116.,-5.)),6.),band(length(q-vec2(108.,17.8)),5.));
  float roundoff=clamp(bite*.92+.61*tip,0.,1.);
  float thumb=band(length(q-vec2(68.,2.))-10.,4.5);
  float polish=smoothstep(.32,.67,.58*dint+.42*cloud)*roundoff;
  float abrasion=grain(vec3(a.x*2.2-a.y*.72,a.y*.18,a.z*.45));
  float scratch=nick(q,vec2(94.,-19.),vec2(99.,-9.),.56)+.63*nick(q,vec2(95.,-21.),vec2(99.,-13.),.4);
  scratch+=nick(q,vec2(97.,15.),vec2(94.,21.),.59)+.7*nick(q,vec2(99.,16.),vec2(98.,19.),.44);
  scratch+=nick(q,vec2(45.,-7.),vec2(58.,1.),.41)+.57*nick(q,vec2(55.,-4.),vec2(60.,-1.),.36);
  scratch*=.22+.57*smoothstep(.34,.74,.51*dint+.49*cloud);
  float pits=roundoff*smoothstep(.53,.77,.65*dint+.35*micro);
  float edge=1.-abs(n.z);
  float buff=clamp(.48*roundoff+.55*polish+.24*thumb+.18*edge,0.,1.);
  base*=vec3(.63,.68,.76)*(.99+.29*(cloud-.5)+.16*(milling-.5));
  base=mix(base,vec3(.47,.51,.56)*(.82+.36*abrasion),buff);
  base*=1.-.73*clamp(scratch*(.38+.76*dint)+pits*.94,0.,1.);
  rough=clamp(.51-.31*buff+.15*(cloud-.5)+.21*scratch,.2,.8);
  metal=.69+.15*buff;
  n=normalize(n+mat3(model)*(vec3(dint,micro,cloud)-.5)*(.043+.16*roundoff));
  if(mode==51){base*=.66+.82*edge;rough=.34+.11*micro;}
 }
 if(mode==5 && n.z>.95){
  vec2 q=p.xy*1000.;
  // Repeated ruler passes, free cuts and short overshoots under the tools.
  vec2 lines=score(q,vec2(17,87),vec2(221,-88),.82,.78)
            +score(q,vec2(49,61),vec2(192,-60),.46,.53)
            +score(q,vec2(7,-9),vec2(308,-12),.54,.8)
            +score(q,vec2(56,-12),vec2(240,-15),.45,.62)
            +score(q,vec2(212,63),vec2(216,-148),.65,.76)
            +score(q,vec2(222,62),vec2(225,-67),.39,.75)
            +score(q,vec2(228,33),vec2(230,-40),.44,.59)
            +score(q,vec2(277,37),vec2(185,-90),.77,.79)
            +score(q,vec2(29,178),vec2(167,106),.65,.83)
            +score(q,vec2(6,-61),vec2(53,-155),.68,.79)
            +score(q,vec2(267,-137),vec2(394,-96),.5,.74)
            +score(q,vec2(190,137),vec2(92,143),.52,.56);
  lines*=(.39+.64*grain(vec3(q*.24,1.)))*smoothstep(.14,.55,grain(vec3(q*.051,.2)));
  base*=1.-.82*min(1.,lines.x);
  base+=vec3(.032,.052,.049)*min(1.,lines.y);
  rough=clamp(rough-.12*lines.y,.35,.92);
 }
 if(mode==11 && extent_mm.x>80. && n.z>.95){
  vec2 q=rest_p.xy*1000.;
  // A dragged mounting foot. The scrape is on the face, separate from the edge notch.
  vec2 gouge=score(q,vec2(-12.,-49.),vec2(43.,-24.),2.1,1.)
            +score(q,vec2(-7.,-49.),vec2(26.,-34.),.88,.94)
            +score(q,vec2(19.,-32.),vec2(36.,-24.),.73,.85);
  float br=.31+.55*grain(vec3(q*1.6,4.))+.22*grain(vec3(q*.23,1.));
  base*=1.-.89*min(1.,gouge.x*br);
  base+=vec3(.54,.53,.49)*gouge.y*br;
  n=normalize(n+vec3(.12,-.28,0.)*(gouge.y-gouge.x)*br);
  rough=clamp(rough+.22*gouge.x-.27*gouge.y,.18,.83);
 }

 if(mode==60){
  vec3 q=op*1000.;q.z-=332.09;
  float palm=1.-smoothstep(35.,78.,abs(q.y+6.));
  float low=smoothstep(-4.,7.,-q.z)*(1.-smoothstep(70.,82.,abs(q.y)));
  float grain0=grain(q*.89);float mottled=grain(q*.185);
  float s=abs(fract((q.y+.48*abs(q.x))/5.8)-.5);
  float tread=low*(1.-smoothstep(.05,.24,s));
  float lip=band(abs(q.y)-86.,2.2);
  base=vec3(.027,.033,.036)*(.89+.45*grain0+.14*palm+.34*lip-.83*tread+.26*low);
  rough=.63-.18*palm+.17*(mottled-.5)+.17*tread;metal=.015;
  n=normalize(n+mat3(model)*vec3(.046*(mottled-.5),.15*low*sin(6.283*s)+.044*(grain0-.5),.04*(grain0-.5)));
 }
 if(mode==61 || mode==62){
  vec3 a=op*1000.;vec2 q=a.xy;float r0=length(q);
  float speck=grain(p*620.);float haze=grain(p*87.);
  float turning=grain(vec3(r0*.85,1.,.4));
  float rubbed=1.-smoothstep(24.,51.,r0+(haze-.5)*9.);
  float track=band(r0-31.,5.4)*smoothstep(.23,.69,haze+.1*speck);
  vec2 offset=mode==61?vec2(10.,-6.):vec2(-7.,9.);
  float crescent=band(length(q-offset)-31.,2.8)*smoothstep(1.,30.,dot(q,normalize(offset)));
  float drag=mode==61 ? nick(q,vec2(74.,-56.),vec2(24.,-19.),1.9)+.64*nick(q,vec2(66.,-54.),vec2(45.,-37.),1.4) : nick(q,vec2(9.,40.),vec2(-14.,83.),1.55)+.65*nick(q,vec2(28.,-64.),vec2(44.,-81.),1.85);
  float rim=band(r0-115.,3.4)*smoothstep(.43,.72,haze+.16*speck);
  float cut=(.55*crescent+.54*drag+.64*track)*(.38+.82*speck);
  float face=smoothstep(24.,25.9,a.z);
  base*=.82+.14*haze+.16*turning+.09*speck;
  base*=1.-face*(.18*rubbed+.73*cut);
  base=mix(base,vec3(.48,.52,.54),.49*rim);
  rough=clamp(.52+.16*(haze-.5)-.18*rubbed+.22*cut-.22*rim,.22,.82);
  metal=.68;
  n=normalize(n+mat3(model)*vec3(.04*(speck-.5),.04*(turning-.5),0.));
 }
 vec3 r=reflect(-v,n);float rim=pow(1.-abs(dot(n,v)),4.);
 vec3 lamp=vec3(-.046,-.198,.65)-p;float d=length(lamp);vec3 l=lamp/d;
 float key=pow(smoothstep(.63,.95,l.z),1.15)*1.28/(.15+d*d)*(.11+.89*lit);
 vec3 amber=vec3(1.,.55,.24);vec3 blue=vec3(.29,.63,1.);
 vec3 top=normalize(vec3(.32,.55,.67));float cold=.13+1.2*smoothstep(.14,1.4,p.y);
 vec3 diffuse=mix(vec3(.09,.072,.058),vec3(.12,.18,.25),.5+.5*n.z);
 diffuse+=blue*cold*(.05+max(0.,dot(n,top)))+amber*key*(.04+max(0.,dot(n,l)));
 vec3 spec=mix(vec3(.042),base,metal);spec=mix(spec,vec3(.85),.64*rim);
 float blur=.026+rough*rough*.77;
 float strip=boxlight(r,vec3(1,0,0),vec3(0,.707,.707),.62,.075,blur);
 float skylight=boxlight(r,vec3(-1,0,0),vec3(0,-.46,.888),.95,.14,blur);
 float door=boxlight(r,vec3(0,-1,0),vec3(0,0,1),.12,.45,blur);
 float warm=pow(max(0.,dot(l,r)),1.8/(.011+blur*blur));
 vec3 env=blue*(skylight*(1.3+cold)+.45*smoothstep(.82,1.,r.z));
 env+=amber*(.84*strip+key*warm*2.4)+vec3(1.,.78,.52)*door*.58;
 env+=vec3(.06,.13,.19)*smoothstep(-.3,.1,r.z)+vec3(.05,.025,.012);
 vec3 c=base*diffuse*(1.-.74*metal)+spec*env*(1.17-rough);
 c*=.32+.68*occ;
 c*=1.-.45*exp(-abs(p.z)*116.)*step(.0002,p.z)*step(p.y,.5);
 if(p.y<.48)c*=.36+.76*exp(-1.65*dot(p.xy,p.xy));
 if(p.y>.9 && p.y<2.5){
  vec2 q=p.xy-vec2(.616,2.05);vec2 b=p.xy-vec2(.846,1.23);
  float a=length(b);
  c+=base*vec3(.68,.93,1.)*pow(max(0.,dot(n,normalize(vec3(.41,-1.,.21)))),2.)*.53;
  if(mode<30 && p.z<-.115)c*=1.-.82*exp(-max(0.,min(length(q)-.108,min(a-.113,length(p.xy-vec2(.106,1.49))-.113)))*38.);
  c+=vec3(.15,.064,.023)*exp(-a*15.)*smoothstep(8.6,9.2,clock0)*(1.-smoothstep(-.09,.09,p.z));
  if(mode==2 && a<.123)c=mix(c,vec3(.14,3.,.67),smoothstep(9.22,9.44,clock0));
 }
 if(mode==6 || (mode>=20 && mode<=23))c+=base*vec3(.11,.054,.018)*max(0.,-n.y);
 c*=floorContact;
 if(mode==2)c=base*4.;
 if(mode==4){
  vec3 u=-v;
  float edge=u.z-.03+u.x*.18+.16*u.x*u.x;
  vec3 q=vec3(u.x*11.+.05*clock0,u.z*18.,u.y*12.);
  float storm=.53*grain(q)+.24*grain(q*2.85)+.13*grain(q*9.)+.1*grain(q*26.);
  float shore=smoothstep(.43,.73,storm);
  vec3 land=mix(vec3(.012,.072,.144),vec3(.42,.57,.69),shore);
  float stars=smoothstep(.925,.992,grain(u*385.));
  c=mix(land,vec3(.001,.003,.008)+stars*.76,smoothstep(-.005,.005,edge));
  c+=vec3(.12,.48,1.)*(.76*exp(-abs(edge)*101.)+.2*exp(-abs(edge)*18.));
 }
 c=mix(c,vec3(.025,.068,.103),.26*smoothstep(1.,4.6,p.y));
 out_color=vec4(max(c,vec3(0.)),dot(p-eye,forward0));
}
