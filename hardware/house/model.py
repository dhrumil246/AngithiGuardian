"""Generate open-room geometry. Millimetres, X right, Y rear, Z up."""
from pathlib import Path
import xml.etree.ElementTree as ET
from itertools import combinations
import numpy as np
import trimesh as tm
import math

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

stl("Servo-base",box((-81,68,0,-39,94,4)))
stl("Flap",box(leaf))
# Nominal part footprints, not manufacturer dimensions.
# (name, centre x, centre y, width, depth), all in mm in the room frame.
footprints = [
    ("ESP32", -66, -25, 56, 30),
    ("MQ-2", -8, 11, 40, 32),
    ("R1", -38, -1, 20, 6),
    ("R2", -60, -1, 20, 6),
    ("OLED", -75, 31, 29, 29),
    ("Servo", -58, 86, 34, 16),
]
bounds = {}
for name, x, y, width, depth in footprints:
    left, right = x - width/2, x + width/2
    bottom, top = y - depth/2, y + depth/2
    assert -145 < left < right < 145 and -95 < bottom < top < 95, name
    bounds[name] = (left, bottom, right, top)
for (first, a), (second, b) in combinations(bounds.items(), 2):
    assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (first, second)
print("Verified four panel solids, shell volume, GLB scale, 91 hinge positions and six estimated footprints")
