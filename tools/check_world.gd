extends SceneTree
# Checks the world generator. Works on a copy in memory, saves nothing unless asked.
#   Godot_v4.8-stable_mono_win64_console.exe --path . -s tools/check_world.gd -- check
#   check       same seed gives the same world, a locked region does not change
#   bench       FPS on one lap at eye height over the saved world
#   shots=DIR   pictures of the saved world
#   save=DIR    generates the world and saves the regions there, to measure their size

const SCENE := "res://scenes/World.tscn"
const LOCKED := Vector2i(0, 0)

var _level: Node3D
var _terrain: Node
var _tool: Node
var _camera := Camera3D.new()


func _initialize() -> void:
	await process_frame
	_level = (load(SCENE) as PackedScene).instantiate()
	_level.get_node("Player").process_mode = Node.PROCESS_MODE_DISABLED
	_level.get_node("Player").visible = false
	_level.get_node("Player/CanvasLayer").visible = false
	_terrain = _level.get_node("Terrain3D")
	# The tool leaves a running game, so a second one is kept outside the tree.
	_tool = _level.get_node("WorldGenTool")
	_level.remove_child(_tool)
	root.add_child(_level)
	_camera.far = 2500.0
	root.add_child(_camera)
	_camera.make_current()
	_terrain.set_camera(_camera)
	for i in 10:
		await process_frame

	for argument in OS.get_cmdline_user_args():
		if argument == "check":
			_check()
		elif argument == "bench":
			await _bench()
		elif argument.begins_with("shots="):
			await _shots(argument.trim_prefix("shots="))
		elif argument.begins_with("save="):
			_tool.Generate(true, true)
			_terrain.data.save_directory(argument.trim_prefix("save="))
	_tool.free()
	quit()


func _digest(location: Vector2i) -> String:
	var region: Object = _terrain.data.get_region(location)
	var context := HashingContext.new()
	context.start(HashingContext.HASH_MD5)
	context.update(region.height_map.get_data())
	context.update(region.control_map.get_data())
	context.update(region.color_map.get_data())
	var instances: Dictionary = region.instances
	var meshes := instances.keys()
	meshes.sort()
	for mesh: int in meshes:
		var cells: Dictionary = instances[mesh]
		var keys := cells.keys()
		keys.sort()
		for cell: Vector2i in keys:
			# Transforms and colors. The third element is a "needs redraw" flag.
			if cells[cell][0].size() > 0:
				# Loaded arrays carry a type mark that new ones do not, so it is dropped before hashing.
				var transforms := Array(cells[cell][0], TYPE_NIL, &"", null)
				context.update(var_to_bytes([mesh, cell, transforms, cells[cell][1]]))
	return context.finish().hex_encode()


func _digests() -> Dictionary:
	var result := {}
	for region: Object in _terrain.data.get_regions_active():
		result[region.location] = _digest(region.location)
	return result


func _report(what: String, ok: bool) -> void:
	print("CHECK %s: %s" % ["ok  " if ok else "FAIL", what])
	if not ok:
		push_error("CHECK failed: " + what)


func _check() -> void:
	# A copy, so the shared resource keeps the seed and the locks of the project.
	var data: Resource = _tool.Data.duplicate()
	data.LockedRegions = [] as Array[Vector2i]
	_tool.Data = data
	var saved := _digests()
	_tool.Generate(true, true)
	var full := _digests()
	_report("regions: %d" % full.size(), full.size() == data.RegionsPerSide * data.RegionsPerSide)
	# Not a failure: manual edits and changed settings also make a difference.
	print("CHECK info: the saved world %s a new one from the same settings" % ["equals" if saved == full else "differs from"])

	# The rest runs on the four middle regions: the code is the same and it takes seconds.
	data.RegionsPerSide = 2
	_tool.Generate(true, true)
	var first := _digests()
	var outer := 0
	for location: Vector2i in first:
		if not _is_middle(location) and first[location] == full[location]:
			outer += 1
	_report("regions outside the world size stay: %d" % outer, outer == full.size() - 4)
	_tool.Generate(true, true)
	_report("same seed, same world", _digests() == first)
	_tool.Generate(false, true)
	_report("plants only, same world", _digests() == first)

	data.LockedRegions = [LOCKED] as Array[Vector2i]
	data.Seed += 1
	for mode: Array in [[true, true], [false, true], [true, false]]:
		var before := _digests()
		data.TreeDensity *= 0.8
		_tool.Generate(mode[0], mode[1])
		var now := _digests()
		var changed := 0
		for location: Vector2i in now:
			if location != LOCKED and _is_middle(location) and now[location] != before[location]:
				changed += 1
		_report("locked region stays, relief %s, plants %s" % mode, now[LOCKED] == first[LOCKED])
		_report("the other regions change: %d" % changed, changed == 3)


