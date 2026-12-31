using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using TokisanGames;

/// <summary>
/// WG.1: builds one 256x256 m region at launch and fills it with placeholders.
/// Keys: N next seed, G grass on/off, F free camera (WASD, Shift, mouse).
/// Arguments after "--": --shots=DIR, --bench, --check, --seed=N.
/// </summary>
public partial class WorldGenPrototype : Node3D
{
	[Export] public int Seed = 7;
	[Export(PropertyHint.Range, "0,2,0.05")] public float TreeDensity = 1f;
	[Export(PropertyHint.Range, "0,2,0.05")] public float RockDensity = 1f;
	[Export(PropertyHint.Range, "0,2,0.05")] public float GrassDensity = 1f;

	private enum Kind { Rock, Tree, Grass }

	private sealed record Entry(Kind Kind, ScatterRule Rule, Func<int, Mesh> Mesh, float Near, float Middle, float Far, bool Shadows);

	// AddTransforms slows down with the square of the list length: 104k at once took 8 s.
	private const int Batch = 2000;

	private readonly List<Entry> _entries = new();
	private Terrain3D _terrain;
	private WorldGenCore _core;
	private CharacterBody3D _player;
	private Camera3D _freeCamera;
	private Label _label;
	private bool _grassVisible = true;
	private string _summary = "";

	public override void _Ready()
	{
		_terrain = Terrain3D.Bind(GetNode("Terrain3D"));
		// Terrain3D empties the texture list in a running game once the textures are on the GPU. A change of the mesh
		// list builds the ground material again, so it needs the full list back. Nothing is written to the file.
		_terrain.Assets = Terrain3DAssets.Bind(ResourceLoader.Load("res://terrain/terrain_assets.tres", "", ResourceLoader.CacheMode.Ignore));
		// The rock texture is brown; the concepts show pale limestone.
		_terrain.Assets.GetTextureAsset(0).AlbedoColor = new Color(1.45f, 1.45f, 1.5f);
		_player = GetNode<CharacterBody3D>("Player");
		_player.ProcessMode = ProcessModeEnum.Disabled;
		_freeCamera = new Camera3D { Far = 2000f };
		AddChild(_freeCamera);
		var layer = new CanvasLayer();
		_label = new Label { Position = new Vector2(12, 8) };
		layer.AddChild(_label);
		AddChild(layer);

		foreach (string argument in OS.GetCmdlineUserArgs())
		{
			if (argument.StartsWith("--seed=")) Seed = int.Parse(argument["--seed=".Length..]);
		}

		// Distant hills around the region, so its edge is not a hole in the world. Drawn by the material, no collision.
		_terrain.Material = Terrain3DMaterial.Bind(_terrain.Material.Duplicate(true));
		_terrain.Material.WorldBackground = Terrain3DMaterial.WorldBackgroundEnum.Noise;
		_terrain.Material.SetShaderParam("world_noise_height", 45f);
		_terrain.Material.SetShaderParam("world_noise_scale", 6f);

		DefineEntries();
		CreateMeshAssets();
		Regenerate();
		AddBounds();
		_ = RunArguments();
	}

	// ---- What grows where ----

