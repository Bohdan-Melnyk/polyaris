using System;
using System.Collections.Generic;
using Godot;

/// <summary>Temporary plants and rocks built in code from the shared atlas. WG.3 replaces them with Blender models.</summary>
public static class PlaceholderMeshes
{
	private static readonly Vector2I Limestone = new(0, 0), BarkLight = new(7, 4);
	private static readonly Vector2I Wood = new(3, 0), FoliageDark = new(0, 1), Foliage = new(1, 1);
	private static readonly Vector2I LeafOak = new(0, 5), LeafOlive = new(1, 5), Moss = new(4, 5);

	private static readonly Texture2D Atlas = GD.Load<Texture2D>("res://assets/textures/atlas/polyaris_atlas_v2.png");
	private static readonly Material Solid = new StandardMaterial3D
	{
		AlbedoTexture = Atlas, VertexColorUseAsAlbedo = true, Roughness = 1f, MetallicSpecular = 0.15f,
	};
	private const float LeafGain = 1.75f;
	private static readonly Material Leaves = MakeFoliage(true, LeafGain, 0.10f, 0.35f);
	private static readonly Material Grass = MakeFoliage(false, 1f, 0.10f, 0.45f);

	private static Material MakeFoliage(bool atlas, float gain, float wind, float backlight)
	{
		var material = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/foliage.gdshader") };
		material.SetShaderParameter("atlas", Atlas);
		material.SetShaderParameter("use_atlas", atlas);
		material.SetShaderParameter("gain", gain);
		material.SetShaderParameter("wind", wind);
		material.SetShaderParameter("backlight", backlight);
		return material;
	}

	// ---- Trees: lod 0 near, 1 middle, 2 far ----

	public static Mesh Oak(int lod)
	{
		var b = new Builder(11);
		b.Trunk(new[] { V(0, -0.5f, 0), V(0.15f, 1.4f, 0.1f), V(-0.1f, 2.9f, 0.2f), V(0.2f, 4.6f, 0) }, 0.42f, 0.16f, Wood, lod);
		if (lod < 2)
		{
			b.Trunk(new[] { V(0, 2.4f, 0.1f), V(1.1f, 3.7f, 0.5f), V(2.0f, 4.6f, 0.8f) }, 0.2f, 0.07f, Wood, lod);
			b.Trunk(new[] { V(-0.1f, 2.7f, 0.2f), V(-1.2f, 3.9f, -0.5f), V(-2.0f, 4.9f, -0.7f) }, 0.19f, 0.07f, Wood, lod);
		}
		b.Blob(V(0.1f, 6.1f, 0), V(2.5f, 1.7f, 2.4f), LeafOak, Foliage, 62, 0.95f, lod);
		b.Blob(V(2.0f, 4.9f, 0.8f), V(1.8f, 1.2f, 1.7f), LeafOak, Foliage, 36, 0.85f, lod);
		b.Blob(V(-2.0f, 5.1f, -0.7f), V(1.8f, 1.3f, 1.8f), LeafOak, Foliage, 36, 0.85f, lod);
		b.Blob(V(0.3f, 4.9f, -2.0f), V(1.6f, 1.1f, 1.4f), LeafOak, Foliage, 28, 0.8f, lod);
		b.Blob(V(-0.5f, 5.0f, 2.0f), V(1.6f, 1.1f, 1.5f), LeafOak, Foliage, 28, 0.8f, lod);
		return b.Build(Solid, Leaves, lod > 0);
	}

	public static Mesh Olive(int lod)
	{
		var b = new Builder(23);
		b.Trunk(new[] { V(0, -0.4f, 0), V(0.18f, 0.6f, 0.05f), V(-0.12f, 1.2f, 0.1f), V(-0.6f, 2.3f, 0.2f) }, 0.32f, 0.08f, BarkLight, lod);
		if (lod < 2) b.Trunk(new[] { V(0.1f, 0.8f, 0.05f), V(0.5f, 1.6f, -0.2f), V(0.9f, 2.4f, -0.3f) }, 0.19f, 0.06f, BarkLight, lod);
		b.Blob(V(-0.7f, 2.9f, 0.2f), V(1.25f, 0.95f, 1.2f), LeafOlive, LeafOlive, 46, 0.55f, lod, Silver);
		b.Blob(V(0.9f, 2.8f, -0.3f), V(1.15f, 0.9f, 1.1f), LeafOlive, LeafOlive, 40, 0.55f, lod, Silver);
		b.Blob(V(0.1f, 3.5f, 0), V(1.1f, 0.8f, 1.1f), LeafOlive, LeafOlive, 34, 0.5f, lod, Silver);
		return b.Build(Solid, Leaves, lod > 0);
	}

