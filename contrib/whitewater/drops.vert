#version 330
// Small ballistic fans, stratified by launch time and floor tile. One group
// of droplets per splash, with a broken-up tail. Fade before re-seeding.
uniform mat4 vp;uniform float clock,pixels,level;uniform vec4 hits[12];
in vec4 groupData,dropData;
out float strength;
void main(){
 vec4 hit=hits[int(groupData.x)];float R=hit.w;
 float burst=groupData.y,angle=groupData.z+dropData.x*.34;
 float size=clamp(.33*R,.6,1.15);
 float t=clock*(1.31-.65*groupData.w)+burst;
 float a=fract(t+dropData.z*.067);
 angle+=floor(t+dropData.z*.067)*2.399963;
 vec2 outward=vec2(cos(angle),sin(angle));
 float high=(.29+2.42*groupData.w*groupData.w)*size*(.62+.5*dropData.y);
 float spread=(1.27+groupData.w*3.43)*size;
 float radius=R*(.48+.44*fract(burst*72.5)+dropData.x*.18)+a*spread*(.7+.54*dropData.y);
 vec2 p=hit.xy+vec2(1.2,0.)+outward*radius+vec2(.65,-.33)*a*a;
 float z=level+.17+4.*high*a*(1.-a)+.32*dropData.z;
 gl_Position=vp*vec4(p,z,1.);
 float diameter=(.042+.188*pow(dropData.w,3.))*(1.-.50*a)*size;
 float projected=pixels*diameter/max(gl_Position.w,.2);
 gl_PointSize=clamp(projected,1.,18.);
 strength=smoothstep(.01,.15,a)*(1.-smoothstep(.58,1.,a))*min(1.,projected*projected)*(.31+.54*dropData.y);
}