	private void DefineEntries()
	{
		// Rocks first, then trees: the order decides who gets the place.
		Add(Kind.Rock, new() { Name = "cliff-block", Spacing = 2.7f, Forest = 0.8f, Meadow = 0.8f, SlopeMin = 46, SlopeMax = 88,
			ScaleMin = 1.4f, ScaleMax = 3.6f, Sink = 0.45f, AlignToSlope = true, Radius = 0.9f }, PlaceholderMeshes.CliffBlock, 45, 110, 500, true);
		Add(Kind.Rock, new() { Name = "boulder", Spacing = 5f, CliffFoot = 0.45f, Meadow = 0.012f, Forest = 0.05f, SlopeMax = 42,
			ScaleMin = 0.45f, ScaleMax = 1.7f, Sink = 0.25f, AlignToSlope = true, Radius = 1.0f }, PlaceholderMeshes.Boulder, 35, 90, 300, true);
		Add(Kind.Rock, new() { Name = "stones", Spacing = 1.8f, CliffFoot = 0.4f, Meadow = 0.012f, Forest = 0.03f, SlopeMax = 45,
			ScaleMin = 0.8f, ScaleMax = 2.0f, AlignToSlope = true }, PlaceholderMeshes.Stones, 25, 70, 0, false);

		Add(Kind.Tree, new() { Name = "oak", Spacing = 5.2f, Forest = 0.8f, Meadow = 0.012f, SlopeMax = 32,
			ScaleMin = 0.8f, ScaleMax = 1.5f, Radius = 1.5f }, PlaceholderMeshes.Oak, 40, 110, 600, true);
		Add(Kind.Tree, new() { Name = "pine", Spacing = 9f, Forest = 0.45f, ForestEdge = 0.15f, CliffFoot = 0.12f, SlopeMax = 36,
			ScaleMin = 0.8f, ScaleMax = 1.3f, Radius = 1.4f }, PlaceholderMeshes.Pine, 40, 110, 600, true);
		Add(Kind.Tree, new() { Name = "cypress", Spacing = 5f, ForestEdge = 0.4f, Meadow = 0.25f, PatchSize = 45, PatchShare = 0.10f, SlopeMax = 28,
			ScaleMin = 0.85f, ScaleMax = 1.35f, Radius = 0.9f }, PlaceholderMeshes.Cypress, 40, 110, 600, true);
		Add(Kind.Tree, new() { Name = "olive", Spacing = 6.5f, Meadow = 0.55f, PatchSize = 34, PatchShare = 0.13f, SlopeMax = 24,
			ScaleMin = 0.85f, ScaleMax = 1.35f, Radius = 1.6f }, PlaceholderMeshes.Olive, 40, 110, 600, true);
		Add(Kind.Tree, new() { Name = "bush", Spacing = 2.8f, Forest = 0.16f, ForestEdge = 0.32f, CliffFoot = 0.22f, Meadow = 0.015f, SlopeMax = 42,
			ScaleMin = 0.6f, ScaleMax = 1.7f, Sink = 0.05f, Radius = 0.35f }, PlaceholderMeshes.Bush, 30, 80, 220, true);

		Add(Kind.Grass, new() { Name = "grass", Spacing = 0.62f, Meadow = 0.95f, Forest = 0.35f, SlopeMax = 38,
			ScaleMin = 0.7f, ScaleMax = 1.5f, TintByDryness = true }, PlaceholderMeshes.GrassTuft, 26, 75, 0, false);
		Add(Kind.Grass, new() { Name = "poppies", Spacing = 1.3f, Meadow = 0.5f, PatchSize = 18, PatchShare = 0.10f, SlopeMax = 28 },
			PlaceholderMeshes.Poppies, 22, 70, 0, false);
		Add(Kind.Grass, new() { Name = "daisies", Spacing = 1.2f, Meadow = 0.5f, PatchSize = 15, PatchShare = 0.10f, SlopeMax = 28 },
			PlaceholderMeshes.Daisies, 22, 60, 0, false);
		Add(Kind.Grass, new() { Name = "lavender", Spacing = 0.9f, Meadow = 0.6f, ForestEdge = 0.2f, PatchSize = 14, PatchShare = 0.06f, SlopeMax = 30,
			ScaleMin = 0.9f, ScaleMax = 1.5f }, PlaceholderMeshes.Lavender, 22, 70, 0, false);
	}

	private void Add(Kind kind, ScatterRule rule, Func<int, Mesh> mesh, float near, float middle, float far, bool shadows)
	{
		rule.MeshId = _entries.Count;
		_entries.Add(new Entry(kind, rule, mesh, near, middle, far, shadows));
	}