func _is_middle(location: Vector2i) -> bool:
	return location.x >= -1 and location.x < 1 and location.y >= -1 and location.y < 1


func _look(from: Vector3, to: Vector3) -> void:
	_camera.look_at_from_position(from, to)


func _ground(x: float, z: float, up: float) -> Vector3:
	return Vector3(x, _terrain.data.get_height(Vector3(x, 0, z)) + up, z)


func _shots(directory: String) -> void:
	var player: Vector3 = _level.get_node("Player").position
	var views := {
		"spawn": [player + Vector3.UP * 1.6, player + Vector3(20, 2, -40)],
		"spawn_back": [player + Vector3.UP * 1.6, player + Vector3(-20, 2, 40)],
		"border": [_ground(0, 60, 6), _ground(0, -40, 0)],
		"aerial": [Vector3(-650, 330, 650), Vector3(0, 0, 0)],
		"top": [Vector3(0, 900, 0.1), Vector3.ZERO],
	}
	for view: String in views:
		# From high above the fog hides everything.
		_level.get_node("WorldEnvironment").environment.fog_enabled = view not in ["aerial", "top"]
		_look(views[view][0], views[view][1])
		for i in 30:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s.png" % [directory, view])


func _bench() -> void:
	const LAP := 12.0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	var viewport := root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(viewport, true)
	# The 3D picture is always rendered 1080 lines high, whatever the window is.
	root.scaling_3d_scale = minf(1080.0 / root.size.y, 2.0)
	print("BENCH %s, %s, 3D %s, video memory %d MB, engine memory %d MB" % [RenderingServer.get_video_adapter_name(),
		RenderingServer.get_current_rendering_driver_name(), Vector2(root.size) * root.scaling_3d_scale,
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) >> 20, OS.get_static_memory_usage() >> 20])
	print("BENCH set | avg FPS | 1% low FPS | GPU ms | CPU render ms | draw calls | M triangles")
	for plants: bool in [false, true]:
		for id: int in _terrain.assets.get_mesh_count():
			_terrain.assets.get_mesh_asset(id).enabled = plants
		_tour(0.0)
		for i in 120:
			await process_frame
		var times := PackedFloat64Array()
		var gpu := 0.0
		var cpu := 0.0
		var calls := 0.0
		var triangles := 0.0
		var start := Time.get_ticks_usec()
		var last := start
		while last - start < LAP * 1e6:
			_tour((last - start) / (LAP * 1e6))
			await process_frame
			var now := Time.get_ticks_usec()
			times.append((now - last) / 1000.0)
			last = now
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(viewport)
			cpu += RenderingServer.viewport_get_measured_render_time_cpu(viewport)
			calls += RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
			triangles += RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
		var count := times.size()
		times.sort()
		var worst := times.slice(count * 99 / 100)
		var worst_sum := 0.0
		for time in worst:
			worst_sum += time
		print("BENCH %s | %.0f | %.0f | %.2f | %.2f | %.0f | %.2f" % ["all" if plants else "ground", count * 1e6 / (last - start),
			1000.0 * worst.size() / worst_sum, gpu / count, cpu / count, calls / count, triangles / count / 1e6])


func _tour(t: float) -> void:
	var angle := t * TAU
	var from := _ground(cos(angle) * 300.0, sin(angle) * 300.0, 1.7)
	_look(from, from + Vector3(-cos(angle + 0.6), 0.02, -sin(angle + 0.6)))
