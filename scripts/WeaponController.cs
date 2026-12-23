using Godot;
using System;

public partial class WeaponController : Node3D
{
    [Export] public WeaponData Data;
    [Export] public PackedScene ProjectileScene;

    private float _currentMana;
    private double _lastShotTime = 0;

    public override void _Ready()
    {
        if (Data != null)
        {
            _currentMana = Data.MaxMana;
        }
        else
        {
            GD.PrintErr("WeaponData is not assigned in WeaponController!");
        }
    }

    public override void _Input(InputEvent @event)
    {
        if (@event is InputEventMouseButton mouseEvent && mouseEvent.ButtonIndex == MouseButton.Left && mouseEvent.Pressed)
        {
            TryShoot();
        }
    }

    private void TryShoot()
    {
        if (Data == null) return;

        double currentTime = Time.GetTicksMsec() / 1000.0;

        if (currentTime - _lastShotTime >= Data.FireCooldown && _currentMana >= Data.ManaCost)
        {
            _currentMana -= Data.ManaCost;
            _lastShotTime = currentTime;

            GD.Print($"Shot fired! Remaining Mana: {_currentMana}");

            if (ProjectileScene != null)
            {
                Node3D projectile = ProjectileScene.Instantiate<Node3D>();
                GetTree().CurrentScene.AddChild(projectile);
                projectile.GlobalTransform = GlobalTransform;
                
                if (projectile is Projectile p)
                {
                    p.Speed = Data.ProjectileSpeed;
                    p.Range = Data.Range;
                    p.Direction = -GlobalTransform.Basis.Z.Normalized();
                }
            }
            else
            {
                GD.Print("ProjectileScene is null, skipping spawn.");
            }
        }
        else
        {
            GD.Print($"Cannot shoot: Cooldown or Mana ({_currentMana}/{Data.ManaCost})");
        }
    }
}
