extends SceneTree
# Rebakes the navigation mesh of a level. Run it after walls, floors or the terrain have been moved:
#   Godot_v4.8-stable_mono_win64_console.exe --headless --path . -s tools/bake_navigation.gd [-- res://scenes/Other.tscn]
# Do not use the "Bake NavigationMesh" button of the editor: it does not see the ground of Terrain3D.
# The settings (agent size, baked area) are in the NavigationMesh resource of the region.

const DEFAULT_LEVEL := "res://scenes/TestLevel.tscn"


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var path: String = args[0] if args.size() > 0 else DEFAULT_LEVEL
	var scene := load(path) as PackedScene
	if scene == null:
		push_error("Bake: cannot load %s" % path)
		quit(1)
		return

	var level := scene.instantiate()
	# The level must not play while it is being baked.
	level.process_mode = Node.PROCESS_MODE_DISABLED
	root.add_child(level)
	await process_frame

	var regions := level.find_children("*", "NavigationRegion3D", true, false)
	if regions.is_empty():
		push_error("Bake: no NavigationRegion3D in %s" % path)
	var failed := regions.is_empty()
	for region: NavigationRegion3D in regions:
		failed = not _bake(level, region) or failed
	quit(1 if failed else 0)


func _bake(level: Node, region: NavigationRegion3D) -> bool:
	var mesh := region.navigation_mesh
	if mesh == null or not mesh.resource_path.ends_with(".res"):
		push_error("Bake: %s needs a NavigationMesh saved as its own .res file" % region.name)
		return false

	var source := NavigationMeshSourceGeometryData3D.new()
	NavigationServer3D.parse_source_geometry_data(mesh, source, region)

	var area := mesh.filter_baking_aabb
	area.position += mesh.filter_baking_aabb_offset
	for terrain in level.find_children("*", "Terrain3D", true, false):
		# false: take the whole ground, not only the parts painted as navigable.
		var faces: PackedVector3Array = terrain.generate_nav_mesh_source_geometry(region.global_transform * area, false)
		source.add_faces(faces, region.global_transform.affine_inverse())

	NavigationServer3D.bake_from_source_geometry_data(mesh, source)
	if mesh.get_polygon_count() == 0:
		push_error("Bake: the mesh of %s is empty, the old file is kept" % region.name)
		return false

	var error := ResourceSaver.save(mesh, mesh.resource_path, ResourceSaver.FLAG_COMPRESS)
	print("Bake: %s, %d polygons, %s" % [mesh.resource_path, mesh.get_polygon_count(), error_string(error)])
	return error == OK
