using Godot;

/// <summary>How much one graphics level simplifies the world. The defaults change nothing.</summary>
[GlobalClass]
public partial class GraphicsProfile : Resource
{
	/// <summary>Share of the window resolution used for the 3D picture. The HUD stays sharp.</summary>
	[Export(PropertyHint.Range, "0.25,1,0.01")] public float RenderScale { get; set; } = 1f;
	/// <summary>How many of the most detailed models to skip. Every plant keeps at least its last one.</summary>
	[Export(PropertyHint.Range, "0,3,1")] public int SkipNearLods { get; set; }
	/// <summary>Names from the Terrain3D mesh list that are not drawn at all.</summary>
	[Export] public string[] HiddenMeshes { get; set; } = [];
}