	private void CreateMeshAssets()
	{
		// Terrain3D draws the instances itself: 32 m cells with a mesh per distance. It takes a scene with nodes named *LOD0, *LOD1...
		// Only the loaded resource changes, nothing is written to terrain_assets.tres.
		foreach (Entry entry in _entries)
		{
			int lods = entry.Far > 0 ? 3 : 2;
			var root = new Node3D { Name = entry.Rule.Name };
			for (int lod = 0; lod < lods; lod++)
			{
				var node = new MeshInstance3D { Name = $"MeshLOD{lod}", Mesh = entry.Mesh(lod) };
				root.AddChild(node);
				node.Owner = root;
			}
			var scene = new PackedScene();
			scene.Pack(root);
			root.Free();

			Terrain3DMeshAsset asset = Terrain3DMeshAsset.Instantiate();
			asset.Name = entry.Rule.Name;
			asset.SceneFile = scene;
			asset.HeightOffset = 0;
			asset.CastShadows = entry.Shadows ? RenderingServer.ShadowCastingSetting.On : RenderingServer.ShadowCastingSetting.Off;
			_terrain.Assets.SetMeshAsset(entry.Rule.MeshId, asset);
			asset = _terrain.Assets.GetMeshAsset(entry.Rule.MeshId);
			asset.LastLod = lods - 1;
			asset.LastShadowLod = lods - 1;
			asset.Lod0Range = entry.Near;
			asset.Lod1Range = entry.Middle;
			if (lods == 3) asset.Lod2Range = entry.Far;
		}
	}

	// ---- Generation ----

	private void Regenerate()
	{
		var clock = Stopwatch.StartNew();
		_core = new WorldGenCore(Seed);
		_core.Generate();
		long reliefTime = clock.ElapsedMilliseconds;
		ApplyTerrain(_core);
		long terrainTime = clock.ElapsedMilliseconds;
		long scatterTime = 0;

		var counts = new int[3];
		foreach (Entry entry in _entries)
		{
			var transforms = new List<Transform3D>();
			var colors = new List<Color>();
			long start = clock.ElapsedMilliseconds;
			_core.Scatter(entry.Rule, DensityOf(entry.Kind), transforms, colors);
			scatterTime += clock.ElapsedMilliseconds - start;
			counts[(int)entry.Kind] += transforms.Count;
			_terrain.Instancer.ClearByMesh(entry.Rule.MeshId);
			for (int from = 0; from < transforms.Count; from += Batch)
			{
				int count = Math.Min(Batch, transforms.Count - from);
				var part = new Godot.Collections.Array();
				for (int i = from; i < from + count; i++) part.Add(transforms[i]);
				_terrain.Instancer.AddTransforms(entry.Rule.MeshId, part, colors.GetRange(from, count).ToArray(), false);
			}
		}
		_terrain.Instancer.UpdateMmis(-1, new Vector2I(int.MaxValue, int.MaxValue), true);
		PlacePlayer();

		_summary = $"seed {Seed}: rocks {counts[0]}, trees and bushes {counts[1]}, grass and flowers {counts[2]}, " +
			$"relief {reliefTime} ms, terrain {terrainTime - reliefTime} ms, scatter {scatterTime} ms, all {clock.ElapsedMilliseconds} ms";
		GD.Print(_summary);
	}

	private float DensityOf(Kind kind) => kind switch { Kind.Rock => RockDensity, Kind.Tree => TreeDensity, _ => GrassDensity };

	private void ApplyTerrain(WorldGenCore core)
	{
		const int Count = WorldGenCore.Size * WorldGenCore.Size;
		var heights = new byte[Count * 4];
		var control = new byte[Count * 4];
		var tint = new byte[Count * 4];
		Buffer.BlockCopy(core.Height, 0, heights, 0, heights.Length);

		// Texture order in terrain_assets.tres.
		const uint Rock = 0, Grass = 1, DryGrass = 2, Dirt = 3;
		for (int i = 0; i < Count; i++)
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
			BitConverter.TryWriteBytes(control.AsSpan(i * 4), ground << 27 | overlay << 22 | (uint)(blend * 255f) << 14);

			// The grass texture is a saturated green. The color map pulls it to the muted warm palette of the concepts.
			Color color = new Color(0.98f, 0.84f, 0.70f).Lerp(Colors.White, Mathf.Max(rock, core.Dry[i] * 0.6f));
			color *= Mathf.Lerp(1f, 0.72f, core.Forest[i]);
			tint[i * 4] = (byte)(color.R * 255f);
			tint[i * 4 + 1] = (byte)(color.G * 255f);
			tint[i * 4 + 2] = (byte)(color.B * 255f);
			tint[i * 4 + 3] = 128;      // roughness unchanged
		}

