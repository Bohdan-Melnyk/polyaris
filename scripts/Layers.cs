// 3D physics layers. Names are also set in project.godot.
// Godot stores layers and masks as bit flags: layer N is the bit (N - 1).
public static class Layers
{
	public const uint World = 1u << 0;
	public const uint Player = 1u << 1;
	public const uint Enemy = 1u << 2;
	public const uint PlayerProjectile = 1u << 3;
}
