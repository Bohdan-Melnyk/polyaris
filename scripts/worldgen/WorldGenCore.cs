using System;
using System.Collections.Generic;
using Godot;

/// <summary>
/// Heights, zones and positions of a square world. Knows nothing about the scene tree, the editor or Terrain3D.
/// Coordinates start at the corner: 0..Size. Every step has its own seed derived from the main one,
/// so changing one step does not move the others.
/// </summary>
public sealed class WorldGenCore
{
	private const int BlockerCell = 8;      // meters
	// Rounded numbers repeat, so the saved regions compress several times better. The eye does not see these steps.
	private const float HeightStep = 1f / 512f, PlaceStep = 1f / 32f, ColorStep = 1f / 64f;
	private const int YawSteps = 24, SizeSteps = 8;

	public readonly int Size;
	public readonly float[] Height;
	public readonly float[] Slope;      // degrees
	public readonly float[] Forest;     // 0..1
	public readonly float[] Edge;       // 0..1, highest at the forest border
	public readonly float[] CliffFoot;  // 0..1, near steep ground
	public readonly float[] Dry;        // 0..1, straw-colored patches

	private readonly WorldGenData _data;
	private readonly int _blockerCells;
	private readonly List<Vector3>[] _blockers;     // x, z, radius

	public WorldGenCore(WorldGenData data)
	{
		_data = data;
		Size = data.RegionsPerSide * WorldGenData.RegionSize;
		Height = new float[Size * Size];
		Slope = new float[Size * Size];
		Forest = new float[Size * Size];
		Edge = new float[Size * Size];
		CliffFoot = new float[Size * Size];
		Dry = new float[Size * Size];
		_blockerCells = Size / BlockerCell;
		_blockers = new List<Vector3>[_blockerCells * _blockerCells];
		for (int i = 0; i < _blockers.Length; i++) _blockers[i] = new List<Vector3>();
	}

	public void GenerateRelief()
	{
		BuildRelief();
		Erode();
		for (int i = 0; i < Height.Length; i++) Height[i] = Round(Height[i], HeightStep);
	}

	/// <summary>Needs the heights: generated or read back from the terrain.</summary>
	public void GenerateZones()
	{
		ComputeSlope();
		BuildZones();
	}

	// ---- Relief ----

	private void BuildRelief()
	{
		var hills = MakeNoise("hills", _data.HillSize, 4);
		var warp = MakeNoise("cliff-warp", 95f, 3);
		var width = MakeNoise("cliff-width", 80f, 1);
		var detail = MakeNoise("cliff-detail", 14f, 2);
		var ledges = MakeNoise("cliff-ledges", 40f, 2);
		var random = new Random(Derive("cliff-direction"));
		float angle = (float)random.NextDouble() * Mathf.Tau;
		var direction = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
		var center = new Vector2(Size, Size) * 0.5f;

		for (int z = 0; z < Size; z++)
		for (int x = 0; x < Size; x++)
		{
			float ground = hills.GetNoise2D(x, z) * _data.HillHeight;
			// A step in the ground: a sheer cliff where it is narrow, a walkable ramp where it is wide.
			float distance = (new Vector2(x, z) - center).Dot(direction) - 42f + warp.GetNoise2D(x, z) * 48f;
			float half = Mathf.Lerp(5f, 40f, Mathf.SmoothStep(-0.05f, 0.45f, width.GetNoise2D(x, z)));
			float step = Mathf.SmoothStep(-half, half, distance);
			float sheer = Mathf.Clamp(9f / half, 0f, 1f) * 4f * step * (1f - step);
			float rough = detail.GetNoise2D(x, z) * 1.6f * sheer;
			// Limestone lies in layers: the sheer part rises in uneven ledges instead of one smooth curve.
			float layers = step * 4f + ledges.GetNoise2D(x, z) * 0.7f;
			float ledge = (Mathf.Floor(layers) + Mathf.SmoothStep(0.45f, 1f, layers - Mathf.Floor(layers)) - ledges.GetNoise2D(x, z) * 0.7f) / 4f;
			step = Mathf.Lerp(step, ledge, Mathf.Clamp(sheer * 1.4f, 0f, 0.85f));
			Height[z * Size + x] = _data.BaseHeight + ground + step * _data.CliffHeight + rough;
		}
	}

