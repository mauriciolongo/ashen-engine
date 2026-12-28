#version 330
in vec2 st;out vec4 colour;
uniform sampler2D sky;uniform mat4 invVP;uniform vec3 eye,sun;uniform float clock;
void main(){
 vec4 h=invVP*vec4(st*2.-1.,.7,1.);vec3 d=normalize(h.xyz/h.w-eye);
 vec3 q=normalize(vec3(d.xy-vec2(.0015,.00028)*clock*max(.0,d.z),max(-.044,d.z)));
 vec4 clouds=texture(sky,.5+q.xy/(2.16*(1.+q.z)));
 float delta=length(d-sun);
 vec3 aureole=vec3(1.,.841,.58)*(5.*exp(-delta*42.)+14.*(1.-smoothstep(.006,.008,delta)));
 colour=vec4(clouds.rgb+clouds.a*aureole,1);
}
