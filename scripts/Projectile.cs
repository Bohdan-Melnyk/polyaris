using Godot;
using System;

public partial class Projectile : Node3D
{
    [Export] public float Speed = 20.0f;
    [Export] public float Range = 50.0f;
    [Export] public float Damage = 25.0f;

    private float _distanceTraveled = 0.0f;
    public Vector3 Direction;

    public override void _Ready()
    {
        // Direction will be set by the WeaponController
    }

    public override void _PhysicsProcess(double delta)
    {
        // Move along the explicitly passed direction
        GlobalPosition += Direction * Speed * (float)delta;

        _distanceTraveled += Speed * (float)delta;

        if (_distanceTraveled >= Range)
        {
            QueueFree();
        }
    }

    private void OnBodyEntered(Node3D body)
    {
        if (body is Enemy enemy)
        {
            enemy.TakeDamage(Damage);
        }
        QueueFree();
    }

    // Since this is a Node3D, we need a way to detect collisions.
    // In Godot 4, common practice is using an Area3D with a collision shape.
    // If Projectile is a Node3D, we might need to check how it's intended to work.
    // Usually, a Projectile would be an Area3D.
    // However, the instruction says "On collision with a body, if body is Enemy enemy".
}
