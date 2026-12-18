extends SceneTree

const WALL_H := 4.4
const HALL_H := 6.0
const WALL_T := 0.4

var _root: Node3D
var _arch: Node3D
var _ceilings: Node3D
var _furn_root: Node3D
var _loot_root: Node3D
var _lights_root: Node3D
var _props_root: Node3D
var _monsters_root: Node3D

var _mats := {}
var _glb_cache := {}


func _initialize() -> void:
	print("=== Building R.E.P.O. Mansion-Laboratory Scene ===")
	_init_materials()

	_root = Node3D.new()
	_root.name = "MansionLab"

	_arch = _make_group("Architecture", _root)
	_ceilings = _make_group("Ceilings", _arch)
	_props_root = _make_group("StationAndVan", _root)
	_furn_root = _make_group("Furniture", _root)
	_loot_root = _make_group("LootItems", _root)
	_monsters_root = _make_group("Monsters", _root)
	_lights_root = _make_group("Lighting", _root)

	_build_environment_and_moonlight()
	_build_floors_and_courtyard()
	_build_walls_and_doors()
	_build_grand_staircase()
	_build_start_zone_van_and_cart()
	_build_extraction_station()
	_populate_rooms_furniture_loot_lights()
	_spawn_initial_monsters()
	_add_player()
	_add_free_camera()

	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://scenes"))
	var packed := PackedScene.new()
	var pack_err := packed.pack(_root)
	print("PackedScene err=", pack_err)
	var save_err := ResourceSaver.save(packed, "res://scenes/mansion_lab.tscn")
	print("Saved res://scenes/mansion_lab.tscn err=", save_err)
	quit()


func _make_group(gname: String, parent: Node) -> Node3D:
	var n := Node3D.new()
	n.name = gname
	parent.add_child(n)
	n.owner = _root
	return n


func _load_tex(path: String) -> Texture2D:
	return ResourceLoader.load(path) as Texture2D


func _make_mat(tex_path: String, uv_scale: Vector3, roughness: float = 0.78, metallic: float = 0.0, tint: Color = Color.WHITE) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	if tex_path != "":
		m.albedo_texture = _load_tex(tex_path)
	m.albedo_color = tint
	m.roughness = roughness
	m.metallic = metallic
	m.uv1_scale = uv_scale
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	return m


func _init_materials() -> void:
	_mats["marble"] = _make_mat("res://assets/textures/mansion_marble_floor.png", Vector3(0.25, 0.25, 0.25), 0.35, 0.05)
	_mats["wood_floor"] = _make_mat("res://assets/textures/mansion_wood_floor.png", Vector3(0.32, 0.32, 0.32), 0.55, 0.0)
	_mats["lab_floor"] = _make_mat("res://assets/textures/lab_tile_floor.png", Vector3(0.30, 0.30, 0.30), 0.62, 0.05)
	_mats["courtyard"] = _make_mat("res://assets/textures/courtyard_stone.png", Vector3(0.28, 0.28, 0.28), 0.85, 0.0)
	_mats["wall_mansion"] = _make_mat("res://assets/textures/mansion_wall_wainscot.png", Vector3(0.22, 0.22, 0.22), 0.72, 0.0)
	_mats["wall_lab"] = _make_mat("res://assets/textures/lab_wall.png", Vector3(0.25, 0.25, 0.25), 0.75, 0.05)
	_mats["ceiling"] = _make_mat("res://assets/textures/ceiling_dark.png", Vector3(0.25, 0.25, 0.25), 0.82, 0.0)

	var ext_wall := StandardMaterial3D.new()
	ext_wall.albedo_color = Color(0.18, 0.19, 0.22)
	ext_wall.roughness = 0.88
	_mats["exterior"] = ext_wall

	var wood_trim := StandardMaterial3D.new()
	wood_trim.albedo_color = Color(0.16, 0.09, 0.05)
	wood_trim.roughness = 0.52
	_mats["wood_trim"] = wood_trim

	var iron := StandardMaterial3D.new()
	iron.albedo_color = Color(0.10, 0.11, 0.12)
	iron.metallic = 0.82
	iron.roughness = 0.48
	_mats["iron"] = iron

	var win_glass := StandardMaterial3D.new()
	win_glass.albedo_color = Color(0.45, 0.68, 0.95, 0.42)
	win_glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	win_glass.roughness = 0.1
	win_glass.emission_enabled = true
	win_glass.emission = Color(0.26, 0.48, 0.82)
	win_glass.emission_energy_multiplier = 1.4
	_mats["window_glass"] = win_glass


func _add_solid_box(parent: Node, box_name: String, center: Vector3, size: Vector3, mat: Material, add_collision: bool = true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = box_name
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.position = center
	parent.add_child(mi)
	mi.owner = _root

	if add_collision:
		var sb := StaticBody3D.new()
		sb.name = box_name + "_Body"
		mi.add_child(sb)
		sb.owner = _root
		var cs := CollisionShape3D.new()
		cs.name = "Shape"
		var shape := BoxShape3D.new()
		shape.size = size
		cs.shape = shape
		sb.add_child(cs)
		cs.owner = _root
	return mi


func _add_collider_box(parent: Node, cname: String, center: Vector3, size: Vector3) -> void:
	var cs := CollisionShape3D.new()
	cs.name = cname
	var shape := BoxShape3D.new()
	shape.size = size
	cs.shape = shape
	cs.position = center
	parent.add_child(cs)
	cs.owner = _root


func _instantiate_glb(path: String, inst_name: String, parent: Node, pos: Vector3, rot_y_deg: float = 0.0, scale_vec: Vector3 = Vector3.ONE) -> Node3D:
	if not _glb_cache.has(path):
		_glb_cache[path] = ResourceLoader.load(path)
	var scene: PackedScene = _glb_cache[path]
	var inst: Node3D = scene.instantiate()
	inst.name = inst_name
	inst.position = pos
	inst.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	inst.scale = scale_vec
	parent.add_child(inst)
	inst.owner = _root
	return inst


# --- ENVIRONMENT & LIGHTING ---
func _build_environment_and_moonlight() -> void:
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.04, 0.06, 0.12)
	sky_mat.sky_horizon_color = Color(0.11, 0.15, 0.24)
	sky_mat.ground_bottom_color = Color(0.03, 0.04, 0.06)
	sky_mat.ground_horizon_color = Color(0.09, 0.12, 0.18)
	sky.sky_material = sky_mat
	env.sky = sky

	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.24, 0.28, 0.36)
	env.ambient_light_energy = 0.55

	env.fog_enabled = true
	env.fog_light_color = Color(0.18, 0.22, 0.30)
	env.fog_light_energy = 0.75
	env.fog_density = 0.0085
	env.fog_sky_affect = 0.35

	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.18
	we.environment = env
	_lights_root.add_child(we)
	we.owner = _root

	# Cold Moonlight DirectionalLight
	var moon := DirectionalLight3D.new()
	moon.name = "MoonLight"
	moon.light_color = Color(0.68, 0.80, 1.0)
	moon.light_energy = 0.85
	moon.shadow_enabled = true
	moon.rotation_degrees = Vector3(-38.0, 28.0, 0.0)
	_lights_root.add_child(moon)
	moon.owner = _root