	public static Mesh Pine(int lod)
	{
		var b = new Builder(37);
		b.Trunk(new[] { V(0, -0.5f, 0), V(0.25f, 3f, 0.1f), V(0.1f, 6f, 0.2f), V(0.3f, 8.4f, 0) }, 0.32f, 0.14f, BarkLight, lod);
		if (lod < 2)
		{
			b.Trunk(new[] { V(0.1f, 6.3f, 0.2f), V(1.3f, 7.6f, 0.6f), V(2.2f, 8.3f, 0.9f) }, 0.13f, 0.05f, BarkLight, lod);
			b.Trunk(new[] { V(0.1f, 6.7f, 0.1f), V(-1.1f, 7.8f, -0.4f), V(-1.9f, 8.4f, -0.8f) }, 0.13f, 0.05f, BarkLight, lod);
		}
		b.Blob(V(0.3f, 9.4f, 0), V(2.7f, 0.95f, 2.6f), FoliageDark, Foliage, 64, 0.9f, lod);
		b.Blob(V(2.2f, 8.8f, 0.9f), V(1.7f, 0.65f, 1.6f), FoliageDark, Foliage, 32, 0.75f, lod);
		b.Blob(V(-1.9f, 8.9f, -0.8f), V(1.8f, 0.7f, 1.7f), FoliageDark, Foliage, 32, 0.75f, lod);
		return b.Build(Solid, Leaves, lod > 0);
	}

	public static Mesh Cypress(int lod)
	{
		var b = new Builder(41);
		b.Trunk(new[] { V(0, -0.5f, 0), V(0, 0.7f, 0), V(0, 1.4f, 0) }, 0.17f, 0.12f, Wood, lod);
		b.Blob(V(0, 2.3f, 0), V(0.75f, 1.9f, 0.75f), FoliageDark, FoliageDark, 44, 0.6f, lod);
		b.Blob(V(0.04f, 4.6f, 0), V(0.68f, 2.1f, 0.68f), FoliageDark, FoliageDark, 44, 0.55f, lod);
		b.Blob(V(0, 6.9f, 0.03f), V(0.42f, 1.9f, 0.42f), FoliageDark, FoliageDark, 28, 0.45f, lod);
		return b.Build(Solid, Leaves, lod > 0);
	}

	public static Mesh Bush(int lod)
	{
		var b = new Builder(53);
		b.Blob(V(0, 0.45f, 0), V(0.75f, 0.6f, 0.7f), Moss, Foliage, 34, 0.42f, lod);
		b.Blob(V(0.6f, 0.3f, 0.2f), V(0.5f, 0.42f, 0.5f), Moss, Foliage, 18, 0.36f, lod);
		return b.Build(Solid, Leaves);
	}

	// ---- Rocks ----

	public static Mesh Boulder(int lod) => Rock(61, V(1.0f, 0.75f, 0.85f), 10, lod);
	public static Mesh CliffBlock(int lod) => Rock(79, V(1.25f, 1.0f, 0.9f), 8, lod);
	public static Mesh Stones(int lod)
	{
		var b = new Builder(83);
		for (int i = 0; i < (lod == 0 ? 6 : 3); i++)
		{
			float angle = i * 1.9f, distance = i * 0.13f;
			b.Rock(V(Mathf.Cos(angle) * distance, 0.04f, Mathf.Sin(angle) * distance), V(0.17f, 0.11f, 0.14f) * (1f - i * 0.09f), Limestone, 7, 1);
		}
		return b.Build(Solid, Leaves);
	}

	private static Mesh Rock(int seed, Vector3 size, int cuts, int lod)
	{
		var b = new Builder(seed);
		b.Rock(Vector3.Zero, size, Limestone, cuts, lod == 0 ? 3 : lod == 1 ? 2 : 1);
		return b.Build(Solid, Leaves);
	}

