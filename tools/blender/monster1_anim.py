"""Animation clips for Monster1: idle, walk, run, attack, crouch and crouch_attack.

Used by monster1.py. Every clip is a function(rig, frame) -> Pose, sampled on each frame at 30 fps.

Rotations are given around the armature axes, in the modelled stance (the monster faces +Y, +X is its right side):
    pitch (X): positive swings a hanging limb forward and leans an upright part back
    roll  (Y): positive lowers the right side
    yaw   (Z): positive turns to the left
Clips are in place: the game moves the body, at WALK_SPEED / RUN_SPEED / CROUCH_SPEED the hooves do not slide.
"""

import math

import bpy
from mathutils import Matrix, Vector

FPS = 30
SIDES = ((1, "_R"), (-1, "_L"))

IDLE_FRAMES = 120
WALK_FRAMES, WALK_SPEED, WALK_STANCE = 36, 2.0, 0.62     # stance: part of the cycle a hoof is on the ground
RUN_FRAMES, RUN_SPEED, RUN_STANCE = 22, 6.0, 0.36
ATTACK_FRAMES = 42
CROUCH_FRAMES, CROUCH_SPEED, CROUCH_STANCE = 40, 1.2, 0.66
CROUCH_ATTACK_FRAMES = 36


# --- Curves -----------------------------------------------------------------

def curve(t, keys, period=None):
    """Smooth curve through (time, value) keys without overshoot (PCHIP). With a period it loops."""
    if period:
        t %= period
        keys = [(x - period, y) for x, y in keys[-2:]] + list(keys) + [(x + period, y) for x, y in keys[:2]]
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    tangents = [0.0]
    for left, right in zip(slopes, slopes[1:]):
        tangents.append(2 * left * right / (left + right) if left * right > 0 else 0.0)
    tangents.append(0.0)
    i = next(k for k in range(len(keys) - 1) if t <= keys[k + 1][0])
    (x0, y0), (x1, y1) = keys[i], keys[i + 1]
    h = x1 - x0
    u = (t - x0) / h
    return (y0 * (1 + 2 * u) * (1 - u) ** 2 + tangents[i] * h * u * (1 - u) ** 2
            + y1 * u * u * (3 - 2 * u) + tangents[i + 1] * h * u * u * (u - 1))


def wave(t, peak=0.0, times=1):
    """Cosine over a cycle of length 1 that reaches +1 at `peak`."""
    return math.cos(math.tau * times * (t - peak))


def turn(pitch=0.0, roll=0.0, yaw=0.0):
    """Degrees; pitch is applied first, yaw last."""
    return (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(roll), 3, "Y")
            @ Matrix.Rotation(math.radians(pitch), 3, "X"))


# --- Pose -------------------------------------------------------------------

