using System.Collections.Generic;
using Godot;

/// <summary>
/// Draws the plants saved in Terrain3D in the running game. Terrain3D keeps a buffer for every cell, plant and LOD of the
/// whole world; here a buffer exists only while the camera is close enough to see it. See docs/WORLDGEN.md.
/// Must stand above Terrain3D in the scene, to switch off its own plants before it creates them.
/// </summary>
public partial class PlantStreamer : Node3D
{
	/// <summary>Terrain3DInstancer.CELL_SIZE, in terrain vertices.</summary>
	private const int CellVertices = 32;
	/// <summary>A longer jump of the camera (start, teleport) loads everything at once.</summary>
	private const float JumpDistance = 32f;
	private const float ScanStep = 4f;
	/// <summary>Floats per plant in a MultiMesh buffer: transform and color.</summary>
	private const int Stride = 16;

	[Export] public Node3D Terrain { get; set; }
	/// <summary>How many meters before a plant becomes visible its buffer is created.</summary>
	[Export] public float Preload { get; set; } = 16f;
	/// <summary>How many meters farther a buffer is removed, so that it does not flicker on the border.</summary>
	[Export] public float KeepExtra { get; set; } = 8f;
	/// <summary>Time for new buffers per frame while the player moves.</summary>
	[Export] public int BudgetUsec { get; set; } = 1000;

	/// <summary>One plant model with its LODs. The last layer is the shadow, if the model has a separate one.</summary>
	private sealed class Plant
	{
		public Mesh[] Lods;
		public float[] Begin;
		public float[] End;
		public GeometryInstance3D.ShadowCastingSetting[] Shadows;
		public int ShadowLod;
		public float FadeMargin;
		public uint RenderLayers;
		public Material Override;
		public Material Overlay;
		public Aabb Bounds;
	}

	/// <summary>All plants of one model in one terrain cell.</summary>
	private sealed class Plot
	{
		public Plant Plant;
		public Vector3 Origin;
		public Rect2 Area;
		public Godot.Collections.Array Transforms;
		public Color[] Colors;
		public Aabb Bounds;
		public bool HasBounds;
		public MultiMeshInstance3D[] Layers;
	}

	private readonly List<Plot> _plots = [];
	private readonly Queue<Plot> _queue = new();
	private Vector3 _scanned = Vector3.Inf;

	public override void _EnterTree() => Terrain?.Set("instancer_mode", 0);

	public override void _Ready()
	{
		if (Terrain is null)
		{
			GD.PushWarning("PlantStreamer: no terrain, no plants.");
			SetProcess(false);
		}
	}

	public override void _Process(double delta)
	{
		if (GetViewport().GetCamera3D() is not { } camera) return;
		if (_plots.Count == 0) ReadPlots();

		Vector3 eye = camera.GlobalPosition;
		float moved = eye.DistanceTo(_scanned);
		if (moved > ScanStep)
		{
			_scanned = eye;
			_queue.Clear();
			foreach (Plot plot in _plots)
			{
				if (NeedsUpdate(plot)) _queue.Enqueue(plot);
			}
		}

		ulong start = Time.GetTicksUsec();
		while (_queue.Count > 0 && (moved > JumpDistance || Time.GetTicksUsec() - start < (ulong)BudgetUsec))
		{
			Update(_queue.Dequeue());
		}
	}

	private void ReadPlots()
	{
		GodotObject data = Terrain.Get("data").AsGodotObject();
		GodotObject assets = Terrain.Get("assets").AsGodotObject();
		float spacing = Terrain.Get("vertex_spacing").AsSingle();
		var plants = new Dictionary<int, Plant>();
		foreach (GodotObject region in data.Call("get_regions_active").AsGodotObjectArray<GodotObject>())
		{
			Vector2I location = region.Get("location").AsVector2I();
			float size = region.Get("region_size").AsInt32() * spacing;
			var origin = new Vector3(location.X * size, 0f, location.Y * size);
			foreach ((Variant id, Variant cells) in region.Get("instances").AsGodotDictionary())
			{
				if (!plants.TryGetValue(id.AsInt32(), out Plant plant))
				{
					plant = ReadPlant(assets.Call("get_mesh_asset", id).AsGodotObject());
					plants.Add(id.AsInt32(), plant);
				}
				if (plant is null) continue;
				foreach ((Variant cell, Variant value) in cells.AsGodotDictionary())
				{
					// Transforms, colors and a flag for the editor.
					Godot.Collections.Array parts = value.AsGodotArray();
					Godot.Collections.Array transforms = parts[0].AsGodotArray();
					if (transforms.Count == 0) continue;
					float side = CellVertices * spacing;
					Vector2 corner = new Vector2(origin.X, origin.Z) + (Vector2)cell.AsVector2I() * side;
					_plots.Add(new Plot
					{
						Plant = plant,
						Origin = origin,
						Area = new Rect2(corner, side, side),
						Transforms = transforms,
						Colors = parts[1].AsColorArray(),
						Layers = new MultiMeshInstance3D[plant.Begin.Length],
					});
				}
			}
		}
		if (_plots.Count > 0) return;
		GD.PushWarning("PlantStreamer: the terrain has no plants.");
		SetProcess(false);
	}