	/// <summary>Water drops that roll downhill, pick up soil and leave it on flat ground: gullies and soft valley floors.</summary>
	private void Erode()
	{
		const int MaxSteps = 40;
		const float Inertia = 0.08f, Capacity = 3.5f, MinSlope = 0.01f;
		const float ErodeSpeed = 0.22f, DepositSpeed = 0.3f, Evaporation = 0.02f, Gravity = 4f;
		var random = new Random(Derive("erosion"));

		int drops = _data.ErosionDropsPerRegion * _data.RegionsPerSide * _data.RegionsPerSide;
		for (int drop = 0; drop < drops; drop++)
		{
			float x = (float)random.NextDouble() * (Size - 3) + 1f;
			float z = (float)random.NextDouble() * (Size - 3) + 1f;
			float dx = 0f, dz = 0f, speed = 1f, water = 1f, soil = 0f;
			for (int step = 0; step < MaxSteps; step++)
			{
				int cx = (int)x, cz = (int)z;
				float u = x - cx, v = z - cz;
				int i = cz * Size + cx;
				float h00 = Height[i], h10 = Height[i + 1], h01 = Height[i + Size], h11 = Height[i + Size + 1];
				float gx = (h10 - h00) * (1 - v) + (h11 - h01) * v;
				float gz = (h01 - h00) * (1 - u) + (h11 - h10) * u;
				float old = Mathf.Lerp(Mathf.Lerp(h00, h10, u), Mathf.Lerp(h01, h11, u), v);

				dx = dx * Inertia - gx * (1 - Inertia);
				dz = dz * Inertia - gz * (1 - Inertia);
				float length = Mathf.Sqrt(dx * dx + dz * dz);
				if (length < 1e-5f) break;
				dx /= length;
				dz /= length;
				x += dx;
				z += dz;
				if (x < 1 || z < 1 || x >= Size - 2 || z >= Size - 2) break;

				float drop1 = SampleHeight(x, z) - old;
				float capacity = Mathf.Max(-drop1, MinSlope) * speed * water * Capacity;
				float change;
				if (soil > capacity || drop1 > 0)
				{
					change = drop1 > 0 ? Mathf.Min(drop1, soil) : (soil - capacity) * DepositSpeed;
				}
				else
				{
					change = -Mathf.Min((capacity - soil) * ErodeSpeed, -drop1);
				}
				// Rock does not wash away: without this the cliff turns into a row of needles.
				float steepness = Mathf.Sqrt(gx * gx + gz * gz);
				change *= 1f - Mathf.SmoothStep(0.45f, 0.9f, steepness);
				soil -= change;
				Height[i] += change * (1 - u) * (1 - v);
				Height[i + 1] += change * u * (1 - v);
				Height[i + Size] += change * (1 - u) * v;
				Height[i + Size + 1] += change * u * v;
				speed = Mathf.Sqrt(Mathf.Max(speed * speed - drop1 * Gravity, 0.01f));
				water *= 1 - Evaporation;
			}
		}

		// Single drops leave one-pixel noise. Flat ground is smoothed, the cliff keeps its edges.
		var source = (float[])Height.Clone();
		for (int z = 1; z < Size - 1; z++)
		for (int x = 1; x < Size - 1; x++)
		{
			int i = z * Size + x;
			float mean = (source[i - 1] + source[i + 1] + source[i - Size] + source[i + Size]) * 0.25f;
			float steep = Mathf.Abs(source[i + 1] - source[i - 1]) + Mathf.Abs(source[i + Size] - source[i - Size]);
			Height[i] = Mathf.Lerp(mean, source[i], Mathf.Clamp(steep * 0.35f, 0.15f, 1f));
		}
	}

	private void ComputeSlope()
	{
		for (int z = 0; z < Size; z++)
		for (int x = 0; x < Size; x++)
		{
			Slope[z * Size + x] = Mathf.RadToDeg(Mathf.Acos(SampleNormal(x, z).Y));
		}
	}

	// ---- Zones ----