class Pose:
    max_reach = 0.0     # diagnostics: 1.0 means a fully stretched leg

    def __init__(self, rig):
        self.bones = rig.data.bones
        self.rotation = {}              # bone -> 3x3, relative to the parent, in armature axes
        self.hips_offset = Vector((0, 0, 0))

    def set(self, bone, pitch=0.0, roll=0.0, yaw=0.0):
        self.rotation[bone] = turn(pitch, roll, yaw)

    def delta(self, bone):
        """Armature-space transform that carries the bone from its rest place to the posed one."""
        data = self.bones[bone]
        head = data.head_local
        local = (Matrix.Translation(head) @ self.rotation.get(bone, Matrix.Identity(3)).to_4x4()
                 @ Matrix.Translation(-head))
        if bone == "Hips":
            local = Matrix.Translation(self.hips_offset) @ local
        return self.delta(data.parent.name) @ local if data.parent else local

    def plant(self, suffix, toe_offset=(0, 0, 0), cannon=0.0, hoof=0.0):
        """Solves the leg so that the hoof tip is at its rest place + toe_offset.

        cannon, hoof: absolute pitch of the cannon bone and the hoof. Call it after the hips are set.
        """
        thigh, shin, cannon_bone, hoof_bone = (self.bones[n + suffix] for n in ("Thigh", "Shin", "Cannon", "Hoof"))
        cannon_turn, hoof_turn = turn(cannon), turn(hoof)
        toe = hoof_bone.tail_local + Vector(toe_offset)
        fetlock = toe + hoof_turn @ (hoof_bone.head_local - hoof_bone.tail_local)
        hock = fetlock + cannon_turn @ (cannon_bone.head_local - cannon_bone.tail_local)

        hips = self.delta("Hips")
        hip = hips @ thigh.head_local
        upper = thigh.tail_local - thigh.head_local
        lower = shin.tail_local - shin.head_local
        reach = hock - hip
        limit = (upper.length + lower.length) * 0.995
        Pose.max_reach = max(Pose.max_reach, reach.length / (upper.length + lower.length))
        distance = min(reach.length, limit)
        direction = reach.normalized()

        def bend_axis(line, hint):
            return (hint - line * hint.dot(line)).normalized()

        rest_line = (upper + lower).normalized()
        rest_bend = bend_axis(rest_line, upper)
        bend = bend_axis(direction, rest_bend)
        along = (upper.length_squared - lower.length_squared + distance * distance) / (2 * distance)
        knee = direction * along + bend * math.sqrt(max(upper.length_squared - along * along, 0.0))

        def frame(line, bend_direction):
            line = line.normalized()
            normal = line.cross(bend_direction).normalized()
            return Matrix((line, normal, line.cross(normal))).transposed()

        # The hinge normal comes from the hip-hock line, so it is shared by both bones.
        rest_normal, normal = rest_line.cross(rest_bend), direction.cross(bend)

        def carry(rest_bone, posed_bone):
            rest = frame(rest_bone, rest_normal.cross(rest_bone))
            return frame(posed_bone, normal.cross(posed_bone)) @ rest.transposed()

        thigh_turn = carry(upper, knee)
        shin_turn = carry(lower, direction * distance - knee)
        self.rotation["Thigh" + suffix] = hips.to_3x3().transposed() @ thigh_turn
        self.rotation["Shin" + suffix] = thigh_turn.transposed() @ shin_turn
        self.rotation["Cannon" + suffix] = shin_turn.transposed() @ cannon_turn
        self.rotation["Hoof" + suffix] = cannon_turn.transposed() @ hoof_turn

    def raise_arm(self, side, suffix, lift=0.0, sweep=0.0, swing=0.0, elbow=0.0, hand=0.0, fingers=0.0, shrug=0.0):
        """lift: sideways up; sweep: horizontally forward and across the body; swing: forward."""
        self.set("Shoulder" + suffix, roll=-shrug * side)
        self.set("UpperArm" + suffix, pitch=swing, roll=-lift * side, yaw=sweep * side)
        self.set("LowerArm" + suffix, pitch=elbow)
        self.set("Hand" + suffix, pitch=hand)
        self.set("Fingers" + suffix, pitch=fingers)

    def swing_tail(self, t, times, amplitude, lift):
        for k in range(4):
            self.set(f"Tail{k + 1}", pitch=lift * (1.0 if k == 0 else 0.5), yaw=0.4 * amplitude * wave(t, 0.12 * k, times),
                     roll=amplitude * wave(t, 0.12 * k, times))


# --- Clips ------------------------------------------------------------------

def idle(rig, frame):
    """Calm: slow breathing, weight shifting between the legs, a look around."""
    t = frame / IDLE_FRAMES
    breath = wave(t, 0.25, 2)       # two breaths per loop
    shift = wave(t, 0.30)           # weight on the right leg / on the left leg
    pose = Pose(rig)
    pose.hips_offset = Vector((0.06 * shift, 0, -0.035 + 0.015 * breath))
    pose.set("Hips", roll=1.2 * shift, yaw=1.5 * shift)
    pose.set("Spine", pitch=1.0 * breath, roll=-1.0 * shift)
    pose.set("Chest", pitch=2.2 * breath, roll=-1.0 * shift, yaw=-1.5 * shift)
    look = curve(t, [(0.0, 0), (0.12, 0), (0.24, 20), (0.42, 22), (0.58, -16), (0.76, -18), (0.90, 0)], 1.0)
    pose.set("Neck", pitch=-1.5 * breath, yaw=look * 0.4)
    pose.set("Head", pitch=-1.5 * breath, yaw=look * 0.6, roll=look * 0.2)
    pose.set("Jaw", pitch=-3 - 2.5 * breath)
    for side, suffix in SIDES:
        late = wave(t, 0.32, 2)
        pose.raise_arm(side, suffix, lift=1.5 + 1.5 * breath, swing=1.5 * late, elbow=2.0 * late, shrug=2.0 * breath,
                       fingers=6 * wave(t, 0.4 if side > 0 else 0.7, 2))
        pose.plant(suffix)
    pose.swing_tail(t, 1, 9, 0)
    return pose


