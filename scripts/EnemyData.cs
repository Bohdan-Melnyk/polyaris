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
    [Export] public float AttackRange = 2.0f;
}
