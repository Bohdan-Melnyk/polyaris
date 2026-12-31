using Godot;
using System;

public partial class Projectile : Area3D
{
    [Export] public float Speed = 20.0f;
    [Export] public float Range = 50.0f;
    [Export] public float Damage = 25.0f;

    private float _distanceTraveled = 0.0f;
    private ShapeCast3D _sweep;

    public Vector3 Direction;

    // The body that fired this projectile; it must not be hit by its own shot.
    // Set it before AddChild(), because _Ready() reads it.
    public Node3D Shooter;

    // Also readable before AddChild(), so the shooter can check if the projectile fits at its spawn point.
    public Shape3D HitShape => GetNode<CollisionShape3D>("CollisionShape3D").Shape;

    public override void _Ready()
    {
        // Hits are found by the sweep below, so the area's own overlap checks are not needed.
        Monitoring = false;

        // ShapeCast3D checks the whole path of a shape, not only its end point.
        // Without it a fast projectile jumps over thin or small bodies between two physics ticks.
        _sweep = new ShapeCast3D
        {
            Shape = HitShape,
            CollisionMask = CollisionMask,
            Enabled = false // Updated manually in _PhysicsProcess.
        };

        // The projectile spawns inside the shooter's collision shape.
        if (Shooter is CollisionObject3D shooterBody)
        {
            _sweep.AddException(shooterBody);
        }

        AddChild(_sweep);
    }

    public override void _PhysicsProcess(double delta)
    {
        float step = Mathf.Min(Speed * (float)delta, Range - _distanceTraveled);
        Vector3 nextPosition = GlobalPosition + Direction * step;

        // TargetPosition is in the local space of the ShapeCast3D node.
        _sweep.TargetPosition = _sweep.ToLocal(nextPosition);
        _sweep.ForceShapecastUpdate();

        if (_sweep.IsColliding())
        {
            if (_sweep.GetCollider(0) is Enemy enemy)
            {
                enemy.TakeDamage(Damage);
            }
            QueueFree();
            return;
        }

        GlobalPosition = nextPosition;
        _distanceTraveled += step;

        if (_distanceTraveled >= Range)
        {
            QueueFree();
        }
    }
}
