using Godot;

/// <summary>Settings of the world generator. The same settings always give the same world.</summary>
[Tool]
[GlobalClass]
public partial class WorldGenData : Resource
{
	/// <summary>Side of a Terrain3D region in meters.</summary>
	public const int RegionSize = 256;

	[Export] public int Seed { get; set; } = 7;
	/// <summary>Side of the world in regions of 256 m. Even, so the middle of the world is at (0, 0).</summary>
	[Export(PropertyHint.Range, "2,8,2")] public int RegionsPerSide { get; set; } = 4;
	/// <summary>Regions the generator must not touch: x = floor(X / 256), y = floor(Z / 256).</summary>
	[Export] public Godot.Collections.Array<Vector2I> LockedRegions { get; set; } = new();

	[ExportGroup("Relief")]
	[Export] public float BaseHeight { get; set; } = 12f;
	[Export] public float HillHeight { get; set; } = 11f;
	[Export] public float HillSize { get; set; } = 170f;
	[Export] public float CliffHeight { get; set; } = 19f;
	[Export] public int ErosionDropsPerRegion { get; set; } = 45000;

	[ExportGroup("Zones")]
	[Export(PropertyHint.Range, "0,1,0.01")] public float ForestShare { get; set; } = 0.42f;
	/// <summary>Typical size of a forest in meters.</summary>
	[Export] public float ForestSize { get; set; } = 90f;

	[ExportGroup("Density")]
	[Export(PropertyHint.Range, "0,2,0.05")] public float RockDensity { get; set; } = 1f;
	[Export(PropertyHint.Range, "0,2,0.05")] public float TreeDensity { get; set; } = 1f;
	[Export(PropertyHint.Range, "0,2,0.05")] public float GrassDensity { get; set; } = 1f;

	/// <summary>The order decides who gets the place: big rocks first, then trees, then grass.</summary>
	[Export] public Godot.Collections.Array<ScatterRule> Rules { get; set; } = new();

	public float DensityOf(ScatterRule.Group kind) => kind switch
	{
		ScatterRule.Group.Rock => RockDensity,
		ScatterRule.Group.Tree => TreeDensity,
		_ => GrassDensity,
	};
}
