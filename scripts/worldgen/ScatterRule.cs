using Godot;

/// <summary>Where one kind of plant or rock grows. How it looks is set in the mesh list of Terrain3D under the same id.</summary>
[Tool]
[GlobalClass]
public partial class ScatterRule : Resource
{
	public enum Group { Rock, Tree, Grass }

	/// <summary>Also the source of the random numbers: a renamed rule puts its plants in other places.</summary>
	[Export] public string Name { get; set; } = "";
	/// <summary>Number in the Terrain3D mesh list. Saved regions keep it, so do not renumber rules while some regions are locked.</summary>
	[Export] public int MeshId { get; set; }
	[Export] public Group Kind { get; set; }
	/// <summary>Meters between candidate points. Every point is then kept with the probability from the zone weights.</summary>
	[Export] public float Spacing { get; set; } = 5f;

	// Zones overlap softly, so the weights add up.
	[ExportGroup("Probability in zones")]
	[Export(PropertyHint.Range, "0,1,0.001")] public float Forest { get; set; }
	[Export(PropertyHint.Range, "0,1,0.001")] public float ForestEdge { get; set; }
	[Export(PropertyHint.Range, "0,1,0.001")] public float Meadow { get; set; }
	[Export(PropertyHint.Range, "0,1,0.001")] public float CliffFoot { get; set; }

	[ExportGroup("Slope, degrees")]
	[Export(PropertyHint.Range, "0,90,1")] public float SlopeMin { get; set; }
	[Export(PropertyHint.Range, "0,90,1")] public float SlopeMax { get; set; } = 30f;

	[ExportGroup("Patches")]
	/// <summary>Size of the patches in meters. 0 = grows everywhere.</summary>
	[Export] public float PatchSize { get; set; }
	/// <summary>Share of the area covered by patches.</summary>
	[Export(PropertyHint.Range, "0,1,0.01")] public float PatchShare { get; set; } = 1f;

	[ExportGroup("Placement")]
	[Export] public float ScaleMin { get; set; } = 0.8f;
	[Export] public float ScaleMax { get; set; } = 1.2f;
	/// <summary>Meters below the ground at scale 1.</summary>
	[Export] public float Sink { get; set; }
	[Export] public bool AlignToSlope { get; set; }
	/// <summary>The base lies on the slope, the plant stays upright. For wide patches of grass.</summary>
	[Export] public bool BaseOnSlope { get; set; }
	/// <summary>Free space around the trunk. 0 = does not block others.</summary>
	[Export] public float Radius { get; set; }
	/// <summary>Grass: from green to straw, by the same mask as the ground.</summary>
	[Export] public bool TintByDryness { get; set; }
}
