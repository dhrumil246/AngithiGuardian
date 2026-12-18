# Angithi Guardian model house

Open **Angithi-House.btw** in BenchTwin. It includes the working firmware, six electronic parts, thirteen wires, nine wall sections and one mounting pad. Leave the original project saved separately. No additional model import is needed. The four walls are split into solid boxes to keep the openings clear. Each box has collide=yes, and the sensor, OLED and servo remain native electronic parts. Check the global collision setting and mounting height in the simulator. The sample showed no per-part collision flag for electronics.

The servo body is assigned to the pad with the same screw-mount setting as the supplied example. This is a mounting reference, not a hole pattern. The shaft points up in the design. The main project leaves its sweep free. Run the gas control through 10%, 50%, 90%, 50%, 10% and watch the servo and OLED. This is a simulated response only.

* **Preview.html** runs offline. Drag to orbit, use Window view to inspect the hinge and choose Act, Watch, then Baseline. The flap and horn rotate together in this independent preview. Electronic shapes and wiring are schematic.
* **Angithi-Fit-Closed.btw** and **Angithi-Fit-Open.btw** add a fixed panel to check the two endpoint clearances. Do not expect these fixed shapes to follow the servo. No servo-to-body drive binding was present in the sample.
* **models/Angithi-Window.urdf** is a separate mechanical assembly. Import on an empty bench and fix the room link. The window joint turns from 0 to 1.5708 radians with explicit collision geometries. It includes a nominal servo body. No electrical drive is bound to the joint.
* The standalone GLB and STL shell files are alternatives. GLB uses metres, STL uses millimetres. Verify the outer dimensions of 300 x 200 x 100 mm. Individual STL panel coordinates use the assembled origin. Avoid superimposing these on the native room.

## Physical fit

Use the PDF at actual size. Check the 50 mm reference. The design assumes 5 mm sheet for the walls. For another thickness t, side length is 200 minus 2t. Adjust the cable notch and servo standoff as well. Keep the space above the room open. No interior divider is needed.

The reference is a [TowerPro SG90 digital](https://towerpro.com.tw/product/sg90-7/). Measure the actual case, tabs, shaft offset, horn and screw before choosing mounting holes. The target shaft is 98 mm from the left outside edge and 14 mm from the rear outside edge. Adjust the pad thickness to position the flap bottom at 36 mm. Place the light card flap on a folded foot on the horn, with room for the retaining screw. The closed panel sits inside the opening, not flush against the wall. Confirm travel with the loose horn and panel before fastening. The simulation angles are nominal. Physical power wiring, stops, torque, clearances and attachment still need bench testing. Do not use the virtual VIN wiring as a physical power plan. Keep burning incense and other heat sources away from this model.

## Regeneration

Run model.py with Python, trimesh, numpy and manifold3d, then guide.py with reportlab. The input reference.btw is the supplied shape sample. For the offline preview install three 0.175.0 and esbuild 0.25.12 under build/room-web and run bundle.py on Windows. Firmware and wires are compared byte-for-byte during generation. The modeled wall sweep is checked every degree. Body bounds are estimates and exclude loose wires.
