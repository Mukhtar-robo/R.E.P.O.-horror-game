extends Camera3D

@export var move_speed: float = 7.0
@export var fast_multiplier: float = 2.4
@export var slow_multiplier: float = 0.35
@export var mouse_sensitivity: float = 0.0025

var _yaw: float = 0.0
var _pitch: float = 0.0
var _mouse_captured: bool = false


func _ready() -> void:
	_sync_angles_from_rotation()
	var args := OS.get_cmdline_user_args()
	if "--tour" in args or "--tour" in OS.get_cmdline_args():
		current = true
		call_deferred("_run_screenshot_tour")


func _sync_angles_from_rotation() -> void:
	var euler := rotation
	_yaw = euler.y
	_pitch = euler.x


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
		_mouse_captured = event.pressed
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _mouse_captured else Input.MOUSE_MODE_VISIBLE
	elif event is InputEventKey and event.pressed and event.keycode == KEY_TAB:
		_mouse_captured = not _mouse_captured
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _mouse_captured else Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseMotion and _mouse_captured:
		_yaw -= event.relative.x * mouse_sensitivity
		_pitch = clamp(_pitch - event.relative.y * mouse_sensitivity, deg_to_rad(-88.0), deg_to_rad(88.0))
		rotation = Vector3(_pitch, _yaw, 0.0)


func _process(delta: float) -> void:
	var input_dir := Vector3.ZERO
	if Input.is_key_pressed(KEY_W):
		input_dir -= global_transform.basis.z
	if Input.is_key_pressed(KEY_S):
		input_dir += global_transform.basis.z
	if Input.is_key_pressed(KEY_A):
		input_dir -= global_transform.basis.x
	if Input.is_key_pressed(KEY_D):
		input_dir += global_transform.basis.x
	if Input.is_key_pressed(KEY_E) or Input.is_key_pressed(KEY_SPACE):
		input_dir += Vector3.UP
	if Input.is_key_pressed(KEY_Q) or Input.is_key_pressed(KEY_CTRL):
		input_dir += Vector3.DOWN

	if input_dir.length_squared() > 0.0001:
		var spd := move_speed
		if Input.is_key_pressed(KEY_SHIFT):
			spd *= fast_multiplier
		elif Input.is_key_pressed(KEY_ALT):
			spd *= slow_multiplier
		global_position += input_dir.normalized() * spd * delta


func _run_screenshot_tour() -> void:
	var out_dir := ProjectSettings.globalize_path("res://checks/step-2")
	DirAccess.make_dir_recursive_absolute(out_dir)

	var shots := [
		["01_start_courtyard_van.png", Vector3(6.5, 3.2, 31.5), Vector3(-2.0, 1.4, 23.0)],
		["02_extraction_station.png", Vector3(-11.2, 2.5, 14.5), Vector3(-16.8, 1.6, 11.8)],
		["03_grand_hall_stairs.png", Vector3(0.0, 3.2, 16.0), Vector3(0.0, 2.0, -3.5)],
		["04_library_bookcases.png", Vector3(0.0, 2.4, -13.5), Vector3(0.0, 1.5, -26.0)],
		["05_dining_room.png", Vector3(-16.5, 2.4, 4.5), Vector3(-27.0, 1.0, 0.0)],
		["06_living_room_beds.png", Vector3(-14.0, 2.5, -14.5), Vector3(-26.5, 1.1, -26.5)],
		["07_kitchen.png", Vector3(17.5, 2.4, 15.5), Vector3(26.5, 1.1, 3.0)],
		["08_lab_storage.png", Vector3(14.0, 2.5, -14.5), Vector3(26.5, 1.2, -26.0)],
		["09_under_furniture_clearance.png", Vector3(-20.5, 0.34, 2.2), Vector3(-25.5, 0.36, 0.0)],
		["10_overview_cutaway_top.png", Vector3(0.0, 52.0, 28.0), Vector3(0.0, 0.0, -6.0)],
	]

	var ceil_node := get_tree().current_scene.get_node_or_null("Architecture/Ceilings")
	for shot in shots:
		var fname: String = shot[0]
		var pos: Vector3 = shot[1]
		var tgt: Vector3 = shot[2]
		if ceil_node:
			ceil_node.visible = (fname != "10_overview_cutaway_top.png")
		look_at_from_position(pos, tgt, Vector3.UP)
		for _i in range(4):
			await get_tree().process_frame
		var img := get_viewport().get_texture().get_image()
		var save_path := out_dir.path_join(fname)
		var err := img.save_png(save_path)
		print("Tour shot ", fname, " err=", err)

	if ceil_node:
		ceil_node.visible = true
	get_tree().quit()
