#version 330
in float strength;out vec4 colour;
void main(){vec2 p=gl_PointCoord*2.-1.;float r=dot(p,p);if(r>1.)discard;
 colour=vec4(vec3(.76,.95,1.0)*(.85+.23*p.y),strength*(1.-smoothstep(.06,1.,r)));}
