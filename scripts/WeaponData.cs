using Godot;

[GlobalClass]
public partial class WeaponData : Resource
{
    [Export] public string WeaponName = "Generic Weapon";
    [Export] public float Damage = 10.0f;
    [Export] public float ProjectileSpeed = 20.0f;
    [Export] public float ManaCost = 10.0f;
    [Export] public float MaxMana = 100.0f;
    [Export] public float FireCooldown = 0.5f;
    [Export] public float Range = 50.0f;
}
