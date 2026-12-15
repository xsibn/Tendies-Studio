"""Continuous rotation for image layers, independent of the transition playhead."""
import math
import xml.etree.ElementTree as ET


def supports_spin(layer):
    return bool(layer and not layer.get('is_null') and layer.get('image') and not layer.get('frames') and not layer.get('particles'))


def spin_rpm(layer):
    if not supports_spin(layer):
        return 0
    rpm = float(layer.get('spin_rpm', 0))
    return max(-120, min(120, rpm)) if math.isfinite(rpm) else 0


def spin_angle(layer, elapsed):
    return (-spin_rpm(layer) * 6 * elapsed) % 360


def anchor_offset(layer, pose):
    u,v = layer.get('anchor',(.5,.5))
    x = (u-.5)*layer['w']*pose[2]
    y = (.5-v)*layer['h']*pose[2]
    angle = math.radians(pose[4])
    c,s = math.cos(angle),math.sin(angle)
    return x*c-y*s,x*s+y*c


def retain_anchor(layer, before, after):
    if 'anchor' in layer:
        ox,oy = anchor_offset(layer,before)
        nx,ny = anchor_offset(layer,after)
        after[0] += ox-nx
        after[1] += oy-ny
    return after


def spun_pose(layer, pose, elapsed):
    angle = spin_angle(layer,elapsed)
    if not angle:
        return pose
    result = list(pose)
    result[4] += angle
    return retain_anchor(layer,pose,result)


def caml_pose(layer, pose):
    if 'anchor' not in layer:
        return pose
    dx,dy = anchor_offset(layer,pose)
    return [pose[0]+dx,pose[1]+dy,*pose[2:]]


def add_spin_animation(element, layer, tag):
    rpm = spin_rpm(layer)
    if not rpm:
        return
    animations = ET.SubElement(element,tag('animations'))
    animation = ET.SubElement(animations,tag('animation'),type='CAKeyframeAnimation',
                              keyPath='transform.rotation.z',additive='1',calculationMode='linear',
                              beginTime='1e-100',duration=str(60/abs(rpm)),repeatCount='inf',
                              removedOnCompletion='0',fillMode='both')
    values = ET.SubElement(animation,tag('values'))
    times = ET.SubElement(animation,tag('keyTimes'))
    for i in range(5):
        phase = i/4
        ET.SubElement(values,tag('real'),value=str(-math.copysign(math.tau,rpm)*phase))
        ET.SubElement(times,tag('real'),value=str(phase))
