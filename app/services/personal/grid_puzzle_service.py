"""Educational board-game planning. No real-world coordinates, sensors or hardware interfaces."""
from collections import deque
from itertools import product

LIMIT=8
MAX_STATES=6000
MOVES=((0,1),(1,0),(0,-1),(-1,0))

def parse_board(rows):
    if not isinstance(rows,list) or not 2<=len(rows)<=LIMIT or any(not isinstance(r,str) for r in rows):
        raise ValueError("Use a rectangular board with 2 to 8 rows")
    width=len(rows[0])
    if not 2<=width<=LIMIT or any(len(r)!=width or any(c not in ".#ABab" for c in r) for r in rows):
        raise ValueError("Use 2 to 8 columns and only . # A B a b")
    starts={}; goals={}; walls=set()
    for y,row in enumerate(rows):
        for x,c in enumerate(row):
            if c=="#":walls.add((y,x))
            if c in "ABab":
                target=starts if c.isupper() else goals
                key=c.upper()
                if key in target:raise ValueError("Each token and target must occur once")
                target[key]=(y,x)
    if not starts or starts.keys()!=goals.keys() or "A" not in starts:
        raise ValueError("Include A and a, and optionally B and b")
    return len(rows),width,walls,starts,goals

def neighbors(p,h,w,walls,wait=False):
    y,x=p
    for dy,dx in MOVES+(((0,0),) if wait else ()):
        q=y+dy,x+dx
        if 0<=q[0]<h and 0<=q[1]<w and q not in walls:
            yield q

def solve_board(rows):
    h,w,walls,starts,goals=parse_board(rows)
    labels=sorted(starts)
    initial=tuple(starts[x] for x in labels)
    target=tuple(goals[x] for x in labels)
    parent={initial:None}; frontier=deque([initial]); found=None
    while frontier:
        state=frontier.popleft()
        if state==target:
            found=state
            break
        for next_state in product(*(neighbors(p,h,w,walls,True) for p in state)):
            if len(set(next_state))!=len(next_state) or next_state in parent:
                continue
            if len(state)==2 and next_state==(state[1],state[0]):
                continue
            if len(parent)>=MAX_STATES:
                return {"success":True,"state":"search_limit","frames":[],"visited_states":len(parent),"scope":"educational board only"}
            parent[next_state]=state
            frontier.append(next_state)
    if found is None:
        return {"success":True,"state":"no_solution","frames":[],"visited_states":len(parent),"scope":"educational board only"}
    frames=[]
    while found is not None:
        frames.append({name:list(p) for name,p in zip(labels,found)})
        found=parent[found]
    frames.reverse()
    return {"success":True,"state":"solved","frames":frames,"moves":len(frames)-1,"visited_states":len(parent),
            "scope":"educational board only; no physical device commands"}

def inspect_board(rows):
    h,w,walls,starts,goals=parse_board(rows)
    return {"success":True,"height":h,"width":w,"wall_count":len(walls),"free_cells":h*w-len(walls),
            "tokens":{k:list(v) for k,v in starts.items()},"targets":{k:list(v) for k,v in goals.items()},
            "scope":"explicitly entered board cells; not real environment perception"}