	private void BuildZones()
	{
		var forest = MakeNoise("forest", _data.ForestSize, 3);
		var dry = MakeNoise("dry", 38f, 3);
		float forestLimit = Threshold(forest, _data.ForestShare);

		var steep = new float[Size * Size];
		for (int i = 0; i < steep.Length; i++) steep[i] = Mathf.SmoothStep(36f, 48f, Slope[i]);
		Blur(steep, 6);

		for (int z = 0; z < Size; z++)
		for (int x = 0; x < Size; x++)
		{
			int i = z * Size + x;
			float value = forest.GetNoise2D(x, z) - forestLimit;
			Forest[i] = Mathf.SmoothStep(-0.04f, 0.14f, value);
			Edge[i] = Mathf.Exp(-value * value / 0.006f);
			CliffFoot[i] = Mathf.Clamp(steep[i] * 2.2f, 0f, 1f);
			Dry[i] = Mathf.SmoothStep(-0.18f, 0.3f, dry.GetNoise2D(x, z)) * (1f - Forest[i] * 0.8f);
		}
	}

	// ---- Scatter ----

	public void Scatter(ScatterRule rule, List<Transform3D> transforms, List<Color> colors)
	{
		uint seed = (uint)Derive("scatter-" + rule.Name);
		FastNoiseLite patches = rule.PatchSize > 0 ? MakeNoise("patch-" + rule.Name, rule.PatchSize, 2) : null;
		float patchLimit = patches is null ? 0f : Threshold(patches, rule.PatchShare);
		int cells = (int)(Size / rule.Spacing);
		float density = _data.DensityOf(rule.Kind);

		for (int cz = 0; cz < cells; cz++)
		for (int cx = 0; cx < cells; cx++)
		{
			// Own numbers per cell, so one skipped point does not shift all the next ones.
			uint state = Hash(seed, (uint)cx, (uint)cz);
			float x = Round((cx + 0.08f + Next(ref state) * 0.84f) * rule.Spacing, PlaceStep);
			float z = Round((cz + 0.08f + Next(ref state) * 0.84f) * rule.Spacing, PlaceStep);
			float chance = Next(ref state), size = Round(Next(ref state), 1f / SizeSteps);
			float yaw = Round(Next(ref state), 1f / YawSteps), shade = Next(ref state);
			if (x < 1 || z < 1 || x > Size - 2 || z > Size - 2) continue;

			int i = (int)z * Size + (int)x;
			if (Slope[i] < rule.SlopeMin || Slope[i] > rule.SlopeMax) continue;

			float open = 1f - Forest[i];
			float weight = rule.Forest * Forest[i] + rule.ForestEdge * Edge[i] + rule.Meadow * open + rule.CliffFoot * CliffFoot[i];
			if (chance >= weight * density) continue;
			if (patches is not null && patches.GetNoise2D(x, z) < patchLimit) continue;

			float scale = Mathf.Lerp(rule.ScaleMin, rule.ScaleMax, size * size);
			if (IsBlocked(x, z, rule.Radius * scale)) continue;
			if (rule.Radius > 0) Block(x, z, rule.Radius * scale);

			var basis = new Basis(Vector3.Up, yaw * Mathf.Tau);
			if (rule.AlignToSlope)
			{
				Vector3 normal = SampleNormal(x, z);
				Vector3 axis = Vector3.Up.Cross(normal);
				if (axis.Length() > 0.01f) basis = new Basis(axis.Normalized(), Vector3.Up.AngleTo(normal) * 0.8f) * basis;
			}
			else if (rule.BaseOnSlope)
			{
				// A shear, not a turn: the ground height is added to every point of the model.
				Vector3 normal = SampleNormal(x, z);
				float alongX = Round(-normal.X / normal.Y, PlaceStep), alongZ = Round(-normal.Z / normal.Y, PlaceStep);
				basis = new Basis(new Vector3(1, alongX, 0), Vector3.Up, new Vector3(0, alongZ, 1)) * basis;
			}
			transforms.Add(new Transform3D(basis.Scaled(Vector3.One * scale), new Vector3(x, Round(SampleHeight(x, z) - rule.Sink * scale, PlaceStep), z)));

			float light = 0.82f + shade * 0.18f;
			Color color = rule.TintByDryness
				? GrassColor(Mathf.Clamp(Dry[i] + (shade - 0.5f) * 0.35f, 0f, 1f), Forest[i]) * light
				: new Color(light, light, light);
			colors.Add(new Color(Round(color.R, ColorStep), Round(color.G, ColorStep), Round(color.B, ColorStep)));
		}
	}

	public static Color GrassColor(float dry, float forest)
	{
		var color = new Color(0.20f, 0.21f, 0.045f).Lerp(new Color(0.52f, 0.36f, 0.12f), dry);
		return color.Lerp(new Color(0.11f, 0.13f, 0.035f), forest * 0.6f);
	}

