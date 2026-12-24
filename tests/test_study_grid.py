from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.grid_puzzle_service import solve_board,parse_board

def test_shortest_route_and_wall_avoidance():
    rows=["A#..","...a","...."]
    result=solve_board(rows)
    assert result["state"]=="solved" and result["moves"]==4
    frames=result["frames"]
    assert frames[0]["A"]==[0,0] and frames[-1]["A"]==[1,3]
    assert all(tuple(f["A"])!=(0,1) for f in frames)
    for a,b in zip(frames,frames[1:]):
        assert sum(abs(x-y) for x,y in zip(a["A"],b["A"]))==1

def test_two_tokens_never_share_cells_or_swap():
    rows=["A..b","....","B..a"]
    result=solve_board(rows)
    assert result["state"]=="solved"
    frames=result["frames"]
    assert frames[-1]=={"A":[2,3],"B":[0,3]}
    for a,b in zip(frames,frames[1:]):
        assert b["A"]!=b["B"]
        assert not (a["A"]==b["B"] and a["B"]==b["A"])
        for k in ("A","B"):
            assert sum(abs(x-y) for x,y in zip(a[k],b[k]))<=1

def test_unreachable_and_invalid_boards(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    assert c.post("/study-grid/solve",json={"rows":["A#","a."]}).json()["state"]=="solved"
    assert c.post("/study-grid/solve",json={"rows":["A#","#a"]}).json()["state"]=="no_solution"
    for rows in (["AA","a."],["A.",".."],["A..","a."],["A!","a."],["A..........","a.........."]):
        assert c.post("/study-grid/solve",json={"rows":rows}).status_code==422
    inspected=c.post("/study-grid/inspect",json={"rows":["A#..","...a","...."]}).json()
    assert inspected["wall_count"]==1 and inspected["free_cells"]==11
    assert inspected["tokens"]=={"A":[0,0]}

def test_corridor_swap_is_impossible_without_space():
    result=solve_board(["AB","#b","#a"])
    # A and B cannot pass each other in a one-cell-wide corridor.
    assert result["state"]=="no_solution"
