"""Logical composition sizes and native display pixels (portrait)."""
PRESETS = {
 'iPhone 12 / 12 Pro / 13 / 13 Pro / 14 / 16e': (390,844,1170,2532,3),
 'iPhone X / XS / 11 Pro': (375,812,1125,2436,3),
 'iPhone 12 mini / 13 mini': (375,812,1080,2340,3),
 'iPhone XR / 11': (414,896,828,1792,2),
 'iPhone XS Max / 11 Pro Max': (414,896,1242,2688,3),
 'iPhone 12 Pro Max / 13 Pro Max / 14 Plus': (428,926,1284,2778,3),
 'iPhone 14 Pro / 15 / 15 Pro / 16': (393,852,1179,2556,3),
 'iPhone 14 Pro Max / 15 Plus / 15 Pro Max / 16 Plus': (430,932,1290,2796,3),
 'iPhone 16 Pro / 17 / 17 Pro': (402,874,1206,2622,3),
 'iPhone 16 Pro Max / 17 Pro Max': (440,956,1320,2868,3),
 'iPhone SE (2 / 3) / 8': (375,667,750,1334,2),
 'iPhone Air': (420,912,1260,2736,3),
}
DEFAULT=next(iter(PRESETS))
def spec(p): return PRESETS.get(p.get('device'),PRESETS[DEFAULT])
def size(p): return spec(p)[:2]
def change(p,device):
    if device not in PRESETS: raise ValueError('Unknown device')
    w,h=size(p); nw,nh=PRESETS[device][:2]; factor=nw/w
    for l in p['layers']:
        l['w']*=factor;l['h']*=factor
        if l.get('particles'):l['w'],l['h']=nw,nh
        for pose in list(l['poses'].values())+[v for keys in l.get('keys',{}).values() for v in keys.values()]:
            pose[0]=pose[0]*nw/w;pose[1]=pose[1]*nh/h
    for group in p.get('layer_folders',{}).values():
        if 'poses' not in group:
            continue
        group['w']*=factor;group['h']*=factor
        group['pivot'][0]*=nw/w;group['pivot'][1]*=nh/h
        for pose in list(group['poses'].values())+[v for keys in group.get('keys',{}).values() for v in keys.values()]:
            pose[0]*=nw/w;pose[1]*=nh/h
    p['device']=device
