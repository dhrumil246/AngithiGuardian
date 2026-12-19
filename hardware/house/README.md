# Angithi Guardian model house

Use the offline preview to check the window swing before cutting the panels. The physical prototype uses an MG90S. The templates were drawn for an SG90, so check the mounting dimensions first.

* **Preview.html** runs offline. Drag to orbit, use Window view to inspect the hinge and choose Act, Watch, then Baseline. The flap and horn rotate together in this independent preview. Electronic shapes and wiring are schematic.
* **models/Angithi-Window.urdf** is a separate mechanical assembly. Import on an empty bench and fix the room link. The window joint turns from 0 to 1.5708 radians with explicit collision geometries. It includes a nominal servo body. No electrical drive is bound to the joint.
* The standalone GLB and STL shell files are alternatives. GLB uses metres, STL uses millimetres. Verify the outer dimensions of 300 x 200 x 100 mm. Individual STL panel coordinates use the assembled origin. Avoid superimposing these on the native room.

## Physical fit

Use the PDF at actual size. Check the 50 mm reference. The design assumes 5 mm sheet for the walls. For another thickness t, side length is 200 minus 2t. Adjust the cable notch and servo standoff as well. Keep the space above the room open. No interior divider is needed.

The reference is a [TowerPro SG90 digital](https://towerpro.com.tw/product/sg90-7/). Measure the actual case, tabs, shaft offset, horn and screw before choosing mounting holes. The target shaft is 98 mm from the left outside edge and 14 mm from the rear outside edge. Adjust the pad thickness to position the flap bottom at 36 mm. Place the light card flap on a folded foot on the horn, with room for the retaining screw. The closed panel sits inside the opening, not flush against the wall. Confirm travel with the loose horn and panel before fastening. The simulation angles are nominal. Physical power wiring, stops, torque, clearances and attachment still need bench testing. Power the servo separately with a common ground. Keep burning incense and other heat sources away from this model.

## Regeneration

Run `model.py` with Python, trimesh, numpy and manifold3d to generate the mechanical models and check the sash clearance at each degree from 0 to 90. The six electronic footprints are estimates and exclude loose wires. Run `guide.py` with ReportLab for the printable plans. To rebuild the offline preview on Windows, install three 0.175.0 and esbuild 0.25.12 under `build/room-web` and run `bundle.py`.