		const int Size = WorldGenCore.Size;
		var images = new Godot.Collections.Array
		{
			Image.CreateFromData(Size, Size, false, Image.Format.Rf, heights),
			Image.CreateFromData(Size, Size, false, Image.Format.Rf, control),
			Image.CreateFromData(Size, Size, false, Image.Format.Rgba8, tint),
		};
		_terrain.Data.ImportImages(images, Vector3.Zero, 0, 1);
		_terrain.Collision.Build();
	}

	private void PlacePlayer()
	{
		// An open, gentle place that looks at the cliff.
		float best = float.MinValue;
		Vector3 place = Vector3.Zero;
		for (int z = 40; z < 216; z += 4)
		for (int x = 40; x < 216; x += 4)
		{
			int i = z * WorldGenCore.Size + x;
			float score = -_core.Slope[i] * 0.05f - _core.Forest[i] * 3f - _core.CliffFoot[i] * 4f - new Vector2(x - 128, z - 128).Length() * 0.01f;
			if (score <= best) continue;
			best = score;
			place = new Vector3(x, _core.SampleHeight(x, z) + 0.3f, z);
		}
		_player.Position = place;
		_player.Velocity = Vector3.Zero;
		_player.Rotation = new Vector3(0, YawTo(place, Steepest()), 0);
	}

	private Vector3 Steepest()
	{
		// The middle of the cliff zone, not one steep pixel.
		int best = 0;
		for (int i = 0; i < _core.CliffFoot.Length; i++)
		{
			int x = i % WorldGenCore.Size, z = i / WorldGenCore.Size;
			if (x < 40 || z < 40 || x > 216 || z > 216) continue;
			if (_core.CliffFoot[i] + _core.Slope[i] * 0.01f > _core.CliffFoot[best] + _core.Slope[best] * 0.01f) best = i;
		}
		return new Vector3(best % WorldGenCore.Size, _core.Height[best], best / WorldGenCore.Size);
	}

	private static float YawTo(Vector3 from, Vector3 to) => Mathf.Atan2(from.X - to.X, from.Z - to.Z);

	private void AddBounds()
	{
		var body = new StaticBody3D { CollisionMask = 0 };
		for (int side = 0; side < 4; side++)
		{
			bool alongX = side < 2;
			float edge = side % 2 == 0 ? 2f : WorldGenCore.Size - 3f;
			body.AddChild(new CollisionShape3D
			{
				Shape = new BoxShape3D { Size = alongX ? new Vector3(256, 200, 1) : new Vector3(1, 200, 256) },
				Position = alongX ? new Vector3(128, 40, edge) : new Vector3(edge, 40, 128),
			});
		}
		AddChild(body);
	}

	// ---- Keys ----

	public override void _UnhandledInput(InputEvent @event)
	{
		if (@event is InputEventMouseMotion motion && _freeCamera.Current && Input.MouseMode == Input.MouseModeEnum.Captured)
		{
			Vector3 rotation = _freeCamera.Rotation;
			rotation.Y -= motion.Relative.X * 0.002f;
			rotation.X = Mathf.Clamp(rotation.X - motion.Relative.Y * 0.002f, -1.5f, 1.5f);
			_freeCamera.Rotation = rotation;
		}
		if (@event is not InputEventKey { Pressed: true, Echo: false } key) return;
		switch (key.PhysicalKeycode)
		{
			case Key.N:
				Seed++;
				Regenerate();
				break;
			case Key.G:
				_grassVisible = !_grassVisible;
				SetVisible(Kind.Grass, _grassVisible);
				break;
			case Key.F:
				SetFreeCamera(!_freeCamera.Current);
				break;
		}
	}

	public override void _Process(double delta)
	{
		_label.Text = $"{Engine.GetFramesPerSecond()} FPS\n{_summary}\nN: next seed   G: grass   F: free camera";
		if (!_freeCamera.Current || _player.ProcessMode == ProcessModeEnum.Inherit) return;
		Vector2 input = Input.GetVector("move_left", "move_right", "move_forward", "move_back");
		float speed = Input.IsActionPressed("sprint") ? 60f : 18f;
		_freeCamera.Position += _freeCamera.Basis * new Vector3(input.X, 0, input.Y) * speed * (float)delta;
	}

	private void SetFreeCamera(bool free)
	{
		var camera = _player.GetNode<Camera3D>("Head/Camera3D");
		if (free) _freeCamera.GlobalTransform = camera.GlobalTransform;
		(free ? _freeCamera : camera).MakeCurrent();
		_terrain.SetCamera(free ? _freeCamera : camera);
		_player.ProcessMode = free ? ProcessModeEnum.Disabled : ProcessModeEnum.Inherit;
	}

	private void SetVisible(Kind kind, bool visible)
	{
		foreach (Entry entry in _entries)
		{
			if (entry.Kind == kind) _terrain.Assets.GetMeshAsset(entry.Rule.MeshId).Enabled = visible;
		}
	}

	// ---- Checks from the command line ----

	private async Task RunArguments()
	{
		bool quit = false;
		foreach (string argument in OS.GetCmdlineUserArgs())
		{
			try
			{
				if (argument == "--check") await Check();
				else if (argument == "--bench") await Bench();
				else if (argument.StartsWith("--shots=")) await Shots(argument["--shots=".Length..]);
				else continue;
			}
			catch (Exception exception)
			{
				GD.PrintErr(exception);
			}
			quit = true;
		}
		if (quit) GetTree().Quit();
		else _player.ProcessMode = ProcessModeEnum.Inherit;
	}

	private async Task Frames(int count)
	{
		for (int i = 0; i < count; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
	}

	private void Look(Vector3 from, Vector3 to)
	{
		_freeCamera.LookAtFromPosition(from, to);
		_freeCamera.MakeCurrent();
		_terrain.SetCamera(_freeCamera);
	}

	private Vector3 Above(float x, float z, float height) => new(x, _core.SampleHeight(x, z) + height, z);

	private async Task Shots(string directory)
	{
		_label.Visible = false;
		_player.Visible = false;
		_player.GetNode<CanvasLayer>("CanvasLayer").Visible = false;
		Vector3 cliff = Steepest(), player = _player.Position;
		Vector3 away = ((player - cliff) * new Vector3(1, 0, 1)).Normalized();
		Vector3 near = cliff + away * 40f;
		Vector3 forest = FindForest();
		var views = new (string Name, Vector3 From, Vector3 To)[]
		{
			("eye", player + Vector3.Up * 1.6f, cliff + Vector3.Up * 3f),
			("eye_back", player + Vector3.Up * 1.6f, player + away * 40f + Vector3.Up * 1.5f),
			("cliff", Above(near.X, near.Z, 5f), cliff),
			("forest", Above(forest.X, forest.Z, 1.7f), Above(128, 128, 3f)),
			("grass", player + Vector3.Up * 1.5f, player + away.Rotated(Vector3.Up, 1.2f) * 6f),
			("aerial", new Vector3(128, 95, 128) + away * 175f, new Vector3(128, 8, 128)),
			("top", new Vector3(128, 260, 128.1f), new Vector3(128, 0, 128)),
		};
		foreach (var (name, from, to) in views)
		{
			Look(from, to);
			await Frames(20);
			await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
			GetViewport().GetTexture().GetImage().SavePng($"{directory}/s{Seed}_{name}.png");
		}
	}

	private Vector3 FindForest()
	{
		for (int ring = 10; ring < 110; ring += 4)
		for (int step = 0; step < 24; step++)
		{
			float x = 128 + Mathf.Cos(step * Mathf.Tau / 24) * ring, z = 128 + Mathf.Sin(step * Mathf.Tau / 24) * ring;
			int i = (int)z * WorldGenCore.Size + (int)x;
			if (_core.Forest[i] > 0.95f && _core.Slope[i] < 20f) return new Vector3(x, 0, z);
		}
		return new Vector3(128, 0, 128);
	}

	private async Task Bench()
	{
		DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
		const float Lap = 5f;
		Engine.MaxFps = 0;
		Rid viewport = GetViewport().GetViewportRid();
		RenderingServer.ViewportSetMeasureRenderTime(viewport, true);
		// The window cannot be larger than the screen, so the 3D picture is rendered at 1080p and scaled down.
		GetViewport().Scaling3DScale = Mathf.Min(1080f / GetWindow().Size.Y, 2f);
		GD.Print($"BENCH {RenderingServer.GetVideoAdapterName()}, 3D {(Vector2)GetWindow().Size * GetViewport().Scaling3DScale}, window {GetWindow().Size}");
		GD.Print("BENCH set | avg FPS | 1% low FPS | GPU ms | CPU render ms | draw calls | M triangles");
		var sets = new (string Name, bool Rocks, bool Trees, bool Grass)[]
		{
			("ground", false, false, false), ("ground+rocks", true, false, false),
			("ground+rocks+trees", true, true, false), ("all", true, true, true),
		};
		foreach (var (name, rocks, trees, grass) in sets)
		{
			SetVisible(Kind.Rock, rocks);
			SetVisible(Kind.Tree, trees);
			SetVisible(Kind.Grass, grass);
			Tour(0f);
			await Frames(120);

			// One lap at eye height, looking across the region; the same path for every set.
			var times = new List<double>();
			double gpu = 0, cpu = 0, calls = 0, triangles = 0;
			var clock = Stopwatch.StartNew();
			double last = 0;
			while (clock.Elapsed.TotalSeconds < Lap)
			{
				Tour((float)clock.Elapsed.TotalSeconds / Lap);
				await Frames(1);
				double now = clock.Elapsed.TotalMilliseconds;
				times.Add(now - last);
				last = now;
				gpu += RenderingServer.ViewportGetMeasuredRenderTimeGpu(viewport);
				cpu += RenderingServer.ViewportGetMeasuredRenderTimeCpu(viewport);
				calls += RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame);
				triangles += RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalPrimitivesInFrame);
			}
			int n = times.Count;
			double average = 1000.0 * n / times.Sum();
			times.Sort();
			double low = 1000.0 / times.Skip(n * 99 / 100).Average();
			GD.Print(string.Format(CultureInfo.InvariantCulture, "BENCH {0} | {1:F0} | {2:F0} | {3:F2} | {4:F2} | {5:F0} | {6:F2}",
				name, average, low, gpu / n, cpu / n, calls / n, triangles / n / 1e6));
		}
	}

	private void Tour(float t)
	{
		float angle = t * Mathf.Tau;
		Vector3 from = Above(128 + Mathf.Cos(angle) * 85f, 128 + Mathf.Sin(angle) * 85f, 1.7f);
		Look(from, from + new Vector3(-Mathf.Cos(angle + 0.6f), 0.02f, -Mathf.Sin(angle + 0.6f)));
	}

	private async Task Check()
	{
		ulong Digest(int seed, float trees, out ulong ground)
		{
			var core = new WorldGenCore(seed);
			core.Generate();
			ground = 14695981039346656037;
			foreach (float height in core.Height) ground = (ground ^ BitConverter.SingleToUInt32Bits(height)) * 1099511628211;
			ulong all = ground;
			foreach (Entry entry in _entries)
			{
				var transforms = new List<Transform3D>();
				core.Scatter(entry.Rule, entry.Kind == Kind.Tree ? trees : 1f, transforms, new List<Color>());
				foreach (Transform3D t in transforms)
				{
					all = (all ^ BitConverter.SingleToUInt32Bits(t.Origin.X + t.Basis.X.X)) * 1099511628211;
					all = (all ^ BitConverter.SingleToUInt32Bits(t.Origin.Y + t.Origin.Z)) * 1099511628211;
				}
			}
			return all;
		}

		ulong first = Digest(Seed, 1f, out ulong ground), second = Digest(Seed, 1f, out _);
		ulong sparse = Digest(Seed, 0.5f, out ulong sparseGround), other = Digest(Seed + 1, 1f, out _);
		GD.Print($"CHECK digest {first:X16}");
		GD.Print($"CHECK same seed, same world: {first == second}");
		GD.Print($"CHECK other seed, other world: {first != other}");
		GD.Print($"CHECK fewer trees, same ground: {ground == sparseGround && sparse != first}");

		// The control map bits are packed by hand above; compare with the addon.
		uint packed = 1u << 27 | 3u << 22 | 77u << 14;
		long addon = Terrain3DUtil.EncBase(1) | Terrain3DUtil.EncOverlay(3) | Terrain3DUtil.EncBlend(77);
		GD.Print($"CHECK control map bits: {packed == addon}");

		// Ground as Terrain3D and the physics see it, against the generator.
		await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
		await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
		var space = GetWorld3D().DirectSpaceState;
		float dataError = 0, rayError = 0;
		int missed = 0;
		for (int z = 8; z < 250; z += 11)
		for (int x = 8; x < 250; x += 11)
		{
			float expected = _core.SampleHeight(x, z);
			dataError = Mathf.Max(dataError, Mathf.Abs((float)_terrain.Data.GetHeight(new Vector3(x, 0, z)) - expected));
			var hit = space.IntersectRay(PhysicsRayQueryParameters3D.Create(new Vector3(x, 150, z), new Vector3(x, -50, z), 1));
			if (hit.Count == 0) missed++;
			else rayError = Mathf.Max(rayError, Mathf.Abs(hit["position"].AsVector3().Y - expected));
		}
		GD.Print($"CHECK terrain data error {dataError:F3} m, collision error {rayError:F3} m, rays without ground {missed}");

		// The player falls on the ground and stays there.
		_player.ProcessMode = ProcessModeEnum.Inherit;
		for (int i = 0; i < 120; i++) await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
		Vector3 p = _player.Position;
		GD.Print($"CHECK player on floor: {_player.IsOnFloor()}, {p.Y - _core.SampleHeight(p.X, p.Z):F2} m above the ground");

		// Key N: a second world in the same run.
		long oaks = _terrain.Assets.GetMeshAsset(3).GetInstanceCount();
		Seed++;
		Regenerate();
		await Frames(5);
		var expectedOaks = new List<Transform3D>();
		var again = new WorldGenCore(Seed);
		again.Generate();
		foreach (Entry entry in _entries.Take(4))
		{
			expectedOaks.Clear();
			again.Scatter(entry.Rule, 1f, expectedOaks, new List<Color>());
		}
		float changed = Mathf.Abs((float)_terrain.Data.GetHeight(new Vector3(90, 0, 90)) - again.SampleHeight(90, 90));
		GD.Print($"CHECK next seed: height error {changed:F3} m, oaks {oaks} -> {_terrain.Assets.GetMeshAsset(3).GetInstanceCount()} " +
			$"(expected {expectedOaks.Count}), ground textures lost: {_terrain.Material.Get("show_checkered")}");

		foreach (int seed in new[] { 1, 2, 3, 4, 5, 6, 7, 8 })
		{
			var core = new WorldGenCore(seed);
			core.Generate();
			int steep = core.Slope.Count(s => s > 45f), forest = core.Forest.Count(f => f > 0.5f);
			GD.Print($"CHECK seed {seed}: height {core.Height.Min():F0}..{core.Height.Max():F0} m, max slope {core.Slope.Max():F0}, " +
				$"steeper than 45: {steep * 100f / core.Slope.Length:F1}%, forest {forest * 100f / core.Slope.Length:F0}%");
		}
	}
}
