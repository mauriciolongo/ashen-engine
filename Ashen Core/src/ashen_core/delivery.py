# SPDX-License-Identifier: Apache-2.0
"""Experimental RGB8 sample reduction, OpenGL 3.3. No dependencies on a specific set.

The display is an ordinary single-sample RGBA8 display. Each finished sample is
copied without filtering. Half float represents every integer from 0 through 2048;
this path is deliberately limited to eight samples (8*255=2040). Resolve is
performed *after* tone mapping and display quantisation, not in linear light.
The caller owns a keep() stack and must rebind texture unit 0 in each sample.
"""
from collections import deque
import moderngl as gl
import numpy as np

VERT='''#version 330
void main(){
 vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
 gl_Position=vec4(p*2.-1.,0,1);
}'''
ADD='''#version 330
uniform sampler2D src;out vec4 value;
void main(){
 vec3 pixel=texelFetch(src,ivec2(gl_FragCoord.xy),0).rgb;
 value=vec4(floor(pixel*255.+.5),0.);
}'''
MEAN='''#version 330
uniform sampler2D src; uniform int samples; uniform bool half_up;out vec4 value;
void main(){
 ivec3 sum=ivec3(texelFetch(src,ivec2(gl_FragCoord.xy),0).rgb);
 // Match NumPy rint: exact halves round to EVEN, not always upwards.
 ivec3 q=sum/samples;
 ivec3 twice=2*(sum-q*samples);
 ivec3 mean=half_up ? (sum+ivec3(samples/2))/samples : q+ivec3(greaterThan(twice+(q & ivec3(1)),ivec3(samples)));
 value=vec4(vec3(mean)/255.,1.);
}'''

class Resolve:
    """Accumulate one to eight RGB8 samples, then overwrite display with the mean."""
    def __init__(self, ctx, display, keep, *, rounding='even'):
        if rounding not in ('up', 'even'):
            raise ValueError('Expected up or even')
        self.ctx, self.display = ctx, display
        self.color = keep(ctx.texture(display.size, 4, dtype='f1'))
        self.copy = keep(ctx.framebuffer([self.color]))
        self.sum = keep(ctx.texture(display.size, 4, dtype='f2'))
        self.total = keep(ctx.framebuffer([self.sum]))
        self.color.filter = self.sum.filter = (gl.NEAREST, gl.NEAREST)

        def make(fragment):
            p = keep(ctx.program(vertex_shader=VERT, fragment_shader=fragment))
            p['src'] = 0
            return keep(ctx.vertex_array(p, [])), p

        self.add_vao, _ = make(ADD)
        self.mean_vao, self.mean = make(MEAN)
        self.mean['half_up'] = rounding == 'up'
        self.n = 0

    def add(self):
        if self.n >= 8:
            raise ValueError('At most eight samples')
        c = self.ctx
        c.scissor = None
        c.copy_framebuffer(self.copy, self.display)
        self.total.use()
        if not self.n:
            self.total.clear()
        self.color.use(0)
        c.enable_only(gl.BLEND)
        c.blend_equation = gl.FUNC_ADD
        c.blend_func = gl.ONE, gl.ONE
        self.add_vao.render(vertices=3)
        c.disable(gl.BLEND)
        c.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
        self.n += 1

    def finish(self):
        if not self.n:
            raise ValueError('Missing samples')
        self.display.use()
        self.sum.use(0)
        self.mean['samples'] = self.n
        self.mean_vao.render(vertices=3)
        self.n = 0


class Downloads:
    """Bounded FIFO on the GL thread. read() synchronizes before slot reuse."""
    def __init__(self, ctx, display, keep, slots=3):
        if type(slots) is not int or not 1 <= slots <= 4:
            raise ValueError('Choose 1 to 4 slots')
        self.display = display
        w, h = display.size
        self.shape = (h, w, 3)
        self.free = deque(keep(ctx.buffer(reserve=w*h*3, dynamic=True)) for _ in range(slots))
        self.busy = deque()

    def submit(self, key):
        slot = self.free.popleft()
        self.display.read_into(slot, components=3, alignment=1)
        self.busy.append((key, slot))
        if not self.free:
            return self.collect()

    def collect(self):
        key, slot = self.busy.popleft()
        data = slot.read()
        self.free.append(slot)
        return key, np.frombuffer(data, 'u1').reshape(self.shape)[::-1]
