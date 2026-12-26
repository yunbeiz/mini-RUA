Episode 1 (the benchmark's check of the final scene: FAILURE):
1. When a move stalls, the gripper is touching something: before your next attempt, use the stall position and a close-up look to locate what blocked it, instead of retrying small variations of the same approach.
2. Keep yaw near 0 and change it in small steps through intermediate values, because commanding yaw near ±π can leave the wrist stuck at a joint limit that costs many turns to undo.
3. When handles are stacked so that a top-down or straight-in grasp keeps hitting a neighbour, open the drawer by hooking a finger or the closed gripper behind the handle and pulling, and check the front image after every pull to see which drawer actually moved.

Episode 2 (the benchmark's check of the final scene: SUCCESS):
none

Episode 3 (the benchmark's check of the final scene: SUCCESS):
1. The wrist camera looks ahead of the gripper, so from high up an object that appears a little above the bottom centre of its image is already roughly under the gripper: descend partway and re-centre until the object sits between the fingertips at the bottom edge, rather than repeatedly shifting toward +x on that cue.
2. After every close, check the measured width (near zero means the gripper closed on nothing) and the front view before lifting or retrying, so that a miss, or a grab of the wrong object, is caught at once instead of after several blind retries.
3. For a tall object, plan to close on its upper part a few centimetres below its top; a stall on the way down means you are sitting on the object, so re-centre over it (or close right there if it is already between the fingers) instead of pushing lower.

Episode 4 (the benchmark's check of the final scene: FAILURE):
1. When a drawer handle stands close to the cabinet face and open-finger descents keep stalling on the bar or the cabinet top, stop retrying: hook it instead by lowering the closed gripper into the gap between face and bar and dragging in the pull direction in small steps.
2. Before releasing into a drawer, find the open cavity in the images (it lies on the cabinet side of the handle, not over the handle), centre the object over the middle of that cavity, and treat a stalled descent as a sign you are resting on the rim or front edge, so shift over the cavity rather than release.
3. If the final images show the object tilted, perched on an edge, or off-centre from the destination, regrasp and re-place it instead of finishing, because only an object resting within 3 cm of the destination's centre counts.

Episode 5 (the benchmark's check of the final scene: SUCCESS):
1. Before descending to grasp, hover above the object and nudge the gripper until the wrist image shows the object at the bottom centre between the fingertips, because objects near the middle of that image are well ahead in +x, and guessing from the first view caused two missed grasps.
2. Do sideways moves only at a height clearly above the object's rim, since moving sideways at grasp height hits the object and stalls.
3. Before releasing an object, check in the wrist and front views that it is centred over the destination, so you don't have to regrasp and shift it afterwards.

Episode 6 (the benchmark's check of the final scene: FAILURE):
1. Before moving, work out each object's world position from a wrist view taken at a known high pose, and check that estimate against the result after every push; guessing coordinates from the front image wasted most of this episode on lowering beside, onto, or past the object.
2. When a move stalls short in z or x, something tall is in the way (furniture, handles, or the arm's own reach limit), so lift high, approach from the open side, and only then descend straight down to push height rather than retrying slightly different targets.
3. For a "front of" or "next to" target, keep pushing until the object nearly touches the reference object's edge, and confirm with a close-up that its centre sits in that region before finishing, because leaving a visible gap can leave the centre outside the scored area.

Episode 7 (the benchmark's check of the final scene: FAILURE):
1. Fix the object's position once, from a high wrist view where it is clearly visible, by turning its pixel offset into metres for that height, then descend straight down and close. At low heights the object hides under or behind the fingertips, so re-estimating from those views only sends you around in circles.
2. After two empty grasps, stop guessing new spots and measure the error directly: use a 'look' close-up in the front camera to compare the fingertips with the object, or step through a small fixed grid along the axis you are most unsure of, and check the measured width after each close.
3. A descent that stalls a centimetre or two above the target is the fingers reaching the table, not proof the object is between them, so a miss at that height is a horizontal error; and since the episode can end without warning, switch strategy early rather than repeating near-identical attempts.

Episode 8 (the benchmark's check of the final scene: SUCCESS):
1. Before twisting or pulling anything you have closed the gripper on, check the measured width to confirm it is holding the part (a few centimetres open) rather than fully shut on air, and grip low enough on short parts to get a firm hold.
2. When a twist has no visible effect, re-grip and turn the opposite way rather than repeating the same rotation.
3. Estimate a small part's position from the front camera first (objects higher in that image are nearer the robot), then centre it in the wrist view, rather than probing with several blind moves.

Episode 9 (the benchmark's check of the final scene: SUCCESS):
1. Before grasping, find how wrist-image positions map to world positions: take one look, make one small known move_by, and see how far objects shift. Early in this episode the gripper was repeatedly sent toward where the object only seemed to be, which wasted about ten grasp attempts.
2. Descend to just above grasp height and check the front and close-up wrist views to confirm that one finger is inside and one outside the object's wall before closing. A "done" result says nothing about contact, so read the measured width after closing to catch misses at once.
3. When a grasp misses, change the position in one direction based on what the images show, in steps of 1–3 cm. Large jumps between guesses (here x moved between -0.15 and -0.025) caused repeated misses.

Episode 10 (the benchmark's check of the final scene: FAILURE):
1. Before closing the gripper, lower it open until the target sits at the bottom centre of the wrist image between the fingertips, with no other object in that gap. After closing, read the measured width to confirm a grasp (between fully closed and fully open) before lifting, rather than lifting blind and inspecting afterwards.
2. When a lowering move stalls while carrying an object, the object has hit an edge or obstacle, so don't release there. Re-centre it over the destination using the front and wrist views, lower until it nearly touches, and only then open, so it isn't dropped from height and tipped over.
3. Before finishing, check in the front view that the object rests stably at the destination's centre (within 3 cm). If it is leaning or off-centre, re-grasp and re-place it rather than stopping on an unconfirmed placement.

Episode 11 (the benchmark's check of the final scene: SUCCESS):
1. Before the first grasp, hover high enough that the target and its surroundings show in the wrist view, and get its centre from that view; after each close, check the measured width and the wrist image before lifting or retrying, because a near-zero width means a miss and several blind retries were wasted.
2. To pick a bowl-like object by its rim, set the yaw so the fingers close across the wall (radially), straddle one wall from just outside it, and descend to just below the rim top.
3. When carrying an object held off-centre, place it so the object's centre (grip point plus the grip-to-centre offset) is over the destination, and open the gripper only a few centimetres above the surface, so it does not tip or land off-target.

Episode 12 (the benchmark's check of the final scene: FAILURE):
1. When you grip a bowl or similar object by its rim, the object's centre sits several centimetres from the fingertip point, so work out that offset when you pick it up and place the gripper at the destination centre plus that offset, rather than lining up the gripper itself or nudging the object afterwards.
2. To pinch a thin wall, choose the yaw so the fingers close across the wall's thickness, straddling it on either side, not along it; that grasp held on the first try where the other orientation missed.
3. Before finishing, lift straight up above the destination and compare the object's centre with the destination's centre in both the wrist view and a front close-up; if they differ by more than about 2 cm, re-grasp and correct along both x and y before declaring success.

Episode 13 (the benchmark's check of the final scene: SUCCESS):
1. After every close, read the measured width before lifting or carrying: a width near zero means the fingers closed on nothing, so re-locate the object instead of repeating blind lifts and carries.
2. Before descending to grasp, use small relative moves to bring the object to the bottom-centre of the wrist image, where the spot under the gripper is, and cross-check it in the front view, rather than guessing a world position from one image and grasping at an offset from it.
3. After lifting a held object, confirm it is still between the fingers (from the width and the images) before carrying it to the destination, so a slipped grasp is caught at the pickup spot rather than after a wasted transport.

Episode 14 (the benchmark's check of the final scene: FAILURE):
1. The wrist camera looks ahead, so anything cut off at the bottom edge of its image is already under or behind the fingers; before descending to grasp, raise the gripper until the whole object is visible in the wrist view and work out its centre from that, or the grasps land too far toward +x and miss again and again.
2. After closing on an object, read the measured width before lifting: a width near zero means a miss, so adjust and retry right there instead of lifting and re-surveying.
3. Before finishing, hover high and centred over the destination and check in the wrist view that the placed object's centre matches the destination's centre to within a few centimetres, because the angled front view hides offsets big enough to fail the 3 cm check.

Episode 15 (the benchmark's check of the final scene: FAILURE):
1. When a descent stalls at the same height again and again, something wider than the fingertips (the hand, or the cabinet or drawer edge above the target) is blocking it, so stop nudging sideways and remove the cause first, for example by pulling a half-open drawer fully out by its handle so the object is clear of any overhang.
2. Close the gripper only once the wrist view shows the fingertips straddling the object's rim below its lip, and right after closing read the measured width (near zero means it missed) to decide whether to lift or retry, rather than closing wherever a stall happened to stop the hand.
3. Before sideways moves near furniture, lift well clear of it and keep watching the front view, because bumping a drawer or cabinet with the hand or fingers pushes it shut, moves the target and wastes many turns, which cost this episode the turns it needed to finish.

Episode 16 (the benchmark's check of the final scene: FAILURE):
1. After every close, read the measured width before doing anything else: a width near zero means the fingers closed on nothing, so re-measure where the object is instead of nudging the last guess by a few millimetres and repeating a blind grasp.
2. Before closing, stop a few centimetres above the object and look with the wrist camera to confirm the wall or rim actually sits between the fingertips at the bottom centre of the image; that view is centred ahead of the fingers, so an object high in the image is further toward +x than the gripper, not under it.
3. After releasing, compare the object's centre with the destination's centre in the front view and keep correcting until they match within about 3 cm, because merely resting on the destination is not enough to pass.

Episode 17 (the benchmark's check of the final scene: FAILURE):
1. Make every sideways move at a height that clears all tall nearby obstacles, and approach a grasp straight down from there. After any stall, first retreat the way you came, back toward the robot and upward, and don't chain grip and lift commands after a descent that stalled.
2. Before each descent, hover high and check that the wrist view puts the chosen rim at the bottom centre between the fingertips. After any contact, look from high above again to re-locate the target, because collisions push objects away from where you last estimated them.
3. Leave yaw alone for round objects like bowls, since any yaw grips a rim equally well, and only rotate the wrist when it is clear of obstacles; rotating near them jammed the wrist at a yaw it could not undo, and the later attempts failed with it.

Episode 18 (the benchmark's check of the final scene: SUCCESS):
1. Before descending to grasp, centre the part you mean to pinch (for example a bowl's rim wall) at the bottom-centre of the wrist image between the fingertips, nudging in small steps and re-checking the image, rather than guessing from the front view and retrying blind.
2. After closing the gripper, read the measured width before lifting, since a fully closed width means a miss; reopen and correct the position right there instead of lifting and discovering the miss later.
3. When an object is held off-centre (such as by its rim), place it so the object's centre, not the gripper, lands on the destination centre by adding the grip-to-centre offset, and confirm in the wrist view that it sits over the target before releasing low.

Episode 19 (the benchmark's check of the final scene: SUCCESS):
1. For a bowl, close the gripper on the rim nearest the robot, turning yaw so the fingers straddle the rim wall, rather than reaching for the far rim near the arm's workspace edge.
2. A "stalled" result where z stops well above the target means the pose is out of reach, so change the approach (nearer grasp point, different yaw) instead of retrying nearly the same pose.
3. After grasping, carry the object low over the destination and check the front and wrist views for centring before opening the gripper, because a few centimetres of shift before release is cheap and the score needs the object within 3 cm of the destination's centre.

Episode 20 (the benchmark's check of the final scene: FAILURE):
1. Before descending to grasp a bowl rim, use a close-up look to estimate the bowl's centre and radius, then set yaw and position so one fingertip drops inside the wall and the other outside it; when a descent stalls a few centimetres above the target, a finger has landed on the rim, so re-measure rather than retrying small blind nudges.
2. When an object is held off-centre, work out where its centre (not the gripper) will land, and confirm in the front view that it sits over the destination before lowering and opening, since a nudge based on a misread view put it off the plate.
3. If a lift stalls with the gripper closed, or the object is near the edge of reach, open and back away instead of pushing, dragging or regrasping toward the reach limit, because shoving the object outward can leave it unreachable and end the task.
