using System;
using System.Collections.Generic;
using System.Diagnostics;
using Godot;

/// <summary>
/// Editor tool: builds the world from <see cref="WorldGenData"/> and writes it into Terrain3D as ordinary terrain data.
/// Nothing goes to disk until the scene is saved. In the game this node removes itself.
/// </summary>
[Tool]
public partial class WorldGenTool : Node
{
	// Terrain3D slows down with the square of the list length: 104k plants at once took 8 s.
	private const int Batch = 2000;
	// Texture order in the Terrain3D asset list.
	private const uint Rock = 0, Grass = 1, DryGrass = 2, Dirt = 3;

	[Export] public WorldGenData Data { get; set; }
	[Export] public Node3D Terrain { get; set; }
	/// <summary>Optional. Put on the ground after the relief changes; X and Z stay.</summary>
	[Export] public Node3D Spawn { get; set; }

	[ExportToolButton("Generate everything")] public Callable EverythingButton => Callable.From(() => Ask(true, true));
	[ExportToolButton("Relief only (removes plants)")] public Callable ReliefButton => Callable.From(() => Ask(true, false));
	[ExportToolButton("Plants only (keeps the ground)")] public Callable PlantsButton => Callable.From(() => Ask(false, true));

	public override void _Ready()
	{
		if (!Engine.IsEditorHint()) QueueFree();
	}

	private void Ask(bool relief, bool plants)
	{
#if TOOLS
		string what = relief ? plants ? "the ground and all plants" : "the ground, and remove all plants" : "all plants";
		var dialog = new ConfirmationDialog
		{
			Title = "World generator",
			DialogText = $"Replace {what}?\nManual edits stay only in locked regions ({Data?.LockedRegions.Count ?? 0}).\n" +
				"The editor freezes for several seconds. Files change only when you save the scene.",
		};
		dialog.Confirmed += () => Generate(relief, plants);
		dialog.VisibilityChanged += () => { if (!dialog.Visible) dialog.QueueFree(); };
		EditorInterface.Singleton.PopupDialogCentered(dialog);
#endif
	}

	/// <summary>Public for tools/check_world.gd. Returns false if the settings are wrong.</summary>
	public bool Generate(bool relief, bool plants)
	{
		string problem = FindProblem(relief);
		if (problem is not null)
		{
			GD.PushError($"World generator: {problem}");
			return false;
		}

		var clock = Stopwatch.StartNew();
		// Plain calls instead of the C# wrappers: a wrapper attaches its script to the node, and the editor would save it.
		GodotObject data = Terrain.Get("data").AsGodotObject();
		var core = new WorldGenCore(Data);
		if (relief) core.GenerateRelief();
		// Ground that stays is taken as it is, with manual edits: plants stand on it and textures match at the border.
		ForEachRegion((location, locked) =>
		{
			if (!relief || locked) ReadHeights(data, core, location);
		});
		core.GenerateZones();
		if (relief) WriteGround(data, core);
		int count = WritePlants(core, plants);
		if (relief) PlaceSpawn(core);

#if TOOLS
		if (Engine.IsEditorHint()) EditorInterface.Singleton.MarkSceneAsUnsaved();
#endif
		GD.Print($"World generator: seed {Data.Seed}, {count} plants and rocks, locked regions {Data.LockedRegions.Count}, {clock.ElapsedMilliseconds} ms");
		return true;
	}

	private string FindProblem(bool relief)
	{
		if (Data is null || Terrain is null) return "set Data and Terrain.";
		if (Data.RegionsPerSide < 2 || Data.RegionsPerSide % 2 != 0) return "RegionsPerSide must be even.";
		if (Terrain.Get("region_size").AsInt32() != WorldGenData.RegionSize) return $"the region size of Terrain3D must be {WorldGenData.RegionSize}.";
		if (Terrain.Get("vertex_spacing").AsSingle() != 1f) return "the vertex spacing of Terrain3D must be 1.";

		int meshes = Terrain.Get("assets").AsGodotObject()?.Call("get_mesh_count").AsInt32() ?? 0;
		var used = new HashSet<int>();
		foreach (ScatterRule rule in Data.Rules)
		{
			if (rule is null) return "there is an empty rule.";
			if (rule.Spacing < 0.2f) return $"rule '{rule.Name}': Spacing is too small.";
			if (rule.MeshId < 0 || rule.MeshId >= meshes) return $"rule '{rule.Name}': Terrain3D has no mesh {rule.MeshId}.";
			if (!used.Add(rule.MeshId)) return $"rule '{rule.Name}': mesh {rule.MeshId} is used twice.";
		}

		GodotObject data = Terrain.Get("data").AsGodotObject();
		string missing = null;
		ForEachRegion((location, locked) =>
		{
			if ((!relief || locked) && !data.Call("has_region", location).AsBool()) missing = $"region {location} does not exist yet, generate the relief first.";
		});
		return missing;
	}

	private void ForEachRegion(Action<Vector2I, bool> action)
	{
		int half = Data.RegionsPerSide / 2;
		for (int z = -half; z < half; z++)
		for (int x = -half; x < half; x++)
		{
			var location = new Vector2I(x, z);
			action(location, Data.LockedRegions.Contains(location));
		}
	}