def step(pose, side, suffix, t, speed, frames, stance, height, center, narrow, cannon_keys, hoof_keys):
    """One leg of a gait; at t = 0 the hoof touches the ground."""
    cycle = frames / FPS
    front = center + speed * cycle * stance / 2
    back = center - speed * cycle * stance / 2
    if t < stance:
        y, z = front - speed * cycle * t, 0.0
    else:
        u = (t - stance) / (1 - stance)
        # Hermite curve that leaves and meets the ground at ground speed.
        tangent = -speed * cycle * (1 - stance)
        y = (back * (2 * u ** 3 - 3 * u * u + 1) + tangent * (u ** 3 - 2 * u * u + u)
             + front * (3 * u * u - 2 * u ** 3) + tangent * (u ** 3 - u * u))
        z = height * math.sin(math.pi * u) ** 1.5
    pose.plant(suffix, (-narrow * side, y, z), curve(t, cannon_keys, 1.0), curve(t, hoof_keys, 1.0))


def walk(rig, frame):
    """Heavy stalking walk; the right hoof lands at frame 0, the left one half a cycle later."""
    t = frame / WALK_FRAMES
    pose = Pose(rig)
    pose.hips_offset = Vector((0.07 * wave(t, 0.31), 0.05, -0.07 + 0.045 * wave(t, 0.31, 2)))
    pose.set("Hips", pitch=-2, roll=-3 * wave(t, 0.31), yaw=7 * wave(t))
    pose.set("Spine", pitch=-1 + 1.0 * wave(t, 0.10, 2), roll=2 * wave(t, 0.31), yaw=-6 * wave(t, 0.03))
    pose.set("Chest", pitch=-1 + 1.5 * wave(t, 0.14, 2), roll=2.5 * wave(t, 0.34), yaw=-8 * wave(t, 0.05))
    pose.set("Neck", pitch=1.5 + 2.0 * wave(t, 0.38, 2), yaw=3 * wave(t, 0.05))
    pose.set("Head", pitch=2.5 + 2.0 * wave(t, 0.42, 2), roll=-1.5 * wave(t, 0.34), yaw=4 * wave(t, 0.06))
    pose.set("Jaw", pitch=-4 - 2 * wave(t, 0.1, 2))
    for side, suffix in SIDES:
        phase = (t + (0.0 if side > 0 else 0.5)) % 1.0
        pose.raise_arm(side, suffix, lift=4, swing=-2 - 17 * wave(phase, 0.04), elbow=4 - 11 * wave(phase, 0.12),
                       hand=-6 * wave(phase, 0.22), fingers=4 - 6 * wave(phase, 0.25), shrug=2 * wave(t, 0.4, 2))
        step(pose, side, suffix, phase, WALK_SPEED, WALK_FRAMES, WALK_STANCE, 0.26, -0.06, 0.12,
             [(0.0, 8), (0.20, 0), (0.40, -12), (0.62, -46), (0.74, -62), (0.90, -8)],
             [(0.0, 0), (0.40, 0), (0.62, -42), (0.74, -58), (0.90, 6)])
    pose.swing_tail(t, 1, 11, -4)
    return pose