	// ---- Grass and flowers ----

	/// <summary>Side of a grass patch at scale 1, meters. The Spacing of the grass rule should be the same.</summary>
	private const float PatchSide = 1.86f;

	/// <summary>
	/// Nine tufts in one model. One tuft per instance gave 1.8 million instances and about 1 GB of RAM;
	/// patches draw the same blades with nine times fewer instances.
	/// </summary>
	public static Mesh GrassPatch(int lod)
	{
		var b = new Builder(97);
		const int Side = 3;
		const float Step = PatchSide / Side;
		for (int tuft = 0; tuft < Side * Side; tuft++)
		{
			var middle = new Vector3((tuft % Side - 1 + b.Range(-0.42f, 0.42f)) * Step, 0, (tuft / Side - 1 + b.Range(-0.42f, 0.42f)) * Step);
			float size = b.Range(0f, 1f), shade = b.Range(0.82f, 1f);
			size = Mathf.Lerp(0.75f, 1.45f, size * size);
			int blades = lod == 0 ? 18 : 6;
			for (int i = 0; i < blades; i++)
			{
				b.Blade(0.46f * size, b.Range(0.28f, 0.62f) * size, (lod == 0 ? 0.017f : 0.05f) * size, new Color(shade, shade, shade), lod == 0 ? 2 : 1, middle);
			}
		}
		return b.Build(Solid, Grass);
	}

	public static Mesh Poppies(int lod) => Flowers(101, lod, new Color(0.72f, 0.07f, 0.03f), 5, 0.055f, 0.5f, false);
	public static Mesh Daisies(int lod) => Flowers(103, lod, new Color(0.85f, 0.83f, 0.72f), 8, 0.035f, 0.42f, false);
	public static Mesh Lavender(int lod) => Flowers(107, lod, new Color(0.34f, 0.24f, 0.52f), 14, 0.028f, 0.5f, true);

	private static Mesh Flowers(int seed, int lod, Color color, int count, float size, float height, bool spikes)
	{
		var b = new Builder(seed);
		var stem = new Color(0.22f, 0.28f, 0.11f);
		for (int i = 0; i < (lod == 0 ? count : Math.Max(count / 2, 3)); i++)
		{
			Vector3 tip = b.Blade(0.3f, b.Range(height * 0.7f, height * 1.15f), 0.012f, stem, 1);
			b.Petals(tip, lod == 0 ? size : size * 1.5f, color, spikes);
		}
		return b.Build(Solid, Grass);
	}

	private static Vector3 V(float x, float y, float z) => new(x, y, z);
	private static readonly Color Silver = new(0.86f, 0.95f, 0.80f);

	/// <summary>Collects triangles into two surfaces: solid (bark, stone) and leaves.</summary>
	private sealed class Builder
	{
		private sealed class Surface
		{
			public readonly List<Vector3> Points = new(), Normals = new();
			public readonly List<Vector2> Uvs = new();
			public readonly List<Color> Colors = new();
			public readonly List<int> Indices = new();

			public int Add(Vector3 point, Vector3 normal, Vector2 uv, Color color)
			{
				Points.Add(point);
				Normals.Add(normal);
				Uvs.Add(uv);
				Colors.Add(color);
				return Points.Count - 1;
			}
		}

		private readonly Surface _solid = new(), _leaves = new();
		private readonly Random _random;

		public Builder(int seed) => _random = new Random(seed);

		public float Range(float from, float to) => Mathf.Lerp(from, to, (float)_random.NextDouble());

		private Vector3 Direction()
		{
			float y = Range(-1f, 1f), angle = Range(0f, Mathf.Tau), r = Mathf.Sqrt(1f - y * y);
			return new Vector3(r * Mathf.Cos(angle), y, r * Mathf.Sin(angle));
		}

		// 1/16 of the cell stays free on every side, as in docs/BLENDER_AGENT_RULES.md.
		private static Vector2 CellUv(Vector2I cell, float u, float v) =>
			(new Vector2(cell.X, cell.Y) + new Vector2(0.0625f + u * 0.875f, 0.0625f + v * 0.875f)) / 8f;