	private bool IsBlocked(float x, float z, float radius)
	{
		int bx = (int)x / BlockerCell, bz = (int)z / BlockerCell;
		for (int cz = Math.Max(bz - 1, 0); cz <= Math.Min(bz + 1, _blockerCells - 1); cz++)
		for (int cx = Math.Max(bx - 1, 0); cx <= Math.Min(bx + 1, _blockerCells - 1); cx++)
		{
			foreach (Vector3 other in _blockers[cz * _blockerCells + cx])
			{
				float dx = other.X - x, dz = other.Y - z, reach = other.Z + radius;
				if (dx * dx + dz * dz < reach * reach) return true;
			}
		}
		return false;
	}

	private void Block(float x, float z, float radius) =>
		_blockers[(int)z / BlockerCell * _blockerCells + (int)x / BlockerCell].Add(new Vector3(x, z, radius));

	// ---- Sampling ----

	public float SampleHeight(float x, float z)
	{
		int cx = Math.Clamp((int)x, 0, Size - 2), cz = Math.Clamp((int)z, 0, Size - 2);
		float u = x - cx, v = z - cz;
		int i = cz * Size + cx;
		return Mathf.Lerp(Mathf.Lerp(Height[i], Height[i + 1], u), Mathf.Lerp(Height[i + Size], Height[i + Size + 1], u), v);
	}

	public Vector3 SampleNormal(float x, float z)
	{
		float left = SampleHeight(Mathf.Max(x - 1, 0), z), right = SampleHeight(Mathf.Min(x + 1, Size - 1), z);
		float back = SampleHeight(x, Mathf.Max(z - 1, 0)), front = SampleHeight(x, Mathf.Min(z + 1, Size - 1));
		return new Vector3(left - right, 2f, back - front).Normalized();
	}

	// ---- Helpers ----

	private static float Round(float value, float step) => Mathf.Round(value / step) * step;

	private int Derive(string step)
	{
		uint hash = 2166136261;     // FNV-1a: string.GetHashCode() changes with every launch
		foreach (char c in step) hash = (hash ^ c) * 16777619;
		return (int)(Hash(hash, (uint)_data.Seed, 0x9E3779B9) & 0x7FFFFFFF);
	}

	private static uint Hash(uint a, uint b, uint c)
	{
		uint h = a * 0x85EBCA6B ^ b * 0xC2B2AE35 ^ c * 0x27D4EB2F;
		h = (h ^ h >> 15) * 0x2C1B3C6D;
		h = (h ^ h >> 12) * 0x297A2D39;
		return h ^ h >> 15;
	}

	private static float Next(ref uint state)
	{
		state += 0x9E3779B9;
		uint z = state;
		z = (z ^ z >> 16) * 0x85EBCA6B;
		z = (z ^ z >> 13) * 0xC2B2AE35;
		return ((z ^ z >> 16) >> 8) / 16777216f;
	}

	private FastNoiseLite MakeNoise(string step, float meters, int octaves) => new()
	{
		Seed = Derive(step),
		NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth,
		Frequency = 1f / meters,
		FractalType = octaves > 1 ? FastNoiseLite.FractalTypeEnum.Fbm : FastNoiseLite.FractalTypeEnum.None,
		FractalOctaves = octaves,
	};

	/// <summary>Noise level above which exactly the given share of the area lies, whatever the seed.</summary>
	private float Threshold(FastNoiseLite noise, float share)
	{
		const int Side = 128;
		float step = Size / (float)Side;
		var values = new float[Side * Side];
		for (int i = 0; i < values.Length; i++) values[i] = noise.GetNoise2D(i % Side * step, i / Side * step);
		Array.Sort(values);
		return values[Math.Clamp((int)((1f - share) * values.Length), 0, values.Length - 1)];
	}

	private void Blur(float[] map, int radius)
	{
		var buffer = new float[map.Length];
		for (int pass = 0; pass < 2; pass++)
		{
			int along = pass == 0 ? 1 : Size, across = pass == 0 ? Size : 1;
			for (int line = 0; line < Size; line++)
			for (int p = 0; p < Size; p++)
			{
				float sum = 0;
				for (int o = -radius; o <= radius; o++) sum += map[line * across + Math.Clamp(p + o, 0, Size - 1) * along];
				buffer[line * across + p * along] = sum / (radius * 2 + 1);
			}
			Array.Copy(buffer, map, map.Length);
		}
	}
}