def run(rig, frame):
    """Charging run with a short flight phase between the steps."""
    t = frame / RUN_FRAMES
    pose = Pose(rig)
    pose.hips_offset = Vector((0.04 * wave(t, 0.18), 0.10, -0.09 + 0.10 * wave(t, 0.43, 2)))
    pose.set("Hips", pitch=-12, roll=-3 * wave(t, 0.18), yaw=11 * wave(t))
    pose.set("Spine", pitch=-9 + 3 * wave(t, 0.40, 2), roll=2 * wave(t, 0.18), yaw=-10 * wave(t, 0.02))
    pose.set("Chest", pitch=-7 + 3 * wave(t, 0.44, 2), roll=2 * wave(t, 0.20), yaw=-12 * wave(t, 0.04))
    pose.set("Neck", pitch=13 - 3 * wave(t, 0.44, 2), yaw=5 * wave(t, 0.04))
    pose.set("Head", pitch=14 - 3 * wave(t, 0.48, 2), yaw=6 * wave(t, 0.05))
    pose.set("Jaw", pitch=-14 - 4 * wave(t, 0.2, 2))
    for side, suffix in SIDES:
        phase = (t + (0.0 if side > 0 else 0.5)) % 1.0
        pose.raise_arm(side, suffix, lift=9, swing=6 - 40 * wave(phase, 0.03), elbow=30 - 24 * wave(phase, 0.10),
                       hand=-10 * wave(phase, 0.2), fingers=-8, shrug=4 * wave(t, 0.45, 2))
        step(pose, side, suffix, phase, RUN_SPEED, RUN_FRAMES, RUN_STANCE, 0.55, -0.10, 0.16,
             [(0.0, 6), (0.16, -8), (0.36, -58), (0.52, -92), (0.70, -70), (0.90, 0)],
             [(0.0, 0), (0.18, 0), (0.36, -52), (0.52, -95), (0.70, -60), (0.90, 6)])
    pose.swing_tail(t, 1, 10, -16)
    return pose


def crouch(rig, frame):
    """Squatting walk under low ceilings: at most 2.4 m tall, fits the 2.5 m wide passage of ruin_arch."""
    t = frame / CROUCH_FRAMES
    pose = Pose(rig)
    pose.hips_offset = Vector((0.05 * wave(t, 0.31), -0.30, -0.84 + 0.025 * wave(t, 0.31, 2)))
    pose.set("Hips", pitch=-20, roll=-2 * wave(t, 0.31), yaw=6 * wave(t))
    pose.set("Spine", pitch=-16 + wave(t, 0.10, 2), yaw=-5 * wave(t, 0.03))
    pose.set("Chest", pitch=-7 + wave(t, 0.14, 2), yaw=-6 * wave(t, 0.05))
    pose.set("Neck", pitch=8 + 1.5 * wave(t, 0.38, 2), yaw=3 * wave(t, 0.05))
    pose.set("Head", pitch=64 + 1.5 * wave(t, 0.42, 2), yaw=3 * wave(t, 0.06))
    pose.set("Jaw", pitch=-6)
    for side, suffix in SIDES:
        phase = (t + (0.0 if side > 0 else 0.5)) % 1.0
        # The arms stay folded in front of the body, away from the sides of the passage.
        pose.raise_arm(side, suffix, lift=-9, swing=34 - 12 * wave(phase, 0.04), elbow=66 - 9 * wave(phase, 0.12),
                       hand=-30, fingers=-10)
    crouch_legs(pose, t)
    pose.swing_tail(t, 1, 7, -34)
    return pose


def crouch_legs(pose, t):
    for side, suffix in SIDES:
        step(pose, side, suffix, (t + (0.0 if side > 0 else 0.5)) % 1.0, CROUCH_SPEED, CROUCH_FRAMES, CROUCH_STANCE,
             0.20, -0.02, 0.04,
             [(0.0, -14), (0.20, -20), (0.40, -28), (0.66, -50), (0.78, -60), (0.92, -22)],
             [(0.0, 0), (0.45, 0), (0.66, -34), (0.78, -46), (0.92, 4)])


