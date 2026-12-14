"""Parent transforms for composition groups. Child artwork keeps its depth plane."""
import math

import engine as E
from job_control import no_cancel


def initialize(group, members):
    if 'poses' in group or not members:
        return
    bounds = []
    for layer in members:
        x,y,scale,_,angle = E.pose5(layer,layer['poses']['Lock'])
        c,s = abs(math.cos(math.radians(angle))),abs(math.sin(math.radians(angle)))
        half_w = (c*layer['w']+s*layer['h'])*scale/2
        half_h = (s*layer['w']+c*layer['h'])*scale/2
        bounds.append((x-half_w,y-half_h,x+half_w,y+half_h))
    left = min(rect[0] for rect in bounds)
    bottom = min(rect[1] for rect in bounds)
    right = max(rect[2] for rect in bounds)
    top = max(rect[3] for rect in bounds)
    pivot = [(left+right)/2,(bottom+top)/2]
    group.update(pivot=pivot,w=max(1,right-left),h=max(1,top-bottom),
                 poses={state:[*pivot,1,1,0] for state in E.STATES})


def parent(project, layer):
    group = project.get('layer_folders',{}).get(layer.get('folder_id'))
    return group if group and 'poses' in group else None


def combine(pivot, transform, pose):
    px,py = pivot
    x,y,scale,opacity,angle = transform
    cx,cy,z,o,r = pose
    dx,dy = (cx-px)*scale,(cy-py)*scale
    c,s = math.cos(math.radians(angle)),math.sin(math.radians(angle))
    return [x+c*dx-s*dy,y+s*dx+c*dy,z*scale,o*opacity,r+angle]


def world_pose(project, layer, a, b, t):
    pose = E.pose5(layer,E.pose_at(layer,a,b,t))
    group = parent(project,layer)
    return combine(group['pivot'],E.pose_at(group,a,b,t),pose) if group else pose


def authored(group):
    if not group or 'poses' not in group:
        return False
    identity = [*group['pivot'],1,1,0]
    return any(list(pose) != identity for pose in group['poses'].values()) or bool(group.get('keys'))


def bake_layer(layer, group, *, endpoints_only=False):
    """Express a parent's motion as child poses, without exporting a raster group."""
    if not authored(group):
        return layer
    result = dict(layer)
    pivot = group['pivot']
    result['poses'] = {state:combine(pivot,group['poses'][state],E.pose5(layer,layer['poses'][state]))
                       for state in E.STATES}
    result.pop('rotation',None)
    if endpoints_only:
        result.pop('keys',None)
        return result

    # A rotating or scaling parent moves the child along a curve. Sample the composed
    # transform so a child keeps that trajectory when the exporter flattens the hierarchy.
    keys = {}
    for a in E.STATES:
        for b in E.STATES:
            if a == b:
                continue
            transition = a+'>'+b
            child_keys = layer.get('keys',{}).get(transition,{})
            parent_keys = group.get('keys',{}).get(transition,{})
            times = {float(key) for key in (*child_keys,*parent_keys)}
            if parent_keys or group['poses'][a] != group['poses'][b] or child_keys or layer.get('curves'):
                times.update(i/60 for i in range(1,60))
            if times:
                keys[transition] = {str(t):combine(pivot,E.pose_at(group,a,b,t),E.pose5(layer,E.pose_at(layer,a,b,t)))
                                    for t in sorted(times) if 0 < t < 1}
    result.update(keys=keys,ease='linear')
    result.pop('curves',None)
    result.pop('bezier',None)
    return result


def bake(project, *, endpoints_only=False, checkpoint=no_cancel):
    layers = []
    for layer in project['layers']:
        checkpoint()
        layers.append(bake_layer(layer,parent(project,layer),endpoints_only=endpoints_only))
    return dict(project,layers=layers)
