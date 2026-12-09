def cubic(t,a,b):
    return 3*(1-t)**2*t*a+3*(1-t)*t*t*b+t**3

def ease(t,points):
    t=max(0,min(1,t))
    if t in (0,1):return t
    x1,y1,x2,y2=points
    lo,hi=0.,1.
    for _ in range(25):
        m=(lo+hi)/2
        if cubic(m,x1,x2)<t:lo=m
        else:hi=m
    return cubic((lo+hi)/2,y1,y2)
