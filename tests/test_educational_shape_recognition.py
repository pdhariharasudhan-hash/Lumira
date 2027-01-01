from io import BytesIO
from fastapi.testclient import TestClient
from app.main import app
from PIL import Image,ImageDraw

def png(image):
    b=BytesIO();image.save(b,format="PNG");return b.getvalue()

def test_real_shape_recognition_from_selected_pixels(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    image=Image.new("RGB",(300,180),"white")
    d=ImageDraw.Draw(image)
    d.rectangle((15,15,64,64),fill="red")
    d.ellipse((95,10,144,59),fill="blue")
    d.polygon([(205,12),(178,65),(232,65)],fill="black")
    d.rectangle((25,110,85,135),fill="purple")
    # L shape is intentionally not a supported class.
    d.rectangle((175,100,187,150),fill="black")
    d.rectangle((175,139,219,150),fill="black")
    path="/local-voice-device/shapes"
    def send(content,confirmed=True):
        return c.post(path,data={"confirmed":str(confirmed).lower()},files={"image":("shapes.png",content,"image/png")})
    assert send(png(image),False).status_code==409
    response=send(png(image))
    assert response.status_code==200,response.text
    result=response.json()
    assert result["width"]==300 and result["height"]==180
    objects=result["objects"]
    assert sorted(x["kind"] for x in objects)==["circle","rectangle","square","triangle","unknown"]
    circle=next(x for x in objects if x["kind"]=="circle")
    assert circle["box"]=={"x":95,"y":10,"width":50,"height":50}
    assert send(png(Image.new("RGB",(32,32),"white"))).json()["objects"]==[]
    assert send(png(Image.new("RGB",(513,32),"white"))).status_code==422
    assert send(b"invalid").status_code==422
