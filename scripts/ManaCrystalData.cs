using Godot;

[GlobalClass]
public partial class ManaCrystalData : Resource
{
    [Export] public string CrystalName = "Basic Crystal";
    [Export] public float Capacity = 100.0f;
}
