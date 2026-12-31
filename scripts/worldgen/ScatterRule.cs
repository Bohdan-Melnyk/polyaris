/// <summary>Where one kind of plant or rock grows. Becomes a Godot Resource in WG.2.</summary>
public sealed class ScatterRule
{
	public string Name;
	public int MeshId;
	// Meters between candidate points. Every point is then kept with the probability from the zone weights.
	public float Spacing = 5f;

	// Probability (0..1) in each zone. Zones overlap softly, so the weights add up.
	public float Forest, ForestEdge, Meadow, CliffFoot;

	// Slope in degrees.
	public float SlopeMin = 0f, SlopeMax = 30f;

	// Patches: noise with this size in meters; only the top share of it stays. 0 = no patches.
	public float PatchSize, PatchShare = 1f;

	public float ScaleMin = 0.8f, ScaleMax = 1.2f;
	public float Sink;                  // meters below the ground at scale 1
	public bool AlignToSlope;
	public float Radius;                // free space around the trunk; 0 = does not block others
	public bool TintByDryness;          // grass: green to straw, the same mask as the ground
}