	/// <summary>Reads the same settings that Terrain3D uses, so the plants look as in the editor.</summary>
	private static Plant ReadPlant(GodotObject asset)
	{
		if (asset is null || !asset.Get("enabled").AsBool() || asset.Call("get_mesh", 0).As<Mesh>() is not { } nearest) return null;

		int lods = asset.Get("last_lod").AsInt32() + 1;
		int shadowLod = asset.Get("shadow_impostor").AsInt32();
		int lastShadow = asset.Get("last_shadow_lod").AsInt32();
		var cast = asset.Get("cast_shadows").As<GeometryInstance3D.ShadowCastingSetting>();
		bool separateShadow = shadowLod > 0 && cast != GeometryInstance3D.ShadowCastingSetting.Off;
		int layers = separateShadow ? lods + 1 : lods;
		var plant = new Plant
		{
			Lods = new Mesh[lods],
			Begin = new float[layers],
			End = new float[layers],
			Shadows = new GeometryInstance3D.ShadowCastingSetting[layers],
			ShadowLod = shadowLod,
			FadeMargin = asset.Get("fade_margin").AsSingle(),
			RenderLayers = asset.Get("visibility_layers").AsUInt32(),
			Override = asset.Get("material_override").As<Material>(),
			Overlay = asset.Get("material_overlay").As<Material>(),
			Bounds = nearest.GetAabb(),
		};
		for (int i = 0; i < lods; i++)
		{
			plant.Lods[i] = asset.Call("get_mesh", i).As<Mesh>();
			plant.Begin[i] = i == 0 ? 0f : plant.End[i - 1];
			plant.End[i] = asset.Call("get_lod_range", i).AsSingle();
			plant.Shadows[i] = i < shadowLod || i > lastShadow ? GeometryInstance3D.ShadowCastingSetting.Off : cast;
		}
		if (separateShadow)
		{
			// Near plants cast the shadow of a simple model, until that model itself is drawn.
			plant.End[lods] = plant.Begin[shadowLod];
			plant.Shadows[lods] = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
		}
		return plant;
	}

	private bool NeedsUpdate(Plot plot)
	{
		float distance = Distance(plot);
		for (int i = 0; i < plot.Layers.Length; i++)
		{
			if (IsWanted(plot, i, distance) != plot.Layers[i] is not null) return true;
		}
		return false;
	}

	private float Distance(Plot plot)
	{
		Vector2 eye = new(_scanned.X, _scanned.Z);
		return eye.DistanceTo(eye.Clamp(plot.Area.Position, plot.Area.End));
	}

	private bool IsWanted(Plot plot, int layer, float distance)
	{
		float reach = plot.Plant.End[layer] + plot.Plant.FadeMargin + Preload;
		return distance < (plot.Layers[layer] is null ? reach : reach + KeepExtra);
	}

	private void Update(Plot plot)
	{
		float distance = Distance(plot);
		// The shadow comes last and takes the buffer of its LOD, which reaches farther.
		for (int i = 0; i < plot.Layers.Length; i++)
		{
			bool wanted = IsWanted(plot, i, distance);
			if (wanted && plot.Layers[i] is null)
			{
				plot.Layers[i] = CreateLayer(plot, i);
				AddChild(plot.Layers[i]);
			}
			else if (!wanted && plot.Layers[i] is not null)
			{
				plot.Layers[i].QueueFree();
				plot.Layers[i] = null;
			}
		}
	}

	private static MultiMeshInstance3D CreateLayer(Plot plot, int layer)
	{
		Plant plant = plot.Plant;
		if (!plot.HasBounds) MeasureBounds(plot);

		float margin = plant.FadeMargin;
		float begin = Mathf.Max(plant.Begin[layer] - margin, 0f);
		// The C# wrapper would hold the buffer until the garbage collector runs, so it is dropped at once.
		using MultiMesh buffer = layer < plant.Lods.Length ? CreateBuffer(plot, plant.Lods[layer]) : plot.Layers[plant.ShadowLod].Multimesh;
		return new MultiMeshInstance3D
		{
			Multimesh = buffer,
			Position = plot.Origin,
			CastShadow = plant.Shadows[layer],
			Layers = plant.RenderLayers,
			MaterialOverride = plant.Override,
			MaterialOverlay = plant.Overlay,
			// All LODs share the bounds of the nearest one: the distance is measured to their center.
			CustomAabb = plot.Bounds,
			VisibilityRangeBegin = begin,
			VisibilityRangeEnd = plant.End[layer] + margin,
			VisibilityRangeBeginMargin = begin > 0f ? margin : 0f,
			VisibilityRangeEndMargin = margin,
			VisibilityRangeFadeMode = margin > 0f ? GeometryInstance3D.VisibilityRangeFadeModeEnum.Self : GeometryInstance3D.VisibilityRangeFadeModeEnum.Disabled,
		};
	}

	private static void MeasureBounds(Plot plot)
	{
		plot.Bounds = plot.Transforms[0].AsTransform3D() * plot.Plant.Bounds;
		for (int i = 1; i < plot.Transforms.Count; i++)
		{
			plot.Bounds = plot.Bounds.Merge(plot.Transforms[i].AsTransform3D() * plot.Plant.Bounds);
		}
		plot.HasBounds = true;
	}

	private static MultiMesh CreateBuffer(Plot plot, Mesh mesh)
	{
		int count = plot.Transforms.Count;
		var values = new float[count * Stride];
		for (int i = 0; i < count; i++)
		{
			Transform3D transform = plot.Transforms[i].AsTransform3D();
			int at = i * Stride;
			for (int row = 0; row < 3; row++)
			{
				values[at++] = transform.Basis[0][row];
				values[at++] = transform.Basis[1][row];
				values[at++] = transform.Basis[2][row];
				values[at++] = transform.Origin[row];
			}
			Color color = i < plot.Colors.Length ? plot.Colors[i] : Colors.White;
			values[at++] = color.R;
			values[at++] = color.G;
			values[at++] = color.B;
			values[at] = color.A;
		}
		return new MultiMesh
		{
			// The format must be set before the number of plants.
			TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
			UseColors = true,
			Mesh = mesh,
			CustomAabb = plot.Bounds,
			InstanceCount = count,
			Buffer = values,
		};
	}
}