func _add_omni(lname: String, pos: Vector3, color: Color, energy: float, light_range: float, shadows: bool = false) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.name = lname
	l.position = pos
	l.light_color = color
	l.light_energy = energy
	l.omni_range = light_range
	l.omni_attenuation = 1.15
	l.shadow_enabled = shadows
	_lights_root.add_child(l)
	l.owner = _root
	return l


func _add_sconce(pos: Vector3, rot_y_deg: float, light_col: Color = Color(1.0, 0.74, 0.42), energy: float = 2.6, light_range: float = 13.0) -> void:
	_instantiate_glb("res://models/furniture/wall_sconce.glb", "WallSconce", _furn_root, pos, rot_y_deg)
	var fwd := Vector3(0, 0, 1).rotated(Vector3.UP, deg_to_rad(rot_y_deg))
	_add_omni("SconceLight", pos + fwd * 0.35 + Vector3(0, 0.28, 0), light_col, energy, light_range, false)


func _add_table_lamp(pos: Vector3, light_col: Color = Color(1.0, 0.78, 0.48), energy: float = 2.2, light_range: float = 10.5) -> void:
	_instantiate_glb("res://models/furniture/table_lamp.glb", "TableLamp", _furn_root, pos, 0.0)
	_add_omni("LampLight", pos + Vector3(0, 0.42, 0), light_col, energy, light_range, false)


func _add_moon_window(wname: String, center: Vector3, along_x: bool, width: float = 3.2, height: float = 3.2) -> void:
	var size := Vector3(width, height, 0.14) if along_x else Vector3(0.14, height, width)
	_add_solid_box(_arch, wname + "_Glass", center, size, _mats["window_glass"], true)
	# Frame bars
	var bar_size := Vector3(0.14, height, 0.22) if along_x else Vector3(0.22, height, 0.14)
	_add_solid_box(_arch, wname + "_Mullion", center, bar_size, _mats["wood_trim"], false)
	# Cold moonlight beam coming inward
	var dir := Vector3(0, 0, -1) if center.z > 0 else Vector3(0, 0, 1)
	if not along_x:
		dir = Vector3(1, 0, 0) if center.x < 0 else Vector3(-1, 0, 0)
	_add_omni(wname + "_MoonGlow", center + dir * 2.2, Color(0.56, 0.74, 1.0), 2.8, 15.0, false)


# --- FLOORS, CEILINGS & COURTYARD (70m x 70m: X[-35..+35], Z[-35..+35]) ---
func _build_floors_and_courtyard() -> void:
	# Courtyard ground (X: -35..+35, Z: +18..+35)
	_add_solid_box(_arch, "Floor_Courtyard", Vector3(0, -0.1, 26.5), Vector3(70.0, 0.2, 17.0), _mats["courtyard"], true)
	# Exterior perimeter fence around Courtyard (Z=+35, X=+-35)
	_add_solid_box(_arch, "Fence_South_L", Vector3(-20.0, 1.1, 34.8), Vector3(30.0, 2.2, 0.35), _mats["iron"], true)
	_add_solid_box(_arch, "Fence_South_R", Vector3(20.0, 1.1, 34.8), Vector3(30.0, 2.2, 0.35), _mats["iron"], true)
	_add_solid_box(_arch, "Fence_Gate_Center", Vector3(0.0, 1.1, 34.8), Vector3(10.0, 2.2, 0.35), _mats["iron"], true)
	_add_solid_box(_arch, "Fence_West", Vector3(-34.8, 1.1, 26.5), Vector3(0.35, 2.2, 17.0), _mats["iron"], true)
	_add_solid_box(_arch, "Fence_East", Vector3(34.8, 1.1, 26.5), Vector3(0.35, 2.2, 17.0), _mats["iron"], true)
	# Courtyard stone pillars with warm gate lamps
	for px in [-4.8, 4.8]:
		_add_solid_box(_arch, "GatePillar", Vector3(px, 1.4, 34.6), Vector3(0.8, 2.8, 0.8), _mats["courtyard"], true)
		_add_omni("GateLamp", Vector3(px, 3.0, 34.6), Color(1.0, 0.78, 0.45), 2.5, 14.0)

	# Room Floors (Y = -0.1, top surface at Y = 0.0)
	_add_solid_box(_arch, "Floor_GrandHall", Vector3(0, -0.1, 6.0), Vector3(22.0, 0.2, 24.0), _mats["marble"], true)
	_add_solid_box(_arch, "Floor_Extraction", Vector3(-16.0, -0.1, 12.0), Vector3(10.0, 0.2, 12.0), _mats["lab_floor"], true)
	_add_solid_box(_arch, "Floor_WestCorridor", Vector3(-27.5, -0.1, 12.0), Vector3(13.0, 0.2, 12.0), _mats["wood_floor"], true)
	_add_solid_box(_arch, "Floor_Dining", Vector3(-22.5, -0.1, 0.0), Vector3(23.0, 0.2, 12.0), _mats["wood_floor"], true)
	_add_solid_box(_arch, "Floor_NorthCorridor", Vector3(0.0, -0.1, -9.0), Vector3(68.0, 0.2, 6.0), _mats["wood_floor"], true)
	_add_solid_box(_arch, "Floor_Living", Vector3(-23.0, -0.1, -23.0), Vector3(22.0, 0.2, 22.0), _mats["wood_floor"], true)
	_add_solid_box(_arch, "Floor_Library", Vector3(0.0, -0.1, -23.0), Vector3(24.0, 0.2, 22.0), _mats["wood_floor"], true)
	_add_solid_box(_arch, "Floor_LabStorage", Vector3(23.0, -0.1, -23.0), Vector3(22.0, 0.2, 22.0), _mats["lab_floor"], true)
	_add_solid_box(_arch, "Floor_EastCorridor", Vector3(13.5, -0.1, 6.0), Vector3(5.0, 0.2, 24.0), _mats["lab_floor"], true)
	_add_solid_box(_arch, "Floor_Kitchen", Vector3(25.0, -0.1, 6.0), Vector3(18.0, 0.2, 24.0), _mats["lab_floor"], true)

	# Ceilings (toggled hidden only for shot 10 overview)
	_add_solid_box(_ceilings, "Ceiling_GrandHall", Vector3(0.0, HALL_H + 0.15, 6.0), Vector3(22.4, 0.3, 24.4), _mats["ceiling"], true)
	_add_solid_box(_ceilings, "Ceiling_West", Vector3(-22.5, WALL_H + 0.15, -8.0), Vector3(23.4, 0.3, 52.4), _mats["ceiling"], true)
	_add_solid_box(_ceilings, "Ceiling_Library", Vector3(0.0, WALL_H + 0.15, -20.0), Vector3(24.4, 0.3, 28.4), _mats["ceiling"], true)
	_add_solid_box(_ceilings, "Ceiling_East", Vector3(22.5, WALL_H + 0.15, -8.0), Vector3(23.4, 0.3, 52.4), _mats["ceiling"], true)


