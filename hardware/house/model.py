"""Generate open-room geometry. Millimetres, X right, Y rear, Z up."""
from pathlib import Path
import xml.etree.ElementTree as ET
from itertools import combinations
import numpy as np
import trimesh as tm
import math, zlib, re

root = Path(__file__).resolve().parent
out = root / "models"
out.mkdir(exist_ok=True)
# Each row is a convex collision box from minimum corner to maximum corner.
panels = {
    "Rear": [(-150,95,0,-55,100,100), (21,95,0,150,100,100),
             (-55,95,0,21,100,34), (-55,95,84,21,100,100)],
    "Right": [(145,-95,0,150,95,100)],
    "Front": [(-150,-100,0,150,-95,100)],
    "Left": [(-150,-95,0,-145,-43,100),(-150,-7,0,-145,95,100),
             (-150,-43,24,-145,-7,100)]
}
hinge = np.array([-52,86,36])
leaf = (0,-1,0,70,1,46)
def box(row):
    lo, hi = np.array(row).reshape(2,3)
    m = tm.creation.box(extents=hi-lo)
    m.apply_translation((lo+hi)/2)
    return m

def united(rows):
    meshes = [box(row) for row in rows]
    return tm.boolean.union(meshes, engine="manifold") if len(rows)>1 else meshes[0]

def stl(name,mesh):
    assert mesh.is_volume and mesh.is_watertight
    mesh.export(out / (name+".stl"))

def triple(x):
    return " ".join(f"{i/1000:.6f}" for i in x)

def geometry(link, row, color):
    lo,hi = np.array(row).reshape(2,3)
    for tag in ("visual","collision"):
        elem=ET.SubElement(link,tag)
        ET.SubElement(elem,"origin",xyz=triple((lo+hi)/2),rpy="0 0 0")
        ET.SubElement(ET.SubElement(elem,"geometry"),"box",size=triple(hi-lo))
        if tag=="visual":
            ET.SubElement(elem,"material",name=color)

robot=ET.Element("robot",name="Angithi")
for key,col in [("ivory","0.95 0.88 0.74 1"),("teal","0.03 0.43 0.42 1")]:
    ET.SubElement(ET.SubElement(robot,"material",name=key),"color",rgba=col)
walls=ET.SubElement(robot,"link",name="room")
scene=tm.Scene()
for name,rows in panels.items():
    for r in rows:
        geometry(walls,r,"ivory")
    panel=united(rows)
    stl(name,panel)
    # Convert CAD Z-up millimetres to glTF Y-up metres.
    panel.apply_transform(tm.transformations.rotation_matrix(-math.pi/2,[1,0,0]))
    panel.apply_scale(.001)
    panel.visual=tm.visual.TextureVisuals(material=tm.visual.material.PBRMaterial(
        name=name,baseColorFactor=[242,225,192,255],metallicFactor=0.,roughnessFactor=.89))
    scene.add_geometry(panel,node_name=name,geom_name=name)
scene.export(out/"Angithi-Room.glb")
shell=united(sum(panels.values(),[]))
stl("Angithi-Room",shell)
assert np.allclose(shell.extents,[300,200,100])
assert abs(shell.volume-((300+190)*2*100-76*50-36*24)*5)<.1
assert np.allclose(tm.load_scene(out/"Angithi-Room.glb").extents,[.3,.1,.2])
sash=ET.SubElement(robot,"link",name="shutter")
geometry(sash,leaf,"teal")
geometry(walls,(-54,84,33,-50,88,34),"teal")
geometry(sash,(0,-2,-2,14,2,0),"teal")
geometry(walls,(-81,68,0,-39,94,4),"ivory")
geometry(walls,(-69.5,79.9,4,-46.5,92.1,33),"teal")
inertia=ET.SubElement(sash,"inertial")
ET.SubElement(inertia,"origin",xyz="0.035 0 0.023")
ET.SubElement(inertia,"mass",value="0.005")
ET.SubElement(inertia,"inertia",ixx="0.000000883",iyy="0.000002923",izz="0.000002043",ixy="0",ixz="0",iyz="0")
joint=ET.SubElement(robot,"joint",name="window",type="revolute")
ET.SubElement(joint,"parent",link="room")
ET.SubElement(joint,"child",link="shutter")
ET.SubElement(joint,"origin",xyz=triple(hinge),rpy="0 0 0")
ET.SubElement(joint,"axis",xyz="0 0 1")
ET.SubElement(joint,"limit",lower="0",upper=str(math.pi/2),effort="0.1",velocity="1.57")
ET.indent(robot)
ET.ElementTree(robot).write(out/"Angithi-Window.urdf",encoding="utf-8",xml_declaration=True)
assert len(ET.parse(out/"Angithi-Window.urdf").findall(".//collision"))==14
# The entire sash lies within the jambs, even at its diagonal maximum.
assert hinge[0]-1>-55 and hinge[0]+math.hypot(70,1)<21
assert hinge[2]>34 and hinge[2]+46<84
assert hinge[1]+math.hypot(70,1)<355.6/2
for a in range(91):
    flap=box(leaf)
    flap.apply_transform(tm.transformations.rotation_matrix(math.radians(a),[0,0,1]))
    flap.apply_translation(hinge)
    assert tm.boolean.intersection([shell,flap],engine="manifold").volume==0

