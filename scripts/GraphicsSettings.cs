using System;
using Godot;

/// <summary>
/// Applies the graphics level of this PC when the game starts. The level comes from override.cfg, which is not in git:
/// see docs/WORLDGEN.md. Must stand above Terrain3D in the scene, because Terrain3D creates the plants as it enters the tree.
/// </summary>
public partial class GraphicsSettings : Node
{
	private const string Setting = "polyaris/graphics";

	[Export] public Node3D Terrain { get; set; }
	[Export] public GraphicsProfile Low { get; set; }

	public override void _EnterTree()
	{
		string level = ProjectSettings.GetSetting(Setting, "normal").AsString();
		if (level == "normal") return;
		if (level != "low" || Low is null)
		{
			GD.PushWarning($"Graphics: no profile for \"{level}\", using normal.");
			return;
		}

		GetViewport().Scaling3DScale = Low.RenderScale;
		if (Terrain is not null) SimplifyPlants(Low);
	}

	private void SimplifyPlants(GraphicsProfile profile)
	{
		// A fresh copy: the cached one survives a scene reload, and its models would be simplified twice.
		string path = Terrain.Get("assets").As<Resource>().ResourcePath;
		Resource assets = ResourceLoader.Load(path, "", ResourceLoader.CacheMode.Ignore);
		foreach (GodotObject mesh in assets.Get("mesh_list").AsGodotObjectArray<GodotObject>())
		{
			if (Array.IndexOf(profile.HiddenMeshes, mesh.Get("name").AsString()) >= 0) mesh.Set("enabled", false);
			else SkipNearLods(mesh, profile.SkipNearLods);
		}
		// Otherwise Terrain3D reads the list from the file again and drops these changes.
		Terrain.Set("free_editor_textures", false);
		Terrain.Set("assets", assets);
	}

	private static void SkipNearLods(GodotObject mesh, int count)
	{
		if (mesh.Get("scene_file").As<PackedScene>() is not { } scene) return;
		Node root = scene.Instantiate();
		Godot.Collections.Array<Node> lods = root.FindChildren("*LOD?*", "MeshInstance3D", true, false);
		count = Math.Min(count, lods.Count - 1);
		if (count > 0)
		{
			int lastLod = mesh.Get("last_lod").AsInt32() - count;
			int lastShadowLod = mesh.Get("last_shadow_lod").AsInt32() - count;
			int shadowImpostor = mesh.Get("shadow_impostor").AsInt32() - count;
			var ranges = new float[lods.Count - count];
			for (int i = 0; i < ranges.Length; i++) ranges[i] = mesh.Call("get_lod_range", i + count).AsSingle();

			for (int i = 0; i < count; i++) lods[i].Free();
			// Terrain3D takes the order from the number in the name.
			for (int i = count; i < lods.Count; i++) lods[i].Name = $"Model_LOD{i - count}";
			foreach (Node child in root.FindChildren("*", "", true, false)) child.Owner = root;
			var simple = new PackedScene();
			simple.Pack(root);

			mesh.Set("scene_file", simple);
			mesh.Set("last_lod", Math.Max(lastLod, 0));
			mesh.Set("last_shadow_lod", Math.Max(lastShadowLod, 0));
			mesh.Set("shadow_impostor", Math.Max(shadowImpostor, 0));
			for (int i = 0; i < ranges.Length; i++) mesh.Call("set_lod_range", i, ranges[i]);
		}
		root.Free();
	}
}
