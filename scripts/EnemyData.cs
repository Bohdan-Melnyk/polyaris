using Godot;

[GlobalClass]
public partial class EnemyData : Resource
{
    [Export] public string EnemyName = "Default Enemy";
    [Export] public float MaxHealth = 100.0f;
    [Export] public float MoveSpeed = 3.0f;
    // Ground speed the walk clip was authored for; playback is scaled so the feet do not slide.
    [Export] public float WalkAnimationSpeed = 2.0f;
    [Export] public float DetectionRange = 15.0f;
    // Distance at which the enemy stops and starts an attack. Keep it below AttackReach.
    [Export] public float AttackRange = 2.5f;
    // Distance at which the blow still connects at the moment of the hit.
    [Export] public float AttackReach = 2.7f;
    // Degrees to each side of the facing direction covered by the blow.
    [Export] public float AttackAngle = 45.0f;
    [Export] public float AttackDamage = 25.0f;
    // Seconds from the start of the attack clip to the moment of the hit.
    [Export] public float AttackHitTime = 0.6f;
    // Pause in seconds after the clip ends.
    [Export] public float AttackCooldown = 0.8f;
    // Body height while squatting under a low ceiling. 0 = this enemy cannot crouch.
    [Export] public float CrouchHeight = 2.3f;
    // Movement speed while crouched; it is also the speed the crouch clip was authored for.
    [Export] public float CrouchSpeed = 1.2f;
    // How far ahead the ceiling is checked. The head must be down before it gets there.
    [Export] public float CrouchLookAhead = 1.5f;
    // Free full-height space needed in front for the normal attack; closer to a low ceiling only the low one is used.
    [Export] public float AttackHeadroom = 1.0f;
    // Same as AttackHitTime, for the low attack clip. Damage, range and cooldown are shared with the normal attack.
    [Export] public float CrouchAttackHitTime = 0.57f;
}
