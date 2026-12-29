using Godot;

[GlobalClass]
public partial class WeaponData : Resource
{
    [Export] public string WeaponName = "Generic Weapon";
    [Export] public float Damage = 10.0f;
    [Export] public float ProjectileSpeed = 20.0f;
    [Export] public float ManaCost = 10.0f;
    [Export] public float FireCooldown = 0.5f;
    // Seconds needed to swap the mana crystal.
    [Export] public float ReloadTime = 1.5f;
    [Export] public float Range = 50.0f;
    // Distance in meters at which the shot can be heard.
    [Export] public float NoiseRadius = 30.0f;
}
