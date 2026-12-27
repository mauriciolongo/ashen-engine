#version 330
// Modified for The Night Shift. Ashen Core 0.1.0rc6, Copyright 2026 Nick, Apache-2.0.
in vec3 point,normal;uniform mat4 reference;out vec3 rest_p,op;
in vec2 st;
uniform mat4 model, camera_matrix, sun_matrix;
uniform mat3 normal_matrix;
uniform vec3 pigment,finish;
out vec3 world_pos, world_normal, albedo, material;
centroid out vec2 texcoord;
centroid out vec4 light_clip;
out float reflectivity;
void main(){
 op=point;rest_p=(reference*vec4(point,1.)).xyz;vec4 w=model*vec4(point,1.0);
 world_pos=w.xyz; world_normal=normalize(normal_matrix*normal);
 albedo=pigment; material=finish; reflectivity=0.;texcoord=st;
 light_clip=sun_matrix*w; gl_Position=camera_matrix*w;
}