# Helper: build a straight wall segment along X or Z with doorway/window cutouts
func _build_wall_x(wname: String, z_pos: float, x_start: float, x_end: float, height: float, mat: Material, openings: Array = []) -> void:
	# openings: array of { "x0": float, "x1": float, "y0": float, "y1": float, "type": "door"|"window" }
	var sorted := openings.duplicate()
	sorted.sort_custom(func(a, b): return a["x0"] < b["x0"])
	var cur := x_start
	var idx := 0
	for op in sorted:
		var ox0: float = op["x0"]
		var ox1: float = op["x1"]
		var oy0: float = op["y0"]
		var oy1: float = op["y1"]
		if ox0 > cur + 0.05:
			var seg_w := ox0 - cur
			_add_solid_box(_arch, "%s_S%d" % [wname, idx], Vector3(cur + seg_w * 0.5, height * 0.5, z_pos), Vector3(seg_w, height, WALL_T), mat, true)
			idx += 1
		var op_w := ox1 - ox0
		var op_cx := ox0 + op_w * 0.5
		if oy0 > 0.05:
			_add_solid_box(_arch, "%s_Sill%d" % [wname, idx], Vector3(op_cx, oy0 * 0.5, z_pos), Vector3(op_w, oy0, WALL_T), mat, true)
		if oy1 < height - 0.05:
			var top_h := height - oy1
			_add_solid_box(_arch, "%s_Lint%d" % [wname, idx], Vector3(op_cx, oy1 + top_h * 0.5, z_pos), Vector3(op_w, top_h, WALL_T), mat, true)
		if op.get("type", "") == "window":
			_add_moon_window("%s_Win%d" % [wname, idx], Vector3(op_cx, (oy0 + oy1) * 0.5, z_pos), true, op_w, oy1 - oy0)
		cur = ox1
		idx += 1
	if x_end > cur + 0.05:
		var seg_w := x_end - cur
		_add_solid_box(_arch, "%s_End" % wname, Vector3(cur + seg_w * 0.5, height * 0.5, z_pos), Vector3(seg_w, height, WALL_T), mat, true)


func _build_wall_z(wname: String, x_pos: float, z_start: float, z_end: float, height: float, mat: Material, openings: Array = []) -> void:
	var sorted := openings.duplicate()
	sorted.sort_custom(func(a, b): return a["z0"] < b["z0"])
	var cur := z_start
	var idx := 0
	for op in sorted:
		var oz0: float = op["z0"]
		var oz1: float = op["z1"]
		var oy0: float = op["y0"]
		var oy1: float = op["y1"]
		if oz0 > cur + 0.05:
			var seg_l := oz0 - cur
			_add_solid_box(_arch, "%s_S%d" % [wname, idx], Vector3(x_pos, height * 0.5, cur + seg_l * 0.5), Vector3(WALL_T, height, seg_l), mat, true)
			idx += 1
		var op_l := oz1 - oz0
		var op_cz := oz0 + op_l * 0.5
		if oy0 > 0.05:
			_add_solid_box(_arch, "%s_Sill%d" % [wname, idx], Vector3(x_pos, oy0 * 0.5, op_cz), Vector3(WALL_T, oy0, op_l), mat, true)
		if oy1 < height - 0.05:
			var top_h := height - oy1
			_add_solid_box(_arch, "%s_Lint%d" % [wname, idx], Vector3(x_pos, oy1 + top_h * 0.5, op_cz), Vector3(WALL_T, top_h, op_l), mat, true)
		if op.get("type", "") == "window":
			_add_moon_window("%s_Win%d" % [wname, idx], Vector3(x_pos, (oy0 + oy1) * 0.5, op_cz), false, op_l, oy1 - oy0)
		cur = oz1
		idx += 1
	if z_end > cur + 0.05:
		var seg_l := z_end - cur
		_add_solid_box(_arch, "%s_End" % wname, Vector3(x_pos, height * 0.5, cur + seg_l * 0.5), Vector3(WALL_T, height, seg_l), mat, true)


func _place_open_door(dname: String, pos: Vector3, rot_y_deg: float, open_deg: float) -> void:
	var door := _instantiate_glb("res://models/props/mansion_door.glb", dname, _arch, pos, rot_y_deg + open_deg)
	var sb := StaticBody3D.new()
	sb.name = dname + "_Col"
	door.add_child(sb)
	sb.owner = _root
	_add_collider_box(sb, "DoorLeafShape", Vector3(0.575, 1.3, 0.0), Vector3(1.15, 2.6, 0.12))