	/// <summary>Index of the first point of a region in the arrays of the core.</summary>
	private int FirstIndex(WorldGenCore core, Vector2I location)
	{
		int half = Data.RegionsPerSide / 2;
		return ((location.Y + half) * core.Size + location.X + half) * WorldGenData.RegionSize;
	}

	// ---- Ground ----

	private void ReadHeights(GodotObject data, WorldGenCore core, Vector2I location)
	{
		const int Side = WorldGenData.RegionSize;
		byte[] bytes = data.Call("get_region", location).AsGodotObject().Get("height_map").As<Image>().GetData();
		int first = FirstIndex(core, location);
		for (int row = 0; row < Side; row++)
		{
			Buffer.BlockCopy(bytes, row * Side * 4, core.Height, (first + row * core.Size) * 4, Side * 4);
		}
	}

	private void WriteGround(GodotObject data, WorldGenCore core)
	{
		const int Side = WorldGenData.RegionSize;
		ForEachRegion((location, locked) =>
		{
			if (locked) return;
			var heights = new byte[Side * Side * 4];
			var control = new byte[Side * Side * 4];
			var tint = new byte[Side * Side * 4];
			int first = FirstIndex(core, location);
			for (int row = 0; row < Side; row++)
			{
				Buffer.BlockCopy(core.Height, (first + row * core.Size) * 4, heights, row * Side * 4, Side * 4);
				for (int column = 0; column < Side; column++) PaintPoint(core, first + row * core.Size + column, control, tint, (row * Side + column) * 4);
			}
			var images = new Godot.Collections.Array
			{
				Image.CreateFromData(Side, Side, false, Image.Format.Rf, heights),
				Image.CreateFromData(Side, Side, false, Image.Format.Rf, control),
				Image.CreateFromData(Side, Side, false, Image.Format.Rgba8, tint),
			};
			data.Call("import_images", images, new Vector3(location.X, 0, location.Y) * Side, 0.0, 1.0);
		});
	}

	private static void PaintPoint(WorldGenCore core, int i, byte[] control, byte[] tint, int offset)
	{
		float rock = Mathf.SmoothStep(33f, 45f, core.Slope[i]);
		float forest = core.Forest[i] * 0.55f, dry = core.Dry[i] * 0.85f;
		uint ground = Grass, overlay = DryGrass;
		float blend = dry;
		if (rock > 0.02f)
		{
			ground = dry > 0.5f ? DryGrass : Grass;
			overlay = Rock;
			blend = rock;
		}
		else if (forest > dry)
		{
			overlay = Dirt;
			blend = forest;
		}
		// Bits of the Terrain3D control map: base texture, overlay texture, blend.
		BitConverter.TryWriteBytes(control.AsSpan(offset), ground << 27 | overlay << 22 | (uint)(blend * 255f) << 14);

		// The grass texture is a saturated green. The color map pulls it to the muted warm palette of the concepts.
		Color color = new Color(0.98f, 0.84f, 0.70f).Lerp(Colors.White, Mathf.Max(rock, core.Dry[i] * 0.6f));
		color *= Mathf.Lerp(1f, 0.72f, core.Forest[i]);
		tint[offset] = (byte)(color.R * 255f);
		tint[offset + 1] = (byte)(color.G * 255f);
		tint[offset + 2] = (byte)(color.B * 255f);
		tint[offset + 3] = 128;      // roughness unchanged
	}

	private void PlaceSpawn(WorldGenCore core)
	{
		if (Spawn is null) return;
		Vector3 place = Spawn.Position;
		place.Y = core.SampleHeight(place.X + core.Size * 0.5f, place.Z + core.Size * 0.5f) + 0.2f;
		Spawn.Position = place;
	}

	// ---- Plants and rocks ----

	private int WritePlants(WorldGenCore core, bool plants)
	{
		GodotObject instancer = Terrain.Get("instancer").AsGodotObject();
		int meshes = Terrain.Get("assets").AsGodotObject().Call("get_mesh_count").AsInt32();
		ForEachRegion((location, locked) =>
		{
			if (locked) return;
			for (int mesh = 0; mesh < meshes; mesh++) instancer.Call("clear_by_location", location, mesh);
		});

		int total = 0, half = Data.RegionsPerSide / 2;
		var corner = new Vector3(core.Size, 0, core.Size) * -0.5f;
		var transforms = new List<Transform3D>();
		var colors = new List<Color>();
		var part = new Godot.Collections.Array();
		var partColors = new List<Color>();
		foreach (ScatterRule rule in Data.Rules)
		{
			if (!plants) break;
			transforms.Clear();
			colors.Clear();
			core.Scatter(rule, transforms, colors);
			for (int i = 0; i < transforms.Count; i++)
			{
				Transform3D transform = transforms[i];
				var location = new Vector2I((int)transform.Origin.X / WorldGenData.RegionSize - half, (int)transform.Origin.Z / WorldGenData.RegionSize - half);
				if (!Data.LockedRegions.Contains(location))
				{
					transform.Origin += corner;
					part.Add(transform);
					partColors.Add(colors[i]);
				}
				if (part.Count < Batch && i < transforms.Count - 1) continue;
				if (part.Count > 0) instancer.Call("add_transforms", rule.MeshId, part, partColors.ToArray(), false);
				total += part.Count;
				part = new Godot.Collections.Array();
				partColors.Clear();
			}
		}
		instancer.Call("update_mmis", -1, new Vector2I(int.MaxValue, int.MaxValue), true);
		return total;
	}
}
