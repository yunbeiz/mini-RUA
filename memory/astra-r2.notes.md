Episode 1 (the benchmark's check of the final scene: FAILURE):
1. Use both camera views to distinguish the intended target from nearby similar features and align it between the fingertips before closing.
2. After a stall, inspect the actual pose and retreat into free space before changing orientation or approach, rather than repeating blocked motions or assuming later batched commands executed.
3. Inspect the scene after each successful manipulation, preserve any achieved progress, and explicitly finish once the requested state is confirmed instead of continuing motions that may undo it.

Episode 2 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips near the bottom of the wrist image before descending, rather than aiming at the image centre.
- Account for the held object's offset from the gripper when positioning it over a destination, completing lateral alignment before lowering.

Episode 3 (the benchmark's check of the final scene: FAILURE):
1. Align grasps with the bottom-centre fingertip gap in the wrist view, then verify that the target rises during a short test lift before attempting transport.
2. After a stall, inspect the actual pose and retreat along the last clear path before trying small, separate motions instead of repeatedly forcing distant targets.
3. Keep the gripper closed during transport, release only after confirming the load is supported at the destination’s centre, and verify stable placement before explicitly finishing.

Episode 4 (the benchmark's check of the final scene: FAILURE):
- After a stall, retreat into clear space and use both camera views to revise the approach rather than repeatedly descending into the same obstruction.
- Execute uncertain contact motions separately, since a stalled command cancels the remaining batch, and verify grasp engagement and actual movement before continuing.
- Track completed subgoals visually and move promptly to the next stage, reserving time to place, release, verify centred support, and explicitly finish.

Episode 5 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips in the wrist view, and descend far enough for the fingers to engage before closing.
- Verify that the payload rises with a short test lift before starting the transfer, since a completed motion does not confirm a successful grasp.
- Account for the payload’s offset from the gripper when placing it, aligning its centre with the destination’s centre before release to avoid corrective regrasping.

Episode 6 (the benchmark's check of the final scene: FAILURE):
- After a stall, retract to clear nearby obstacles and replan the approach instead of repeatedly forcing low motions through the same blocked area.
- Push with short, visually checked strokes from behind the intended direction, confirming actual object movement rather than treating a completed gripper motion as success.
- Before finishing, inspect both views to confirm the object rests freely with its centre within the destination tolerance, correcting residual offsets or overlap with nearby items.

Episode 7 (the benchmark's check of the final scene: FAILURE):
- After a stalled move, inspect the actual pose and images, then retreat upward and realign rather than repeatedly pushing along the blocked path.
- Lift the held item clear of surrounding rims before moving laterally, then align its centre over the destination’s current centre before descending.
- After release, withdraw and verify that the item rests centrally rather than leaning on an edge; regrasp and correct any offset before finishing.

Episode 8 (the benchmark's check of the final scene: SUCCESS):
- Use the wrist view to center the intended contact between the fingertips near the bottom of the image before descending and closing.
- Verify that a commanded rotation changes the scene, since “done” confirms robot motion rather than successful interaction; if nothing changes, release and realign before retrying.
- After visually confirming success and clearing contact, finish rather than pursuing an unnecessary retreat height.

Episode 9 (the benchmark's check of the final scene: FAILURE):
1. Align the intended grasp point with the gap between the fingertips near the bottom of the wrist image, accounting for yaw rather than treating the image centre as the grasp location.
2. After closing, make a short test lift and verify that the item follows; if a move stalls or the grasp fails, retract and visually realign instead of repeating blind grasp sequences.
3. Once a grasp is verified, keep it closed during transport, lower until the item is supported at the destination’s centre, then release, retreat, verify placement, and explicitly finish.

Episode 10 (the benchmark's check of the final scene: FAILURE):
- Align grasps with the bottom-centre gap between the fingertips in the wrist view, then confirm the item rises during a short test lift before transporting it.
- Treat a stalled descent as possible obstruction, not successful placement, and adjust the approach until the held item is supported near the destination’s centre before releasing.
- Inspect the settled placement after retreating, and regrasp to correct any sliding, tipping, or off-centre resting position before finishing.

Episode 11 (the benchmark's check of the final scene: FAILURE):
- After closing the gripper, perform a short test lift and confirm visually that the intended item rises with it before transporting.
- Account for the offset between the grasp point and the carried item’s centre when aligning it over the destination, rather than centring the gripper alone.
- Lower gently, release, and retreat vertically before inspecting the settled placement; correct any tilt or centre offset before finishing.

Episode 12 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the bottom-centre gap between the fingertips in the wrist view, rather than the image centre, before descending.
- After a missed grasp, reassess alignment and rotate the gripper to pinch an accessible edge instead of repeating similar closures.
- Confirm that the object rises during a short test lift before transporting it, since a completed motion does not prove a successful grasp.

Episode 13 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point between the visible fingertips rather than at the wrist image’s centre, accounting for camera rotation when changing yaw.
- After each grasp attempt, verify that the item rises with the gripper, and use the images to correct alignment and grasp depth instead of repeating blind retries.
- Centre the carried item over its destination rather than centring the gripper, compensating for any offset in the grasp before lowering and releasing.

Episode 14 (the benchmark's check of the final scene: SUCCESS):
- Use both camera views to align the fingertips with a graspable section and descend far enough to engage it before closing.
- Verify that the target rises with the gripper after a short test lift; a “done” result confirms motion completion, not a successful grasp.
- After a blocked move, retreat upward before repositioning laterally and attempting another vertical approach.

Episode 15 (the benchmark's check of the final scene: FAILURE):
- Verify each grasp with a short lift and both camera views before transporting, and track any dropped target rather than searching only its original location.
- After a stall, inspect the actual pose and retreat to a clear waypoint before replanning instead of repeatedly forcing nearby targets or changing yaw.
- Keep the gripper closed throughout transport, release only after lowering the held item onto the destination’s centre, then verify stable placement and explicitly finish.

Episode 16 (the benchmark's check of the final scene: SUCCESS):
- Close only after the fingertips descend far enough to engage the intended grasp surface, and verify that the item rises with a short test lift before transporting it.
- Use reachable intermediate poses for long transfers, and respond to a stall by checking the actual pose and shortening the reach rather than assuming the commanded height was maintained.
- Compensate for an off-centre grasp by aligning the carried item’s centre, rather than the gripper’s centre, with the destination before release.

Episode 17 (the benchmark's check of the final scene: FAILURE):
- Align the carried item’s centre with the destination’s centre, accounting for any offset between the item and the fingertips rather than positioning the gripper alone.
- Lower until the item is supported, open the gripper without moving sideways, and retreat vertically before moving away.
- Inspect the settled placement from both cameras and correct any centre offset before finishing; visible overlap alone does not establish success.

Episode 18 (the benchmark's check of the final scene: SUCCESS):
- Close only after the fingertips reach a secure grasping depth, then verify with a short lift that the item follows before transporting it.
- After a stalled move, use the reported pose and fresh images to choose a shorter reachable approach rather than assuming the target was reached.
- Align the held item’s centre—not merely the gripper—with the destination’s centre before lowering and releasing, accounting for any offset in the grasp.

Episode 19 (the benchmark's check of the final scene: SUCCESS):
- Use a modest clearance height near the edge of reach, and recover from a stalled approach by moving inward before approaching lower.
- Avoid unnecessary half-turn yaw changes, since they preserve the parallel gripper’s grasp axis while rotating the wrist view and adding motion.

Episode 20 (the benchmark's check of the final scene: SUCCESS):
- Avoid combining far outward reaches with high clearance; use reachable intermediate poses, and retract toward the base when a move stalls.
- Before descending to release, use both camera views to align the held item’s centre with the destination, accounting for any offset from the gripper.
