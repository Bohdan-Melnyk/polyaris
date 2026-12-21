using Godot;
using System;

public partial class Projectile : Node3D
{
    [Export] public float Speed = 20.0f;
    [Export] public float Range = 50.0f;

    private float _distanceTraveled = 0.0f;

    public override void _Ready()
    {
        // Projectile starts at the spawn point and moves forward along its local Z axis.
    }

    public override void _Process(double delta)
    {
        Vector3 forward = -Transform.Basis.Z; // In Godot, -Z is forward.
        Vector3 movement = forward * Speed * (float)delta;
        GlobalPosition += movement;

        _distanceTraveled += Speed * (float)delta;

        if (_distanceTraveled >= Range)
        {
            QueueFree();
        }
    }
}
