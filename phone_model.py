"""Device profiles and deterministic mouse gesture state machine (no Qt dependency)."""
from dataclasses import dataclass
import devices as D
@dataclass(frozen=True)
class Profile:
    name:str; size:tuple; cutout:str; fps:int; aod:bool

def profiles():
    out={}
    for group,size in D.PRESETS.items():
        parts=['SE (2nd generation)','SE (3rd generation)','8'] if group.startswith('iPhone SE') else group.replace('iPhone ','').split(' / ')
        for part in parts:
            name='iPhone '+part
            cut='none' if part.startswith(('SE','8')) else 'island' if part.startswith(('14 Pro','15','16','17','Air')) and part!='16e' else 'small' if part.startswith(('13','14','16e')) else 'wide'
            pro='Pro' in part and part.startswith(('13','14','15','16','17'))
            aod=(pro and not part.startswith('13')) or part.startswith(('17','Air'))
            out[name]=Profile(name,size,cut,120 if pro or part.startswith(('17','Air')) else 60,aod)
    return out
PROFILES=profiles()
def profiles_for_device(group):
    size=D.PRESETS.get(group,D.PRESETS[D.DEFAULT])
    return [v for v in PROFILES.values() if v.size==size]

def default_profile(project):
    choices=profiles_for_device(project.get('device',D.DEFAULT))
    return next((v for v in choices if v.name==project.get('preview_model')),choices[0])

def cutout_geometry(profile,w):
    # Logical points, shared by editor and interactive preview.
    if profile.cutout=='none':return None
    if profile.cutout=='island':return (w/2-62,11,124,35,18)
    width=205 if profile.cutout=='wide' else 157
    return ((w-width)/2,-8,width,38,13)

class PhoneState:
    def __init__(self,aod=False):self.state='Lock';self.aod=aod
    def power(self):
        self.state='Lock' if self.state in ('AOD','Off') else ('AOD' if self.aod else 'Off');return self.state
    def tap(self):
        if self.state in ('AOD','Off'):self.state='Lock'
        return self.state
    def gesture(self,x,y,dx,dy):
        if self.state in ('AOD','Off'):return None
        if self.state=='Home' and y<.16 and dy>0:return 'Notifications' if x<.65 else 'Control'
        if self.state in ('Notifications','Control','Lock') and dy<0 and (y>.65 or self.state=='Lock'):return 'Home'
        if self.state=='Lock' and abs(dx)>abs(dy):return 'Widgets' if dx>0 else 'Camera'
        if self.state in ('Widgets','Camera') and abs(dx)>abs(dy):return 'Lock'
        if self.state in ('Widgets','Camera') and dy<0:return 'Home'
        return None
    def commit(self,target,progress,velocity=0):
        if target and (progress>=.32 or (progress>.08 and velocity>1.3)):self.state=target
        return self.state

def home_fraction(state):return float(state in ('Home','Control'))