		public void Trunk(Vector3[] path, float from, float to, Vector2I cell, int lod)
		{
			int sides = lod == 0 ? 7 : lod == 1 ? 5 : 3;
			int start = _solid.Points.Count;
			for (int ring = 0; ring < path.Length; ring++)
			{
				float t = ring / (float)(path.Length - 1);
				float radius = Mathf.Lerp(from, to, Mathf.Sqrt(t));
				if (ring == 0) radius *= 1.35f;
				for (int side = 0; side <= sides; side++)
				{
					float angle = side % sides * Mathf.Tau / sides;
					var normal = new Vector3(Mathf.Cos(angle), 0, Mathf.Sin(angle));
					float tint = Mathf.Lerp(0.95f, 0.6f, t);
					_solid.Add(path[ring] + normal * radius, normal, CellUv(cell, side / (float)sides, t), new Color(tint, tint, tint));
				}
			}
			for (int ring = 0; ring < path.Length - 1; ring++)
			for (int side = 0; side < sides; side++)
			{
				int a = start + ring * (sides + 1) + side, c = a + sides + 1;
				_solid.Indices.AddRange(new[] { a, a + 1, c, a + 1, c + 1, c });
			}
		}

		/// <summary>One part of a crown: a dark core and a shell of loose leaf strokes around it.</summary>
		public void Blob(Vector3 center, Vector3 size, Vector2I dark, Vector2I light, int strokes, float strokeSize, int lod, Color? tint = null)
		{
			Color color = tint ?? new Color(1f, 0.95f, 0.74f);
			var (corners, faces) = Icosphere(lod == 0 ? 1 : 0);
			int start = _leaves.Points.Count;
			foreach (Vector3 corner in corners)
			{
				float shade = Mathf.Lerp(0.28f, 0.52f, corner.Y * 0.5f + 0.5f);
				_leaves.Add(center + corner * size * (lod == 2 ? 0.95f : 0.66f), corner,
					CellUv(dark, 0.4f + corner.X * 0.1f, 0.4f + corner.Z * 0.1f), Shade(color, lod == 2 ? shade * 1.6f : shade, 0.4f));
			}
			foreach (int index in faces) _leaves.Indices.Add(start + index);

			// Fewer but larger strokes far away keep the same outline.
			int count = lod == 0 ? strokes * 2 : lod == 1 ? strokes * 3 / 4 : strokes / 4;
			float half = strokeSize * (lod == 0 ? 0.62f : lod == 1 ? 0.95f : 1.3f);
			for (int i = 0; i < count; i++)
			{
				Vector3 outward = Direction();
				Vector3 point = center + outward * size * Range(0.72f, 1.0f);
				Vector3 facing = (outward + Direction() * 0.65f).Normalized();
				Vector3 along = facing.Cross(Direction()).Normalized() * half * Range(0.8f, 1.25f);
				Vector3 across = facing.Cross(along).Normalized() * half * Range(0.45f, 0.7f);
				float shade = Mathf.Lerp(0.48f, 0.95f, outward.Y * 0.5f + 0.5f) * Range(0.82f, 1.05f);
				Color paint = Shade(color, shade, 0.7f);
				Vector2I cell = outward.Y + Range(-0.5f, 0.5f) > 0.1f ? light : dark;
				Vector3 normal = (outward + Vector3.Up * 0.35f).Normalized();
				float u = Range(0f, 0.6f), v = Range(0f, 0.4f);
				int a = _leaves.Add(point - along, normal, CellUv(cell, u + 0.2f, v), paint);
				_leaves.Add(point - along * 0.1f + across, normal, CellUv(cell, u + 0.4f, v + 0.3f), paint);
				_leaves.Add(point + along, normal, CellUv(cell, u + 0.2f, v + 0.6f), paint);
				_leaves.Add(point - along * 0.1f - across, normal, CellUv(cell, u, v + 0.3f), paint);
				_leaves.Indices.AddRange(new[] { a, a + 1, a + 2, a, a + 2, a + 3 });
			}
		}

		private static Color Shade(Color color, float shade, float sway) =>
			new(Mathf.Min(color.R * shade, 1f), Mathf.Min(color.G * shade, 1f), Mathf.Min(color.B * shade, 1f), sway);