def attack(rig, frame):
    """Lunging swipe with the right claw. Wind-up 0-14, strike 14-20, hit at 18, recovery until 42."""
    def key(*keys):
        return curve(frame, keys)

    pose = Pose(rig)
    base = idle(rig, 0)     # starts and ends exactly in the first idle pose
    fade = key((0, 1), (8, 0), (34, 0), (42, 1))

    pose.hips_offset = base.hips_offset * fade + Vector((
        0, key((0, 0), (12, -0.20), (14, -0.22), (18, 0.42), (22, 0.52), (28, 0.46), (42, 0)),
        key((0, 0), (12, -0.12), (18, -0.24), (22, -0.30), (28, -0.26), (42, 0))))
    pitch = {
        "Hips": key((0, 0), (13, 4), (18, -8), (22, -10), (28, -8), (42, 0)),
        "Spine": key((0, 0), (13, 9), (19, -10), (22, -13), (28, -10), (42, 0)),
        "Chest": key((0, 0), (14, 11), (19, -10), (23, -14), (28, -11), (42, 0)),
        "Neck": key((0, 0), (14, -8), (19, 12), (23, 14), (28, 11), (42, 0)),
        "Head": key((0, 0), (14, -9), (19, 14), (23, 16), (28, 12), (42, 0)),
    }
    yaw = {
        "Hips": key((0, 0), (13, -14), (18, 10), (22, 15), (28, 12), (42, 0)),
        "Spine": key((0, 0), (13, -14), (19, 12), (23, 17), (28, 13), (42, 0)),
        "Chest": key((0, 0), (14, -18), (19, 16), (23, 22), (28, 17), (42, 0)),
        "Neck": key((0, 0), (14, 20), (19, -15), (23, -22), (28, -17), (42, 0)),
        "Head": key((0, 0), (14, 20), (19, -15), (23, -22), (28, -17), (42, 0)),
    }

    def mix(bone, matrix):
        """Adds the idle rotation of the bone while it fades out / in."""
        rest = base.rotation.get(bone, Matrix.Identity(3)).to_quaternion()
        pose.rotation[bone] = matrix @ Matrix.Identity(3).to_quaternion().slerp(rest, fade).to_matrix()

    for bone in pitch:
        mix(bone, turn(pitch[bone], 0, yaw[bone]))
    mix("Jaw", turn(key((0, 0), (9, -8), (14, -30), (19, -36), (24, -26), (34, -6), (42, 0))))

    pose.raise_arm(1, "_R",
                   lift=key((0, 0), (6, 40), (12, 104), (14, 108), (18, 74), (21, 50), (28, 36), (42, 0)),
                   sweep=key((0, 0), (12, -30), (14, -34), (18, 52), (21, 78), (28, 66), (42, 0)),
                   elbow=key((0, 0), (12, 52), (14, 56), (18, -14), (21, -4), (28, 8), (42, 0)),
                   hand=key((0, 0), (13, -34), (18, -8), (21, 22), (28, 14), (42, 0)),
                   fingers=key((0, 0), (13, -26), (18, -12), (22, 30), (28, 22), (42, 0)),
                   shrug=key((0, 0), (13, 20), (19, 6), (28, 2), (42, 0)))
    pose.raise_arm(-1, "_L",
                   lift=key((0, 0), (13, 20), (19, 34), (28, 26), (42, 0)),
                   swing=key((0, 0), (13, 30), (19, -34), (23, -40), (28, -30), (42, 0)),
                   elbow=key((0, 0), (13, 30), (19, 22), (28, 20), (42, 0)),
                   fingers=key((0, 0), (13, -14), (28, -14), (42, 0)))
    for bone in ("Shoulder", "UpperArm", "LowerArm", "Hand", "Fingers"):
        for suffix in ("_R", "_L"):
            mix(bone + suffix, pose.rotation[bone + suffix])

    # The left leg steps into the strike and back, the right one pushes off its toe.
    pose.plant("_L",
               (0, key((0, 0), (9, 0), (17, 0.78), (29, 0.78), (39, 0)),
                key((0, 0), (9, 0), (13, 0.24), (17, 0), (29, 0), (34, 0.16), (39, 0))),
               key((0, 0), (8, -6), (12, -34), (17, 6), (29, -4), (34, -26), (39, 0)),
               key((0, 0), (9, 0), (12, -30), (17, 0), (29, 0), (33, -24), (39, 0)))
    pose.plant("_R", (0, 0, 0),
               key((0, 0), (13, 2), (18, -30), (22, -38), (29, -32), (40, 0)),
               key((0, 0), (14, 0), (18, -24), (22, -32), (29, -26), (40, 0)))

    for k in range(4):
        mix(f"Tail{k + 1}", turn(key((0, 0), (13 + k, 8), (20 + k, -14), (29, -6), (42, 0)), 0,
                                 key((0, 0), (13 + k, 10), (21 + k, -16), (30, -6), (42, 0))))
    return pose


