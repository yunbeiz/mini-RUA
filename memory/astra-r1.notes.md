Episode 1 (the benchmark's check of the final scene: FAILURE):
- Use both camera views to align the intended grasp point between the fingertips, accounting for wrist-view rotation rather than treating the image centre as the grasp location.
- After a stall, inspect the actual pose and retreat into clear space before changing orientation or approach; do not repeat blocked motions or assume later commands in a batch executed.
- Verify engagement using measured gripper width and a short test pull, then confirm the intended scene change visually before explicitly finishing.

Episode 2 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips near the bottom of the wrist image, not the image centre, before descending.
- After closing, make a short test lift and verify that the target rises with the gripper before transporting it.
- When a move stalls, retreat upward to clearance before changing lateral position or yaw, then approach again in separate stages.

Episode 3 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips near the wrist image’s bottom centre, then verify attachment with a short lift before transporting.
- Use only enough height to clear obstacles, and recover from a reach-related stall by lowering and moving inward before continuing.
- Lower the held item until it is supported near the destination’s centre before opening the gripper, reducing tipping and sliding.

Episode 4 (the benchmark's check of the final scene: FAILURE):
1. Use both camera views to align the grasp point between the fingertips at the bottom centre of the wrist image, accounting for yaw rather than aiming at the image centre.
2. After a stall, retreat to clearance and revise the approach or orientation instead of repeating nearby blocked targets, and check which commands actually executed before continuing.
3. Verify grasp engagement and visible target movement with a short test motion before committing to a full pull or transfer, then complete placement and explicitly finish only after confirming the final state.

Episode 5 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips in the wrist view, not with the image centre.
- After a descent stalls, retract and correct lateral alignment rather than repeatedly commanding a deeper descent at nearly the same location.
- For targets wider than the gripper opening, grasp an accessible thin edge and verify attachment with a short lift before transporting.

Episode 6 (the benchmark's check of the final scene: FAILURE):
1. Use the fixed camera to establish the push direction and the yaw-adjusted wrist view to place the fingertips beside the trailing edge, not above the object.
2. After a stall, inspect the actual pose and retreat through clear space before changing the approach, rather than repeatedly forcing lower targets or assuming later batched moves executed.
3. Push in short increments while checking actual object displacement, then verify that its centre rests within the destination tolerance and explicitly finish.

Episode 7 (the benchmark's check of the final scene: FAILURE):
1. Use both cameras to align the target between the actual fingertips near the bottom of the wrist image, then descend with the gripper open and close across its narrower dimension.
2. After a stall, lift and reassess the approach instead of repeatedly pushing lower, and remember that later commands in the interrupted batch have not executed.
3. Verify a grasp with measured opening and a short visible lift before transporting, then lower over the destination’s centre, release, check that the item rests correctly, and explicitly finish.

Episode 8 (the benchmark's check of the final scene: SUCCESS):
- Use both camera views to center the grasp between the fingertips before closing and rotating, rather than treating the wrist image center as the grasp point.
- If a rotation produces no visible effect, release, lift, and correct the grasp position before retrying.
- Verify the intended state change visually; a “done” result confirms motion completion, not task success.

Episode 9 (the benchmark's check of the final scene: SUCCESS):
- Align the grasp point with the gap between the fingertips near the bottom of the wrist image, accounting for view rotation when yaw changes.
- When a target is wider than the gripper opening, pinch an accessible edge rather than repeatedly attempting a centred grasp, and confirm it rises during a short test lift.
- After a stalled descent or unintended contact, retract and reassess alignment from fresh images instead of closing blindly or repeating the same approach.

Episode 10 (the benchmark's check of the final scene: FAILURE):
- Use both cameras to align the grasp point between the fingertips, and verify that the payload rises with a short test lift before transporting it.
- After a stalled move, inspect the actual pose and adjust the approach rather than continuing the planned sequence or releasing immediately.
- Account for the payload’s offset from the gripper, lower it onto support with its centre aligned to the destination’s centre, and verify its settled position before finishing.

Episode 11 (the benchmark's check of the final scene: FAILURE):
- Track the intended target across both camera views after every displacement, and verify its identity before regrasping rather than substituting a similar-looking item.
- After a stalled motion, inspect the actual pose and scene, retreat to a clear approach, and confirm a secure grasp with a short lift before continuing.
- Before finishing, verify that the intended item—not merely a similar one—rests centrally on the destination, correcting any offset after release.

Episode 12 (the benchmark's check of the final scene: SUCCESS):
- For objects wider than the gripper opening, target a thin edge with one finger inside and one outside rather than repeatedly attempting a centred grasp.
- Use the wrist view’s bottom-centre fingertip gap to refine alignment, then confirm that the object rises during a short test lift before transporting it.
- After a stalled move, inspect the reached pose and remaining command results, then adjust the approach rather than assuming the full sequence executed.

Episode 13 (the benchmark's check of the final scene: SUCCESS):
- Align the intended grasp point with the gap between the fingertips in the wrist view, not the image centre, and verify pickup with a short lift before transporting.
- For items wider than the gripper opening, grasp an accessible edge rather than repeatedly closing over the centre or descending deeper.
- Account for the item's offset from the gripper when centring it over its destination, then release and retreat vertically before moving sideways.

Episode 14 (the benchmark's check of the final scene: SUCCESS):
- When a target is wider than the gripper opening, grasp an accessible edge rather than closing over its centre.
- Verify that the target rises with a short test lift before transporting it, and use fresh images to realign after a failed grasp or accidental displacement.
- Account for the target’s offset from the fingertips when placing it, aligning its centre with the destination before lowering and releasing.

Episode 15 (the benchmark's check of the final scene: FAILURE):
- Align the carried item’s centre with the destination’s centre, accounting for any offset between the item and the gripper.
- After a stalled move, use the reported pose and fresh images to plan a reachable approach rather than assuming the target was reached.
- After release, retract, let the item settle, and verify its centring from both cameras; correct an off-centre placement before finishing.

Episode 16 (the benchmark's check of the final scene: FAILURE):
- Use a shallow grasp and a short test lift to verify that only the intended item is held before transporting it.
- After a stalled motion, inspect the actual pose and scene before continuing, since later commands in the batch may not have executed.
- Align the carried item's centre—not merely the gripper—with the destination's centre, then release, retreat, and verify stable placement within the required tolerance before finishing.

Episode 17 (the benchmark's check of the final scene: SUCCESS):
- Use moderate approach heights near the arm’s reach limit, and recover from a stalled extended pose by moving closer to the base before descending.
- Descend in smaller increments near contact rather than targeting below the support surface, and inspect a stall before deciding whether to grasp or release.

Episode 18 (the benchmark's check of the final scene: SUCCESS):
- Use the wrist view’s fingertip gap—not the image centre—to align a grasp, choosing a thin edge when the full width exceeds the gripper opening.
- After a missed grasp, re-localize the target because contact may have shifted it, and confirm that it rises with the gripper before transporting it.
- Approach the destination with visually checked intermediate moves rather than one large reach, and reassess the actual pose whenever motion stalls.

Episode 19 (the benchmark's check of the final scene: FAILURE):
- Account for off-centre grasps and tilt by aligning the held object's centre, rather than the gripper, with the destination's centre.
- Lower until the object is supported before releasing, then retreat vertically to avoid shifting it.
- Inspect the settled placement before finishing and correct any centre offset rather than accepting partial overlap.

Episode 20 (the benchmark's check of the final scene: FAILURE):
- Account for the offset between the grasp point and the carried item's centre when aligning it with the destination.
- After release, inspect both camera views and correct any centre offset rather than treating visible overlap as successful placement.
- Use short, visually checked approach and lift motions to refine the grasp, and adjust the approach when a move stalls instead of repeating unreachable targets.