func _build_walls_and_doors() -> void:
	# Outer Perimeter Walls (X = +-34, Z = -34..+18)
	_build_wall_x("Wall_North_Outer", -34.0, -34.0, 34.0, WALL_H, _mats["wall_mansion"], [
		{"x0": -28.0, "x1": -24.5, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"x0": -19.5, "x1": -16.0, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"x0": -6.0, "x1": -2.5, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"x0": 2.5, "x1": 6.0, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"x0": 20.0, "x1": 23.5, "y0": 0.9, "y1": 3.8, "type": "window"},
	])
	# South Facade (Z = +18) with Main Double Entrance (X = -1.8..+1.8) & Tall Hall Windows
	_build_wall_x("Wall_South_Left", 18.0, -34.0, -11.0, WALL_H, _mats["wall_mansion"], [
		{"x0": -29.0, "x1": -25.5, "y0": 0.9, "y1": 3.8, "type": "window"},
	])
	_build_wall_x("Wall_South_Hall", 18.0, -11.0, 11.0, HALL_H, _mats["wall_mansion"], [
		{"x0": -7.5, "x1": -4.5, "y0": 1.0, "y1": 4.8, "type": "window"},
		{"x0": -1.8, "x1": 1.8, "y0": 0.0, "y1": 3.2, "type": "door"},
		{"x0": 4.5, "x1": 7.5, "y0": 1.0, "y1": 4.8, "type": "window"},
	])
	_build_wall_x("Wall_South_Right", 18.0, 11.0, 34.0, WALL_H, _mats["wall_mansion"], [
		{"x0": 22.0, "x1": 25.5, "y0": 0.9, "y1": 3.8, "type": "window"},
	])

	# West & East Outer Walls
	_build_wall_z("Wall_West_Outer", -34.0, -34.0, 18.0, WALL_H, _mats["wall_mansion"], [
		{"z0": -28.0, "z1": -24.5, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"z0": -2.0, "z1": 1.5, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"z0": 10.5, "z1": 14.0, "y0": 0.9, "y1": 3.8, "type": "window"},
	])
	_build_wall_z("Wall_East_Outer", 34.0, -34.0, 18.0, WALL_H, _mats["wall_lab"], [
		{"z0": -26.0, "z1": -22.5, "y0": 0.9, "y1": 3.8, "type": "window"},
		{"z0": 4.0, "z1": 7.5, "y0": 0.9, "y1": 3.8, "type": "window"},
	])

	# Interior Partition Walls (Two full loop routes!)
	# Grand Hall West Wall (X = -11, Z = -6..+18): Archway to Extraction Bay (Z = +9..+15) and Dining (Z = -3..+1)
	_build_wall_z("Wall_Hall_West", -11.0, -6.0, 18.0, HALL_H, _mats["wall_mansion"], [
		{"z0": -3.2, "z1": 0.2, "y0": 0.0, "y1": 3.2, "type": "door"},
		{"z0": 9.0, "z1": 15.0, "y0": 0.0, "y1": 3.8, "type": "door"},
	])
	# Grand Hall East Wall (X = +11, Z = -6..+18): Doors to East Corridor (Z = +3..+7, Z = +12..+16)
	_build_wall_z("Wall_Hall_East", 11.0, -6.0, 18.0, HALL_H, _mats["wall_mansion"], [
		{"z0": 3.0, "z1": 6.8, "y0": 0.0, "y1": 3.2, "type": "door"},
		{"z0": 12.2, "z1": 15.6, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	# Grand Hall North Wall (Z = -6, X = -11..+11): Twin Archways into North Corridor
	_build_wall_x("Wall_Hall_North", -6.0, -11.0, 11.0, HALL_H, _mats["wall_mansion"], [
		{"x0": -8.5, "x1": -5.0, "y0": 0.0, "y1": 3.4, "type": "door"},
		{"x0": 5.0, "x1": 8.5, "y0": 0.0, "y1": 3.4, "type": "door"},
	])

	# Extraction Bay North & West Walls (X = -21..-11, Z = +6..+18)
	_build_wall_x("Wall_Extraction_North", 6.0, -21.0, -11.0, WALL_H, _mats["wall_lab"], [
		{"x0": -18.5, "x1": -14.5, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	_build_wall_z("Wall_Extraction_West", -21.0, 6.0, 18.0, WALL_H, _mats["wall_lab"], [
		{"z0": 10.0, "z1": 14.0, "y0": 0.0, "y1": 3.0, "type": "door"},
	])

	# Dining / North Corridor Divider (Z = -6, X = -34..-11)
	_build_wall_x("Wall_Dining_North", -6.0, -34.0, -11.0, WALL_H, _mats["wall_mansion"], [
		{"x0": -28.0, "x1": -24.5, "y0": 0.0, "y1": 3.0, "type": "door"},
		{"x0": -16.5, "x1": -13.0, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	# North Corridor South-East Divider (Z = -6, X = +11..+34)
	_build_wall_x("Wall_East_NorthDiv", -6.0, 11.0, 34.0, WALL_H, _mats["wall_lab"], [
		{"x0": 12.2, "x1": 15.2, "y0": 0.0, "y1": 3.0, "type": "door"},
		{"x0": 23.0, "x1": 27.0, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	# Kitchen / East Corridor Divider (X = +16, Z = -6..+18)
	_build_wall_z("Wall_Kitchen_West", 16.0, -6.0, 18.0, WALL_H, _mats["wall_lab"], [
		{"z0": 3.0, "z1": 6.8, "y0": 0.0, "y1": 3.0, "type": "door"},
		{"z0": 12.0, "z1": 15.5, "y0": 0.0, "y1": 3.0, "type": "door"},
	])

	# North Wing Rooms South Wall (Z = -12, X = -34..+34): doors to Living, Library, Lab-Storage
	_build_wall_x("Wall_NorthRooms_South", -12.0, -34.0, 34.0, WALL_H, _mats["wall_mansion"], [
		{"x0": -25.0, "x1": -21.0, "y0": 0.0, "y1": 3.0, "type": "door"},
		{"x0": -2.2, "x1": 2.2, "y0": 0.0, "y1": 3.2, "type": "door"},
		{"x0": 21.0, "x1": 25.0, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	# Living Room / Library Wall (X = -12, Z = -34..-12)
	_build_wall_z("Wall_Living_Library", -12.0, -34.0, -12.0, WALL_H, _mats["wall_mansion"], [
		{"z0": -25.0, "z1": -21.5, "y0": 0.0, "y1": 3.0, "type": "door"},
	])
	# Library / Lab-Storage Wall (X = +12, Z = -34..-12)
	_build_wall_z("Wall_Library_Lab", 12.0, -34.0, -12.0, WALL_H, _mats["wall_lab"], [
		{"z0": -25.0, "z1": -21.5, "y0": 0.0, "y1": 3.0, "type": "door"},
	])

	# Open Hinged Mansion Doors at main thresholds
	_place_open_door("Entrance_Door_L", Vector3(-1.75, 0.0, 18.0), 0.0, -78.0)
	_place_open_door("Entrance_Door_R", Vector3(1.75, 0.0, 18.0), 180.0, 78.0)
	_place_open_door("Door_Library", Vector3(-2.1, 0.0, -12.0), 0.0, -82.0)
	_place_open_door("Door_Living", Vector3(-24.9, 0.0, -12.0), 0.0, -75.0)
	_place_open_door("Door_Lab", Vector3(21.1, 0.0, -12.0), 0.0, -80.0)


# --- GRAND HALL STAIRCASE & MEZZANINE BALCONY ---
func _build_grand_staircase() -> void:
	var stairs := _make_group("GrandStaircase", _arch)
	# Mezzanine balcony along north end of Grand Hall (X: -10.8..+10.8, Z: -5.8..-2.2, Y = 3.0m)
	_add_solid_box(stairs, "Balcony_Deck", Vector3(0.0, 2.95, -4.0), Vector3(21.6, 0.25, 3.6), _mats["wood_trim"], true)
	# Balcony railing
	_add_solid_box(stairs, "Balcony_Rail_L", Vector3(-6.4, 3.55, -2.25), Vector3(8.8, 0.95, 0.14), _mats["wood_trim"], true)
	_add_solid_box(stairs, "Balcony_Rail_R", Vector3(6.4, 3.55, -2.25), Vector3(8.8, 0.95, 0.14), _mats["wood_trim"], true)
	# Two supportive pillars under balcony
	for px in [-4.4, 4.4]:
		_add_solid_box(stairs, "Balcony_Pillar", Vector3(px, 1.5, -2.4), Vector3(0.45, 3.0, 0.45), _mats["wood_trim"], true)

	# Central sweeping stair flight rising from Z = +3.8 (Y=0) to Z = -2.2 (Y=3.0)
	var n_steps := 15
	for i in range(n_steps):
		var t := float(i) / float(n_steps)
		var sy := (i + 0.5) * (3.0 / n_steps)
		var sz := 3.8 - i * (6.0 / n_steps)
		_add_solid_box(stairs, "Stair_%d" % i, Vector3(0.0, sy * 0.5, sz), Vector3(4.0, sy, 0.46), _mats["wood_trim"], true)

	# Sloped stair stringer side walls / handrails
	for sx in [-2.05, 2.05]:
		var rail := _add_solid_box(stairs, "StairRail", Vector3(sx, 2.0, 0.8), Vector3(0.18, 0.9, 6.8), _mats["wood_trim"], true)
		rail.rotation_degrees.x = -26.5


# --- START ZONE: OPEN CARGO VAN & LOOT CART ---
func _build_start_zone_van_and_cart() -> void:
	# Park Cargo Van at (-4.8, 0, 26.8) rotated so open rear doors face Mansion Entrance (0, 0, 18)
	var van := _instantiate_glb("res://models/props/cargo_van.glb", "Start_Cargo_Van", _props_root, Vector3(-4.8, 0.0, 26.8), 158.0)
	var vsb := StaticBody3D.new()
	vsb.name = "CargoVan_Col"
	van.add_child(vsb)
	vsb.owner = _root
	# Cab + Side walls + Roof + Cargo floor colliders (keeping rear interior walk-in open!)
	_add_collider_box(vsb, "Cab", Vector3(0.0, 1.30, 1.75), Vector3(2.1, 1.85, 1.95))
	_add_collider_box(vsb, "Floor", Vector3(0.0, 0.45, -0.84), Vector3(2.12, 0.14, 3.40))
	_add_collider_box(vsb, "WallL", Vector3(-1.03, 1.50, -0.84), Vector3(0.10, 1.96, 3.42))
	_add_collider_box(vsb, "WallR", Vector3(1.03, 1.50, -0.84), Vector3(0.10, 1.96, 3.42))
	_add_collider_box(vsb, "Roof", Vector3(0.0, 2.46, -0.84), Vector3(2.14, 0.10, 3.44))

	# Warm spotlight inside van cargo bay + courtyard street lamp
	_add_omni("VanInteriorLight", Vector3(-4.2, 2.1, 25.2), Color(1.0, 0.85, 0.58), 2.5, 9.0)
	_add_omni("CourtyardEntryLight", Vector3(0.0, 4.0, 21.0), Color(1.0, 0.82, 0.55), 3.6, 18.0)

	# Place Loot Cart near Mansion Entrance as a real physics LootCart (RigidBody3D) with hollow basket!
	var cart := LootCart.new()
	cart.name = "Entrance_Loot_Cart"
	cart.position = Vector3(2.6, 0.02, 20.6)
	cart.rotation_degrees = Vector3(0.0, -22.0, 0.0)
	_props_root.add_child(cart)
	cart.owner = _root

	var cart_vis := _instantiate_glb("res://models/player/loot_cart.glb", "CartVisual", cart, Vector3.ZERO, 0.0)
	cart_vis.owner = _root

	# Hollow open-top basket colliders + 4 wheel skids
	_add_collider_box(cart, "Deck", Vector3(0.0, 0.168, 0.0), Vector3(0.556, 0.032, 0.916))
	_add_collider_box(cart, "Rail_L", Vector3(-0.270, 0.430, 0.0), Vector3(0.036, 0.520, 0.920))
	_add_collider_box(cart, "Rail_R", Vector3(0.270, 0.430, 0.0), Vector3(0.036, 0.520, 0.920))
	_add_collider_box(cart, "Rail_F", Vector3(0.0, 0.430, 0.450), Vector3(0.556, 0.520, 0.036))
	_add_collider_box(cart, "Rail_B", Vector3(0.0, 0.430, -0.450), Vector3(0.556, 0.520, 0.036))
	_add_collider_box(cart, "HandleBar", Vector3(0.0, 0.915, -0.565), Vector3(0.54, 0.06, 0.06))
	for wx in [-0.215, 0.215]:
		for wz in [-0.380, 0.380]:
			_add_collider_box(cart, "WheelSkid", Vector3(wx, 0.075, wz), Vector3(0.065, 0.150, 0.095))

	var handle_pt := Marker3D.new()
	handle_pt.name = "HandlePoint"
	handle_pt.position = Vector3(0.0, 0.915, -0.565)
	cart.add_child(handle_pt)
	handle_pt.owner = _root

	var bay := Area3D.new()
	bay.name = "CargoBay"
	bay.collision_layer = 0
	bay.collision_mask = 4
	bay.position = Vector3(0.0, 0.46, 0.0)
	cart.add_child(bay)
	bay.owner = _root
	_add_collider_box(bay, "BayShape", Vector3.ZERO, Vector3(0.50, 0.54, 0.84))


# --- EXTRACTION STATION (X: -21..-11, Z: +6..+18) ---
func _build_extraction_station() -> void:
	var station := ExtractionStation.new()
	station.name = "ExtractionStation"
	_props_root.add_child(station)
	station.owner = _root

	var ext_center := Vector3(-16.2, 0.0, 12.0)
	# Platform (open ramp rotated +90 deg to face +X toward Grand Hall archway!)
	var plat := _instantiate_glb("res://models/props/extraction_platform.glb", "Extraction_Platform", station, ext_center, 90.0)
	var psb := StaticBody3D.new()
	psb.name = "Platform_Col"
	plat.add_child(psb)
	psb.owner = _root
	_add_collider_box(psb, "Deck", Vector3(0.0, 0.08, 0.0), Vector3(4.4, 0.16, 4.4))
	_add_collider_box(psb, "BumperL", Vector3(-2.05, 0.56, 0.0), Vector3(0.26, 0.38, 4.1))
	_add_collider_box(psb, "BumperR", Vector3(2.05, 0.56, 0.0), Vector3(0.26, 0.38, 4.1))
	_add_collider_box(psb, "BumperBack", Vector3(0.0, 0.56, -2.05), Vector3(4.1, 0.38, 0.26))

	# Massive Ceiling Press + Overhead Pipe suspended at Y = 2.55m above platform
	var press := _instantiate_glb("res://models/props/extraction_press.glb", "Extraction_Press", station, ext_center + Vector3(0, 2.55, 0), 90.0)
	var prsb := StaticBody3D.new()
	prsb.name = "Press_Col"
	press.add_child(prsb)
	prsb.owner = _root
	_add_collider_box(prsb, "Ram", Vector3(0.0, 0.16, 0.0), Vector3(3.4, 0.32, 3.4))
	_add_collider_box(prsb, "Housing", Vector3(0.0, 1.85, 0.0), Vector3(3.6, 0.90, 3.6))

	# Side Launch Button Console (next to front-right of platform)
	var btn := _instantiate_glb("res://models/props/extraction_button.glb", "Extraction_Button", station, Vector3(-13.4, 0.0, 14.9), 45.0)
	var bsb := StaticBody3D.new()
	bsb.name = "Button_Col"
	btn.add_child(bsb)
	bsb.owner = _root
	_add_collider_box(bsb, "Stand", Vector3(0.0, 0.60, 0.0), Vector3(0.46, 1.20, 0.46))

	# Large Electronic Dollar Display mounted beside the press facing the Hall & Button
	var disp := _instantiate_glb("res://models/props/extraction_display.glb", "Extraction_Display", station, Vector3(-18.4, 2.20, 8.4), 42.0)
	var dsb := StaticBody3D.new()
	dsb.name = "Display_Col"
	disp.add_child(dsb)
	dsb.owner = _root
	_add_collider_box(dsb, "Sign", Vector3(0.0, 0.48, 0.0), Vector3(2.6, 0.96, 0.25))

	# Atmospheric industrial Extraction lighting
	_add_omni("Extraction_GreenGlow", Vector3(-16.2, 2.2, 12.0), Color(0.45, 1.0, 0.58), 2.8, 12.0)
	_add_omni("Extraction_AmberGlow", Vector3(-13.4, 1.8, 14.9), Color(1.0, 0.62, 0.22), 2.0, 9.0)


# --- FURNITURE WITH HONEST 0.64-0.68m UNDER-CLEARANCE COLLIDERS ---
func _place_furniture_compound(kind: String, fname: String, pos: Vector3, rot_y_deg: float = 0.0) -> Node3D:
	var path := "res://models/furniture/%s.glb" % kind
	var node := _instantiate_glb(path, fname, _furn_root, pos, rot_y_deg)
	var sb := StaticBody3D.new()
	sb.name = fname + "_Col"
	sb.add_to_group("furniture", true)
	node.add_child(sb)
	sb.owner = _root
	if kind in ["dining_table", "side_table", "lab_bench", "mansion_bed", "sofa_on_legs"]:
		node.add_to_group("hiding_spots", true)

	match kind:
		"dining_table":
			# 0.67m clear height underneath! Only 4 leg colliders + top slab collider
			for lx in [-1.48, 1.48]:
				for lz in [-0.46, 0.46]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.335, lz), Vector3(0.11, 0.67, 0.11))
			_add_collider_box(sb, "Top", Vector3(0.0, 0.715, 0.0), Vector3(3.40, 0.09, 1.24))
		"side_table":
			for lx in [-0.52, 0.52]:
				for lz in [-0.28, 0.28]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.33, lz), Vector3(0.07, 0.66, 0.07))
			_add_collider_box(sb, "Top", Vector3(0.0, 0.695, 0.0), Vector3(1.25, 0.06, 0.75))
		"lab_bench":
			for lx in [-1.08, 1.08]:
				for lz in [-0.36, 0.36]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.335, lz), Vector3(0.07, 0.67, 0.07))
			_add_collider_box(sb, "Top", Vector3(0.0, 0.705, 0.0), Vector3(2.40, 0.07, 0.88))
		"wooden_chair":
			for lx in [-0.19, 0.19]:
				for lz in [-0.19, 0.19]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.22, lz), Vector3(0.045, 0.44, 0.045))
			_add_collider_box(sb, "Seat", Vector3(0.0, 0.46, 0.0), Vector3(0.46, 0.06, 0.46))
			_add_collider_box(sb, "Back", Vector3(0.0, 0.72, -0.19), Vector3(0.44, 0.48, 0.05))
		"mansion_bed":
			for lx in [-0.61, 0.61]:
				for lz in [-1.01, 1.01]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.325, lz), Vector3(0.09, 0.65, 0.09))
			_add_collider_box(sb, "FrameMattress", Vector3(0.0, 0.80, 0.0), Vector3(1.30, 0.30, 2.10))
			_add_collider_box(sb, "Headboard", Vector3(0.0, 1.08, -1.02), Vector3(1.34, 0.80, 0.08))
		"sofa_on_legs":
			for lx in [-0.94, 0.94]:
				for lz in [-0.36, 0.36]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.32, lz), Vector3(0.09, 0.64, 0.09))
			_add_collider_box(sb, "SeatBase", Vector3(0.0, 0.76, 0.0), Vector3(2.04, 0.24, 0.86))
			_add_collider_box(sb, "Backrest", Vector3(0.0, 1.02, -0.32), Vector3(2.04, 0.52, 0.22))
		"tall_bookcase":
			for lx in [-0.84, 0.84]:
				for lz in [-0.26, 0.26]:
					_add_collider_box(sb, "Leg", Vector3(lx, 0.33, lz), Vector3(0.09, 0.66, 0.09))
			_add_collider_box(sb, "UpperCase", Vector3(0.0, 1.66, 0.0), Vector3(1.82, 2.00, 0.66))
		"deep_metal_rack":
			for lx in [-0.96, 0.96]:
				for lz in [-0.39, 0.39]:
					_add_collider_box(sb, "Post", Vector3(lx, 1.175, lz), Vector3(0.06, 2.35, 0.06))
			for sy in [0.68, 1.24, 1.80, 2.32]:
				_add_collider_box(sb, "Shelf", Vector3(0.0, sy, 0.0), Vector3(1.96, 0.05, 0.84))
	return node


func _place_loot(kind: String, lname: String, pos: Vector3, rot_y_deg: float = 0.0, col_size: Vector3 = Vector3(0.3, 0.3, 0.3)) -> void:
	var specs := LootItem.get_specs(kind)
	var body := LootItem.new()
	body.name = lname
	body.item_kind = kind
	body.display_name = specs["name"]
	body.base_value = specs["value"]
	body.current_value = specs["value"]
	body.mass = specs["mass"]
	body.fragility = specs["fragility"]
	body.is_fragile_glass = specs["glass"]
	var s: Vector3 = specs["size"] if specs.has("size") else col_size
	body.collider_height = s.y
	body.position = pos + Vector3(0.0, 0.012, 0.0)
	body.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	_loot_root.add_child(body)
	body.owner = _root

	var vis := _instantiate_glb("res://models/loot/%s.glb" % kind, lname + "_Mesh", body, Vector3.ZERO, 0.0)
	vis.owner = _root
	_add_collider_box(body, "Box", Vector3(0.0, s.y * 0.5, 0.0), s)


# --- POPULATE ALL 6 ROOMS WITH FURNITURE, LOOT, AND LIGHTS ---
func _populate_rooms_furniture_loot_lights() -> void:
	# 1. GRAND HALL (X: -11..+11, Z: -6..+18)
	_add_sconce(Vector3(-10.75, 2.5, 5.0), 90.0)
	_add_sconce(Vector3(10.75, 2.5, 10.0), -90.0)
	_add_sconce(Vector3(-10.75, 2.5, 16.5), 90.0)
	_add_sconce(Vector3(10.75, 2.5, -2.0), -90.0)
	_add_omni("GrandHall_ChandelierGlow", Vector3(0.0, 5.0, 8.0), Color(1.0, 0.82, 0.55), 3.4, 22.0)

	_place_furniture_compound("sofa_on_legs", "Hall_Sofa_E", Vector3(8.5, 0.0, 10.0), -90.0)
	_place_furniture_compound("side_table", "Hall_SideTable_W", Vector3(-8.5, 0.0, 5.5), 90.0)
	_add_table_lamp(Vector3(-8.5, 0.725, 5.1))
	_place_loot("painted_vase", "Loot_Hall_Vase", Vector3(-8.5, 0.725, 5.8), 15.0, Vector3(0.20, 0.42, 0.20))
	_place_loot("wooden_piano", "Loot_Hall_Piano", Vector3(8.2, 0.0, 0.2), -90.0, Vector3(1.45, 1.22, 0.62))

	# 2. LIBRARY (X: -12..+12, Z: -34..-12)
	_add_sconce(Vector3(-11.75, 2.3, -18.0), 90.0)
	_add_sconce(Vector3(11.75, 2.3, -18.0), -90.0)
	_add_sconce(Vector3(0.0, 2.4, -33.75), 0.0)
	for bx in [-8.5, -4.5, 4.5, 8.5]:
		_place_furniture_compound("tall_bookcase", "Lib_Bookcase_N", Vector3(bx, 0.0, -32.2), 0.0)
	for bz in [-26.5, -20.0]:
		_place_furniture_compound("tall_bookcase", "Lib_Bookcase_MidW", Vector3(-7.0, 0.0, bz), 90.0)
		_place_furniture_compound("tall_bookcase", "Lib_Bookcase_MidE", Vector3(7.0, 0.0, bz), -90.0)

	_place_furniture_compound("side_table", "Lib_Table_Center", Vector3(0.0, 0.0, -23.0), 0.0)
	_place_furniture_compound("wooden_chair", "Lib_Chair_1", Vector3(0.0, 0.0, -21.9), 180.0)
	_place_furniture_compound("wooden_chair", "Lib_Chair_2", Vector3(0.0, 0.0, -24.1), 0.0)
	_add_table_lamp(Vector3(-0.4, 0.725, -23.0))
	_place_loot("golden_crown", "Loot_Lib_Crown", Vector3(0.25, 0.725, -23.0), 20.0, Vector3(0.25, 0.15, 0.25))
	_place_loot("table_clock", "Loot_Lib_Clock", Vector3(-4.5, 1.18, -32.1), 0.0, Vector3(0.28, 0.32, 0.15))
	_place_loot("porcelain_cup", "Loot_Lib_Cup", Vector3(4.5, 1.18, -32.1), -20.0, Vector3(0.18, 0.15, 0.18))
	_place_loot("gramophone", "Loot_Lib_Gramophone", Vector3(-7.0, 1.18, -26.5), 90.0, Vector3(0.36, 0.58, 0.40))

	# 3. DINING ROOM (X: -34..-11, Z: -6..+6) + WEST CORRIDOR (X: -34..-21, Z: +6..+18)
	_add_sconce(Vector3(-33.75, 2.3, -3.5), 90.0)
	_add_sconce(Vector3(-33.75, 2.3, 3.5), 90.0)
	_add_sconce(Vector3(-22.0, 2.3, -5.75), 0.0)
	_add_sconce(Vector3(-28.0, 2.3, 17.75), 180.0)

	_place_furniture_compound("dining_table", "Dining_MainTable_W", Vector3(-26.5, 0.0, 0.0), 0.0)
	_place_furniture_compound("dining_table", "Dining_MainTable_E", Vector3(-19.5, 0.0, 0.0), 0.0)
	for cx in [-27.6, -26.5, -25.4, -20.6, -19.5, -18.4]:
		_place_furniture_compound("wooden_chair", "Dining_Chair_N", Vector3(cx, 0.0, -0.85), 0.0)
		_place_furniture_compound("wooden_chair", "Dining_Chair_S", Vector3(cx, 0.0, 0.85), 180.0)

	_add_table_lamp(Vector3(-27.6, 0.755, 0.0))
	_place_loot("painted_vase", "Loot_Dining_Vase", Vector3(-26.2, 0.755, 0.0), 0.0, Vector3(0.20, 0.42, 0.20))
	_place_loot("porcelain_cup", "Loot_Dining_Cup1", Vector3(-25.3, 0.755, 0.25), 40.0, Vector3(0.18, 0.15, 0.18))
	_place_loot("porcelain_cup", "Loot_Dining_Cup2", Vector3(-19.2, 0.755, -0.2), -25.0, Vector3(0.18, 0.15, 0.18))
	_place_loot("table_clock", "Loot_Dining_Clock", Vector3(-18.5, 0.755, 0.15), -35.0, Vector3(0.28, 0.32, 0.15))

	# West Corridor shelf + loot
	_place_furniture_compound("side_table", "WestCorr_Table", Vector3(-31.8, 0.0, 12.0), 90.0)
	_place_loot("retro_radio", "Loot_WestCorr_Radio", Vector3(-31.8, 0.725, 12.0), 90.0, Vector3(0.36, 0.24, 0.16))

	# 4. LIVING ROOM / PARLOR + BED ALCOVE (X: -34..-12, Z: -34..-12)
	_add_sconce(Vector3(-33.75, 2.3, -18.0), 90.0)
	_add_sconce(Vector3(-12.25, 2.3, -30.0), -90.0)
	_add_sconce(Vector3(-22.0, 2.3, -33.75), 0.0)

	_place_furniture_compound("sofa_on_legs", "Living_Sofa_1", Vector3(-22.0, 0.0, -23.0), 0.0)
	_place_furniture_compound("sofa_on_legs", "Living_Sofa_2", Vector3(-18.8, 0.0, -26.0), -90.0)
	_place_furniture_compound("side_table", "Living_CoffeeTable", Vector3(-22.0, 0.0, -26.0), 0.0)
	_add_table_lamp(Vector3(-22.3, 0.725, -26.0))
	_place_loot("crt_tv", "Loot_Living_TV", Vector3(-22.0, 0.0, -32.2), 0.0, Vector3(0.52, 0.50, 0.42))
	_place_loot("wooden_piano", "Loot_Living_Piano", Vector3(-15.0, 0.0, -32.4), 0.0, Vector3(1.45, 1.22, 0.62))
	_place_loot("golden_crown", "Loot_Living_Crown", Vector3(-21.7, 0.725, -26.0), -15.0, Vector3(0.25, 0.15, 0.25))
	_place_loot("gramophone", "Loot_Living_Gramophone", Vector3(-14.0, 0.0, -15.0), -45.0, Vector3(0.36, 0.58, 0.40))

	# Two Mansion Beds on tall 65cm legs in Living/Guest corner!
	_place_furniture_compound("mansion_bed", "Living_Bed_1", Vector3(-31.2, 0.0, -30.8), 0.0)
	_place_furniture_compound("mansion_bed", "Living_Bed_2", Vector3(-28.4, 0.0, -30.8), 0.0)
	_place_furniture_compound("side_table", "Living_Bedside", Vector3(-29.8, 0.0, -32.6), 0.0)
	_add_table_lamp(Vector3(-29.8, 0.725, -32.6))

	# 5. KITCHEN (X: +16..+34, Z: -6..+18) + EAST CORRIDOR (X: +11..+16, Z: -6..+18)
	_add_sconce(Vector3(16.25, 2.3, 0.0), 90.0)
	_add_sconce(Vector3(33.75, 2.3, 12.0), -90.0)
	_add_sconce(Vector3(25.0, 2.3, 17.75), 180.0)

	_place_furniture_compound("dining_table", "Kitchen_PrepTable", Vector3(25.0, 0.0, 5.5), 90.0)
	_place_furniture_compound("side_table", "Kitchen_Counter_N", Vector3(29.0, 0.0, -2.5), 0.0)
	_place_furniture_compound("deep_metal_rack", "Kitchen_PantryRack_1", Vector3(31.8, 0.0, 2.0), -90.0)
	_place_furniture_compound("deep_metal_rack", "Kitchen_PantryRack_2", Vector3(31.8, 0.0, 8.0), -90.0)
	_place_furniture_compound("wooden_chair", "Kitchen_Chair_1", Vector3(23.8, 0.0, 5.5), 90.0)
	_place_furniture_compound("wooden_chair", "Kitchen_Chair_2", Vector3(26.2, 0.0, 5.5), -90.0)

	_add_table_lamp(Vector3(29.0, 0.725, -2.5))
	_place_loot("porcelain_cup", "Loot_Kitchen_Cup", Vector3(25.0, 0.755, 4.8), 10.0, Vector3(0.18, 0.15, 0.18))
	_place_loot("retro_radio", "Loot_Kitchen_Radio", Vector3(25.0, 0.755, 6.1), -60.0, Vector3(0.36, 0.24, 0.16))
	_place_loot("painted_vase", "Loot_Kitchen_Vase", Vector3(31.8, 1.26, 2.0), 0.0, Vector3(0.20, 0.42, 0.20))
	_place_loot("table_clock", "Loot_Kitchen_Clock", Vector3(31.8, 1.26, 8.0), -90.0, Vector3(0.28, 0.32, 0.15))

	# 6. OLD LAB-STORAGE (X: +12..+34, Z: -34..-12)
	_add_sconce(Vector3(12.25, 2.3, -18.0), 90.0, Color(0.65, 0.96, 0.85), 2.8, 14.0)
	_add_sconce(Vector3(33.75, 2.3, -28.0), -90.0, Color(0.65, 0.96, 0.85), 2.8, 14.0)
	_add_sconce(Vector3(23.0, 2.3, -33.75), 0.0, Color(1.0, 0.78, 0.48), 2.6, 14.0)

	_place_furniture_compound("lab_bench", "Lab_Bench_1", Vector3(20.0, 0.0, -23.0), 0.0)
	_place_furniture_compound("lab_bench", "Lab_Bench_2", Vector3(20.0, 0.0, -28.5), 0.0)
	_place_furniture_compound("deep_metal_rack", "Lab_Rack_N1", Vector3(17.5, 0.0, -32.2), 0.0)
	_place_furniture_compound("deep_metal_rack", "Lab_Rack_N2", Vector3(28.5, 0.0, -32.2), 0.0)
	_place_furniture_compound("deep_metal_rack", "Lab_Rack_E1", Vector3(32.0, 0.0, -22.0), -90.0)
	_place_furniture_compound("mansion_bed", "Lab_QuarantineBed", Vector3(30.2, 0.0, -15.5), -90.0)

	_add_table_lamp(Vector3(19.2, 0.74, -23.0), Color(0.55, 0.95, 1.0), 2.4, 11.0)
	_place_loot("crt_tv", "Loot_Lab_TV", Vector3(20.2, 0.74, -23.0), -15.0, Vector3(0.52, 0.50, 0.42))
	_place_loot("gramophone", "Loot_Lab_Gramophone", Vector3(20.0, 0.74, -28.5), 25.0, Vector3(0.36, 0.58, 0.40))
	_place_loot("golden_crown", "Loot_Lab_Crown", Vector3(28.5, 1.26, -32.2), 0.0, Vector3(0.25, 0.15, 0.25))
	_place_loot("painted_vase", "Loot_Lab_Vase", Vector3(17.5, 1.26, -32.2), 0.0, Vector3(0.20, 0.42, 0.20))

	# North Corridor lights
	_add_sconce(Vector3(-16.0, 2.3, -11.75), 0.0)
	_add_sconce(Vector3(0.0, 2.3, -6.25), 180.0)
	_add_sconce(Vector3(16.0, 2.3, -11.75), 0.0)


func _place_monster(mname: String, mtype: MonsterBase.MonsterType, pos: Vector3, rot_y_deg: float, disguised: bool = false) -> MonsterBase:
	var m := MonsterBase.new()
	m.name = mname
	m.monster_type = mtype
	m.start_disguised = disguised
	m.position = pos
	m.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	_monsters_root.add_child(m)
	m.owner = _root
	return m


func _spawn_initial_monsters() -> void:
	# 1. Blind Huntsman patrolling Dining / West Wing
	_place_monster("Monster_BlindHuntsman", MonsterBase.MonsterType.BLIND_HUNTER, Vector3(-23.0, 0.05, -3.2), 180.0)
	# 2. Robe Shadow patrolling North Corridor / Living / Library loop
	_place_monster("Monster_RobeShadow", MonsterBase.MonsterType.ROBE_SHADOW, Vector3(-17.0, 0.05, -15.5), 0.0)
	# 3. Floating Head drifting around Grand Hall / East Wing
	_place_monster("Monster_FloatingHead", MonsterBase.MonsterType.FLOATING_HEAD, Vector3(0.5, 0.05, 1.5), 0.0)
	# 4. Disguised Clockwork Trap Ducks sitting on shelves among $2500 valuables
	_place_monster("Monster_TrapDuck_Library", MonsterBase.MonsterType.TRAP_DUCK, Vector3(-8.5, 0.72, -32.02), 180.0, true)
	_place_monster("Monster_TrapDuck_Kitchen", MonsterBase.MonsterType.TRAP_DUCK, Vector3(31.8, 1.27, 2.65), 75.0, true)


# --- FIRST-PERSON PLAYER AT START ZONE ---
func _add_player() -> void:
	var player := RepoPlayer.new()
	player.name = "RepoPlayer"
	player.position = Vector3(-1.4, 0.05, 23.6)
	# Face toward the mansion entrance & cart (-Z / slightly +X)
	player.rotation_degrees = Vector3(0.0, -25.0, 0.0)
	_root.add_child(player)
	player.owner = _root


# --- FREE-FLYING CAMERA (Toggle with C or --tour) ---
func _add_free_camera() -> void:
	var cam := Camera3D.new()
	cam.name = "FreeCamera"
	cam.position = Vector3(5.5, 2.8, 30.5)
	cam.look_at_from_position(Vector3(5.5, 2.8, 30.5), Vector3(-2.0, 1.2, 22.0), Vector3.UP)
	cam.current = false
	cam.far = 250.0
	cam.set_script(ResourceLoader.load("res://scripts/gd/free_camera.gd"))
	_root.add_child(cam)
	cam.owner = _root