		/// <summary>A sphere cut by random planes: flat facets with hard edges.</summary>
		public void Rock(Vector3 center, Vector3 size, Vector2I cell, int cuts, int detail)
		{
			var planes = new (Vector3 Normal, float Distance)[cuts];
			for (int i = 0; i < cuts; i++) planes[i] = (Direction(), Range(0.52f, 0.85f));
			var (corners, faces) = Icosphere(detail);
			var points = new Vector3[corners.Count];
			for (int i = 0; i < points.Length; i++)
			{
				float reach = 1f;
				foreach (var (normal, distance) in planes)
				{
					float along = corners[i].Dot(normal);
					if (along > 0.01f) reach = Mathf.Min(reach, distance / along);
				}
				points[i] = center + corners[i] * reach * size;
			}
			for (int i = 0; i < faces.Count; i += 3)
			{
				Vector3 a = points[faces[i]], b = points[faces[i + 1]], c = points[faces[i + 2]];
				Vector3 normal = (c - a).Cross(b - a).Normalized();
				Vector3 side = Mathf.Abs(normal.Y) > 0.8f ? Vector3.Right : Vector3.Up.Cross(normal).Normalized();
				Vector3 up = normal.Cross(side);
				foreach (Vector3 p in new[] { a, b, c })
				{
					Vector3 local = (p - center) / size;
					float tint = Mathf.Clamp(0.78f + local.Y * 0.3f + normal.Y * 0.08f, 0.4f, 1f);
					var uv = new Vector2(Mathf.PosMod(local.Dot(side) * 0.45f + 0.5f, 1f), Mathf.PosMod(local.Dot(up) * 0.45f + 0.5f, 1f));
					_solid.Indices.Add(_solid.Add(p, normal, CellUv(cell, uv.X, uv.Y), new Color(tint, tint * 0.985f, tint * 0.95f)));
				}
			}
		}

		/// <summary>A grass blade that bends away from the middle of the tuft. Returns its tip.</summary>
		public Vector3 Blade(float spread, float height, float width, Color color, int segments, Vector3 center = default)
		{
			float angle = Range(0f, Mathf.Tau), distance = Mathf.Sqrt(Range(0f, 1f)) * spread;
			var outward = new Vector3(Mathf.Cos(angle), 0, Mathf.Sin(angle));
			Vector3 root = center + outward * distance + Vector3.Down * 0.05f;
			Vector3 lean = outward.Rotated(Vector3.Up, Range(-0.9f, 0.9f)) * height * Range(0.15f, 0.5f);
			Vector3 side = new Vector3(0, 0, 1).Rotated(Vector3.Up, Range(0f, Mathf.Tau)) * width;
			// Up instead of the real normal: grass takes the same light as the ground, so it does not flicker.
			Vector3 normal = (Vector3.Up + outward * 0.25f).Normalized();
			Color low = Shade(color, 0.5f, 0f), middle = Shade(color, 0.85f, 0.35f), high = Shade(color, 1f, 1f);
			Vector3 tip = root + Vector3.Up * height + lean;

			int a = _leaves.Add(root - side, normal, Vector2.Zero, low);
			_leaves.Add(root + side, normal, Vector2.Zero, low);
			if (segments == 1)
			{
				_leaves.Add(tip, normal, Vector2.Zero, high);
				_leaves.Indices.AddRange(new[] { a, a + 1, a + 2 });
				return tip;
			}
			Vector3 bend = root + Vector3.Up * height * 0.58f + lean * 0.3f;
			_leaves.Add(bend - side * 0.75f, normal, Vector2.Zero, middle);
			_leaves.Add(bend + side * 0.75f, normal, Vector2.Zero, middle);
			_leaves.Add(tip, normal, Vector2.Zero, high);
			_leaves.Indices.AddRange(new[] { a, a + 1, a + 2, a + 1, a + 3, a + 2, a + 2, a + 3, a + 4 });
			return tip;
		}