# Preserve the user's confirmed electronic endpoints, firmware and shape schema.
raw=(root/'reference.btw').read_bytes()
original,footer=raw.split(b'@END ')
assert zlib.crc32(original)==int(footer.split(b'crc32=')[1],16)
header,rest=original.decode().split('@BODY ',1)
template,connections=rest.split('@WIRE ',1)
header=header.replace("Window servo","Open house").replace("gas=78","gas=10")
header=header.replace("esp32 x=-67 z=48","esp32 x=-66 z=25")
header=header.replace("servo x=-48 z=-48","servo x=-58 z=-86").replace('mount="u23"', 'mount="u47"')
def solid(i,name,row,color):
    a,b,c,d,e,f=row
    text=f'@BODY u{i} shape-box x={(a+d)/2:g} z={-(b+e)/2:g} rot=0 label="{name}"\n'
    text+=template[template.index("  +set"):]
    text=text.replace("w=92 d=77 h=20 y=2",f"w={d-a:g} d={e-b:g} h={f-c:g} y={c:g}")
    return text.replace("#5b6470",color).replace("radius=3 ","radius=0 ")
walls=""
for i,(name,row) in enumerate(((n+str(j+1),r) for n,rs in panels.items() for j,r in enumerate(rs)),38):
    walls+=solid(i,name,row,"#ebd8b7" if name not in ["Rear4","Left3"] else "#126c69")
walls+=solid(47,'Servo base',(-81,68,0,-39,94,4),"#c57745")
for name,parts in [('Angithi-House',walls),('Angithi-Fit-Closed',walls+solid(48,'Closed clearance',(-52,85,36,18,87,82),"#167e78")),('Angithi-Fit-Open',walls+solid(48,'Open clearance',(-53,86,36,-51,156,82),"#167e78"))]:
    n=parts.count("@BODY ")
    body=(header.replace("next=37",f"next={37+n}")+parts+'@WIRE '+connections).encode()
    assert body.count(b'collide=yes')==n and body.count(b'@WIRE ')==13
    assert body.split(b'@WIRE ',1)[1]==original.split(b'@WIRE ',1)[1]
    (root/(name+'.btw')).write_bytes(body+f"@END parts={6+n} wires=13 crc32={zlib.crc32(body):08X}\n".encode())
    print(name,n,'collision solids')
stl("Servo-base",box((-81,68,0,-39,94,4)))
stl("Flap",box(leaf))
# Nominal part footprints, not manufacturer dimensions.
sizes={"esp32":(56,30),"servo":(34,16),"oled":(29,29),"mq2":(40,32),"res":(20,6)}
bounds=[]
for kind,x,z in re.findall(r'@PART u\d+ (\S+) x=(-?\d+) z=(-?\d+)',body.decode()):
    dx,dy=sizes[kind]
    x,y=int(x),-int(z)
    bounds.append((x-dx/2,y-dy/2,x+dx/2,y+dy/2))
assert len(bounds)==6
for l,b,r,t in bounds:
    assert l>-145 and r<145 and b>-95 and t<95
for a,b in combinations(bounds,2):
    assert a[2]<=b[0] or b[2]<=a[0] or a[3]<=b[1] or b[3]<=a[1],(a,b)
print("Verified four panel solids, shell volume, GLB scale, 91 hinge positions and six estimated footprints")