def crouch_attack(rig, frame):
    """Straight low thrust with the right claw from the squat. Wind-up 0-13, hit at 17, recovery until 36.

    Everything is added to the first crouch pose. It has to stay inside the passage of ruin_arch, like crouch.
    """
    def key(*keys):
        return curve(frame, keys)

    pose = crouch(rig, 0)

    def add(bone, pitch=0.0, roll=0.0, yaw=0.0):
        pose.rotation[bone] = pose.rotation[bone] @ turn(pitch, roll, yaw)

    twist = key((0, 0), (12, -7), (13, -7), (17, 7), (20, 8), (25, 6), (36, 0))
    pose.hips_offset += Vector((0, key((0, 0), (12, -0.12), (13, -0.12), (17, 0.26), (20, 0.30), (25, 0.24), (36, 0)),
                                key((0, 0), (12, -0.03), (17, -0.04), (25, -0.04), (36, 0))))
    add("Hips", yaw=twist * 0.6)
    add("Spine", yaw=twist)
    add("Chest", yaw=twist)
    add("Neck", yaw=-twist)
    add("Head", yaw=-twist * 1.4)
    add("Jaw", pitch=key((0, 0), (9, -6), (13, -20), (17, -28), (22, -18), (32, 0)))
    add("UpperArm_R", pitch=key((0, 0), (12, -52), (13, -53), (17, 84), (20, 87), (25, 70), (36, 0)),
        roll=key((0, 0), (12, 5), (17, 0), (36, 0)),
        yaw=key((0, 0), (13, 0), (17, 14), (20, 16), (25, 12), (36, 0)))
    add("LowerArm_R", pitch=key((0, 0), (12, 34), (13, 34), (17, -58), (20, -56), (25, -40), (36, 0)))
    add("Hand_R", pitch=key((0, 0), (12, 10), (17, 40), (20, 26), (25, 10), (36, 0)))
    add("Fingers_R", pitch=key((0, 0), (12, -14), (17, 16), (20, 30), (25, 20), (36, 0)))
    add("UpperArm_L", pitch=key((0, 0), (12, 8), (17, 4), (36, 0)),
        yaw=key((0, 0), (12, 0), (17, -30), (25, -25), (36, 0)))
    crouch_legs(pose, 0.0)      # again, the hips have moved
    return pose


# (name, clip, frames); Godot turns the "-loop" suffix into a looping animation and removes it from the name.
CLIPS = [
    ("idle-loop", idle, IDLE_FRAMES),
    ("walk-loop", walk, WALK_FRAMES),
    ("run-loop", run, RUN_FRAMES),
    ("attack", attack, ATTACK_FRAMES),
    ("crouch-loop", crouch, CROUCH_FRAMES),
    ("crouch_attack", crouch_attack, CROUCH_ATTACK_FRAMES),
]


# --- Blender side -----------------------------------------------------------

def rest(rig):
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)


def apply(rig, pose, frame, previous):
    for bone in rig.pose.bones:
        axes = bone.bone.matrix_local.to_3x3()
        rotation = pose.rotation.get(bone.name, Matrix.Identity(3))
        quaternion = (axes.transposed() @ rotation @ axes).to_quaternion()
        if bone.name in previous and quaternion.dot(previous[bone.name]) < 0:
            quaternion.negate()     # keep the interpolation on the short way
        previous[bone.name] = quaternion
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = quaternion
        bone.keyframe_insert("rotation_quaternion", frame=frame)
        if bone.name == "Hips":
            bone.location = axes.transposed() @ pose.hips_offset
            bone.keyframe_insert("location", frame=frame)


def create_actions(rig):
    bpy.context.scene.render.fps = FPS
    rig.animation_data_create()
    for name, clip, frames in CLIPS:
        rest(rig)
        Pose.max_reach = 0.0
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action
        previous = {}
        for frame in range(frames + 1):
            apply(rig, clip(rig, frame), frame, previous)
        print(f"MONSTER1 clip={name} seconds={frames / FPS:.2f} leg_reach={Pose.max_reach:.3f}")
        if Pose.max_reach > 0.995:
            raise RuntimeError(f"{name}: a leg is overstretched ({Pose.max_reach:.3f}), the hoof would leave its target")
    rest(rig)
