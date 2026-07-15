# PICO VR compatibility bridge

Status: implemented (2026-07-13)

## What

- Problem / goal: replace the Meta Quest pose source in the YUBI collection stack with the existing PICO TCP/JSON pose stream.
- User-visible behavior: YUBI bringup starts a PICO bridge that exposes the existing Quest-compatible pose, tracking-status, and TF interfaces from PICO head and controller samples; PICO controller pose is treated as the controller anchor.
- Success criteria: valid TCP PICO packets produce typed HMD/controller messages, `quest_origin` to `left_hand_root`/`right_hand_root` TFs, and reliable tracking/valid Bool topics; malformed packets are rejected; a local TCP smoke test validates the wire parser.
- Out of scope: controller buttons/joysticks, batteries, robot calibration/IK, and changing the PICO Unity app. No `Joy` or battery topic is fabricated from absent source data.

## How

- Approach: add an `airoa_pico_bridge` ROS 2 package to YUBI. It consumes `pico_yubi_pose_v1` JSON-lines directly, converts/normalizes PICO Unity coordinates at one boundary, and publishes the `airoa_quest_msgs` types and existing downstream-compatible topic/frame names. Replace the Quest node entry in bringup configuration and document live/smoke-test commands.
- Components / files touched: new `airoa_pico` package; Docker image/workspace mount; `yubi_bringup` node registry/config/package dependency; README; unit tests.
- Phases: protocol tests first, bridge and bringup integration second, local TCP smoke test last.
- Risks / unknowns: PICO Unity coordinate convention must be verified physically before robot use; the initially selected Unity-to-ROS mapping is configurable. The PICO server may permit only one TCP client.
- Safety boundary: local code/config only. The bridge publishes acquisition data and TF but sends no robot or headset command.
- Verification plan: run protocol unit tests including a local TCP JSON source; build the package in ROS/Docker; with PICO connected inspect topics, TF, tracking flags, and coordinate motion using the documented commands.
