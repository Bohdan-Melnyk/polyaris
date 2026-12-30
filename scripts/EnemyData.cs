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
}