		public void Petals(Vector3 tip, float size, Color color, bool spike)
		{
			for (int i = 0; i < 2; i++)
			{
				Vector3 side = new Vector3(1, 0, 0).Rotated(Vector3.Up, i * 1.57f + tip.X * 9f) * size;
				Vector3 up = spike ? Vector3.Up * size * 5f : (Vector3.Up * 0.7f + side.Normalized().Cross(Vector3.Up) * 0.6f) * size;
				Color low = Shade(color, 0.7f, 1f), high = Shade(color, 1f, 1f);
				int a = _leaves.Add(tip - up, Vector3.Up, Vector2.Zero, low);
				_leaves.Add(tip + side, Vector3.Up, Vector2.Zero, high);
				_leaves.Add(tip + up, Vector3.Up, Vector2.Zero, high);
				_leaves.Add(tip - side, Vector3.Up, Vector2.Zero, high);
				_leaves.Indices.AddRange(new[] { a, a + 1, a + 2, a, a + 2, a + 3 });
			}
		}

		/// <param name="oneSurface">Every surface is a separate draw call, so far trees paint the trunk with the leaf material too.</param>
		public ArrayMesh Build(Material solid, Material leaves, bool oneSurface = false)
		{
			var mesh = new ArrayMesh();
			if (oneSurface) MoveSolidToLeaves();
			AddSurface(mesh, _solid, solid);
			AddSurface(mesh, _leaves, leaves);
			return mesh;
		}

		private void MoveSolidToLeaves()
		{
			int start = _leaves.Points.Count;
			for (int i = 0; i < _solid.Points.Count; i++)
			{
				// The leaf material multiplies colors by its gain. Alpha 0: the trunk does not sway.
				Color color = _solid.Colors[i];
				_leaves.Add(_solid.Points[i], _solid.Normals[i], _solid.Uvs[i], new Color(color.R / LeafGain, color.G / LeafGain, color.B / LeafGain, 0f));
			}
			foreach (int index in _solid.Indices) _leaves.Indices.Add(start + index);
			_solid.Indices.Clear();
		}

		private static void AddSurface(ArrayMesh mesh, Surface surface, Material material)
		{
			if (surface.Indices.Count == 0) return;
			var arrays = new Godot.Collections.Array();
			arrays.Resize((int)Mesh.ArrayType.Max);
			arrays[(int)Mesh.ArrayType.Vertex] = surface.Points.ToArray();
			arrays[(int)Mesh.ArrayType.Normal] = surface.Normals.ToArray();
			arrays[(int)Mesh.ArrayType.TexUV] = surface.Uvs.ToArray();
			arrays[(int)Mesh.ArrayType.Color] = surface.Colors.ToArray();
			arrays[(int)Mesh.ArrayType.Index] = surface.Indices.ToArray();
			mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
			mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
		}

		private static (List<Vector3>, List<int>) Icosphere(int subdivisions)
		{
			float t = (1f + Mathf.Sqrt(5f)) / 2f;
			var points = new List<Vector3>
			{
				V(-1, t, 0), V(1, t, 0), V(-1, -t, 0), V(1, -t, 0), V(0, -1, t), V(0, 1, t),
				V(0, -1, -t), V(0, 1, -t), V(t, 0, -1), V(t, 0, 1), V(-t, 0, -1), V(-t, 0, 1),
			};
			for (int i = 0; i < points.Count; i++) points[i] = points[i].Normalized();
			// Clockwise, as Godot expects for front faces.
			var faces = new List<int>
			{
				0, 5, 11, 0, 1, 5, 0, 7, 1, 0, 10, 7, 0, 11, 10, 1, 9, 5, 5, 4, 11, 11, 2, 10, 10, 6, 7, 7, 8, 1,
				3, 4, 9, 3, 2, 4, 3, 6, 2, 3, 8, 6, 3, 9, 8, 4, 5, 9, 2, 11, 4, 6, 10, 2, 8, 7, 6, 9, 1, 8,
			};
			for (int level = 0; level < subdivisions; level++)
			{
				var middles = new Dictionary<(int, int), int>();
				var next = new List<int>();
				int Middle(int a, int b)
				{
					var key = a < b ? (a, b) : (b, a);
					if (middles.TryGetValue(key, out int index)) return index;
					points.Add((points[a] + points[b]).Normalized());
					return middles[key] = points.Count - 1;
				}
				for (int i = 0; i < faces.Count; i += 3)
				{
					int a = faces[i], b = faces[i + 1], c = faces[i + 2];
					int ab = Middle(a, b), bc = Middle(b, c), ca = Middle(c, a);
					next.AddRange(new[] { a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca });
				}
				faces = next;
			}
			return (points, faces);
		}
	}
}
