class_name RepoPlayer
extends CharacterBody3D

const STAND_HEIGHT := 1.18
const STAND_RADIUS := 0.25
const STAND_EYE_Y := 1.02

const CROUCH_HEIGHT := 0.48
const CROUCH_RADIUS := 0.19
const CROUCH_EYE_Y := 0.36

const WALK_SPEED := 4.8
const SPRINT_SPEED := 7.6
const CROUCH_SPEED := 3.2
const JUMP_SPEED := 5.0
const BEAM_MAX_RANGE := 4.0
const MAX_LIFT_FORCE := 355.0

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")

var _col_shape: CollisionShape3D
var _capsule: CapsuleShape3D
var _head: Node3D
var _cam: Camera3D
var _flashlight: SpotLight3D
var _grabber_root: Node3D
var _muzzle: Marker3D
var _muzzle_light: OmniLight3D
var _beam_mesh_inst: MeshInstance3D
var _beam_imm: ImmediateMesh

var _beam_audio: AudioStreamPlayer
var _sfx_audio: AudioStreamPlayer

# Movement & Hide state
var _yaw: float = 0.0
var _pitch: float = 0.0
var _mouse_captured: bool = false
var _stamina: float = 100.0
var _stamina_regen_delay: float = 0.0
var _cur_height: float = STAND_HEIGHT
var _cur_eye_y: float = STAND_EYE_Y
var _tumble_timer: float = 0.0
var _tumble_cooldown: float = 0.0
var _tumble_dir: Vector3 = Vector3.ZERO
var _bob_phase: float = 0.0
var _flashlight_on: bool = true

# Gravity Beam state
var _grabbed_body: RigidBody3D = null
var _grab_local_offset: Vector3 = Vector3.ZERO
var _grab_distance: float = 2.4
var _grab_target_basis: Basis = Basis.IDENTITY
var _hovered_node: Node = null
var _beam_time: float = 0.0
var _total_extracted_cash: int = 0

var max_hp: int = 100
var hp: int = 100
var _spawn_pos: Vector3 = Vector3.ZERO
var _hurt_flash: float = 0.0
var _was_on_floor: bool = true
var _sprint_noise_cd: float = 0.0
var _beam_noise_cd: float = 0.0

# HUD references
var _hud_layer: CanvasLayer
var _crosshair: ColorRect
var _hurt_overlay: ColorRect
var _price_panel: PanelContainer
var _price_title: Label
var _price_dollars: Label
var _price_meta: Label
var _hp_label: Label
var _hp_bar: ProgressBar
var _noise_label: Label
var _noise_bar: ProgressBar
var _stamina_bar: ProgressBar
var _status_label: Label
var _extracted_label: Label
var _free_cam_ref: Camera3D = null


func _ready() -> void:
	add_to_group("player")
	collision_layer = 2
	collision_mask = 1 | 4 | 8

	_col_shape = CollisionShape3D.new()
	_col_shape.name = "BodyCollision"
	_capsule = CapsuleShape3D.new()
	_capsule.height = STAND_HEIGHT
	_capsule.radius = STAND_RADIUS
	_col_shape.shape = _capsule
	_col_shape.position = Vector3(0.0, STAND_HEIGHT * 0.5, 0.0)
	add_child(_col_shape)

	_head = Node3D.new()
	_head.name = "Head"
	_head.position = Vector3(0.0, STAND_EYE_Y, 0.0)
	add_child(_head)

	_cam = Camera3D.new()
	_cam.name = "PlayerCamera"
	_cam.current = true
	_cam.fov = 74.0
	_cam.near = 0.04
	_cam.far = 220.0
	_head.add_child(_cam)

	_setup_flashlight()
	_setup_grabber_viewmodel()
	_setup_beam_visual()
	_setup_audio()
	_setup_hud()

	_spawn_pos = global_position
	_yaw = rotation.y
	rotation.y = 0.0
	_head.rotation.y = _yaw

	var args := OS.get_cmdline_args() + OS.get_cmdline_user_args()
	if "--tour" in args:
		_cam.current = false
		_hud_layer.visible = false
		_grabber_root.visible = false
	elif "--verify-step3" in args:
		_hud_layer.visible = true
		call_deferred("_run_step3_verification")
	elif "--verify-step4" in args:
		_hud_layer.visible = true
		call_deferred("_run_step4_verification")
	else:
		if DisplayServer.get_name() != "headless":
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			_mouse_captured = true

	call_deferred("_connect_station_signal")


func _connect_station_signal() -> void:
	_free_cam_ref = get_tree().current_scene.get_node_or_null("FreeCamera") as Camera3D
	for st in get_tree().get_nodes_in_group("extraction_station"):
		if st is ExtractionStation:
			st.extracted.connect(func(_amt: int, tot: int):
				_total_extracted_cash = tot
			)


func _setup_flashlight() -> void:
	_flashlight = SpotLight3D.new()
	_flashlight.name = "Flashlight"
	_flashlight.position = Vector3(-0.14, -0.05, -0.15)
	_flashlight.light_color = Color(1.0, 0.94, 0.84)
	_flashlight.light_energy = 3.4
	_flashlight.spot_range = 24.0
	_flashlight.spot_angle = 40.0
	_flashlight.spot_attenuation = 1.2
	_flashlight.shadow_enabled = true
	_flashlight.visible = _flashlight_on
	_cam.add_child(_flashlight)


func _setup_grabber_viewmodel() -> void:
	_grabber_root = Node3D.new()
	_grabber_root.name = "GrabberViewmodel"
	_grabber_root.position = Vector3(0.28, -0.27, -0.45)
	_grabber_root.rotation_degrees = Vector3(4.0, 6.0, 0.0)
	_cam.add_child(_grabber_root)

	var scene := ResourceLoader.load("res://models/player/grabber_device.glb") as PackedScene
	if scene:
		var inst := scene.instantiate() as Node3D
		inst.name = "GrabberMesh"
		inst.rotation_degrees = Vector3(0.0, 180.0, 0.0)
		inst.scale = Vector3(0.85, 0.85, 0.85)
		_grabber_root.add_child(inst)

	_muzzle = Marker3D.new()
	_muzzle.name = "BeamMuzzle"
	_muzzle.position = Vector3(0.0, 0.148, -0.20)
	_grabber_root.add_child(_muzzle)

	_muzzle_light = OmniLight3D.new()
	_muzzle_light.light_color = Color(0.20, 0.92, 1.0)
	_muzzle_light.light_energy = 0.0
	_muzzle_light.omni_range = 3.2
	_muzzle.add_child(_muzzle_light)


func _setup_beam_visual() -> void:
	_beam_imm = ImmediateMesh.new()
	_beam_mesh_inst = MeshInstance3D.new()
	_beam_mesh_inst.name = "GravityBeamVisual"
	_beam_mesh_inst.mesh = _beam_imm
	_beam_mesh_inst.top_level = true
	_beam_mesh_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.32, 0.95, 1.0, 0.88)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_beam_mesh_inst.material_override = mat
	add_child(_beam_mesh_inst)


func _setup_audio() -> void:
	_beam_audio = AudioStreamPlayer.new()
	_beam_audio.stream = SoundFX.get_stream("beam_loop")
	_beam_audio.volume_db = -14.0
	add_child(_beam_audio)

	_sfx_audio = AudioStreamPlayer.new()
	_sfx_audio.volume_db = -6.0
	add_child(_sfx_audio)


func _setup_hud() -> void:
	_hud_layer = CanvasLayer.new()
	_hud_layer.name = "PlayerHUD"
	add_child(_hud_layer)

	var root_ctrl := Control.new()
	root_ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)
	root_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hud_layer.add_child(root_ctrl)

	# Center reticle
	_crosshair = ColorRect.new()
	_crosshair.size = Vector2(8, 8)
	_crosshair.set_anchors_preset(Control.PRESET_CENTER)
	_crosshair.offset_left = -4
	_crosshair.offset_top = -4
	_crosshair.offset_right = 4
	_crosshair.offset_bottom = 4
	_crosshair.color = Color(1, 1, 1, 0.78)
	_crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root_ctrl.add_child(_crosshair)

	# Price tag card near center-bottom
	_price_panel = PanelContainer.new()
	_price_panel.set_anchors_preset(Control.PRESET_CENTER)
	_price_panel.offset_left = -150
	_price_panel.offset_right = 150
	_price_panel.offset_top = 34
	_price_panel.offset_bottom = 124
	_price_panel.visible = false
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.07, 0.10, 0.84)
	sb.border_color = Color(0.22, 0.85, 0.96, 0.90)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(8)
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	_price_panel.add_theme_stylebox_override("panel", sb)
	root_ctrl.add_child(_price_panel)

	var pvbox := VBoxContainer.new()
	_price_panel.add_child(pvbox)

	_price_title = Label.new()
	_price_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_price_title.add_theme_font_size_override("font_size", 18)
	_price_title.add_theme_color_override("font_color", Color(0.92, 0.95, 1.0))
	pvbox.add_child(_price_title)

	_price_dollars = Label.new()
	_price_dollars.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_price_dollars.add_theme_font_size_override("font_size", 28)
	_price_dollars.add_theme_color_override("font_color", Color(0.25, 1.0, 0.45))
	pvbox.add_child(_price_dollars)

	_price_meta = Label.new()
	_price_meta.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_price_meta.add_theme_font_size_override("font_size", 14)
	_price_meta.add_theme_color_override("font_color", Color(0.70, 0.78, 0.85))
	pvbox.add_child(_price_meta)

	# Fullscreen damage vignette flash
	_hurt_overlay = ColorRect.new()
	_hurt_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_hurt_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hurt_overlay.color = Color(0.88, 0.08, 0.08, 0.0)
	root_ctrl.add_child(_hurt_overlay)

	# Bottom-left status, HP, noise & stamina panel
	var bl := PanelContainer.new()
	bl.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	bl.offset_left = 22
	bl.offset_right = 336
	bl.offset_top = -224
	bl.offset_bottom = -20
	var bl_sb := StyleBoxFlat.new()
	bl_sb.bg_color = Color(0.05, 0.06, 0.09, 0.78)
	bl_sb.set_corner_radius_all(8)
	bl_sb.content_margin_left = 12
	bl_sb.content_margin_right = 12
	bl_sb.content_margin_top = 10
	bl_sb.content_margin_bottom = 10
	bl.add_theme_stylebox_override("panel", bl_sb)
	root_ctrl.add_child(bl)

	var blv := VBoxContainer.new()
	blv.add_theme_constant_override("separation", 5)
	bl.add_child(blv)

	_extracted_label = Label.new()
	_extracted_label.text = "СДАНО: $ 0"
	_extracted_label.add_theme_font_size_override("font_size", 20)
	_extracted_label.add_theme_color_override("font_color", Color(0.32, 1.0, 0.48))
	blv.add_child(_extracted_label)

	_hp_label = Label.new()
	_hp_label.text = "ЗДОРОВЬЕ: 100 / 100"
	_hp_label.add_theme_font_size_override("font_size", 14)
	_hp_label.add_theme_color_override("font_color", Color(1.0, 0.45, 0.45))
	blv.add_child(_hp_label)

	_hp_bar = ProgressBar.new()
	_hp_bar.min_value = 0.0
	_hp_bar.max_value = 100.0
	_hp_bar.value = 100.0
	_hp_bar.show_percentage = false
	_hp_bar.custom_minimum_size = Vector2(280, 13)
	var hp_fill := StyleBoxFlat.new()
	hp_fill.bg_color = Color(0.86, 0.18, 0.22)
	hp_fill.set_corner_radius_all(4)
	_hp_bar.add_theme_stylebox_override("fill", hp_fill)
	blv.add_child(_hp_bar)

	_noise_label = Label.new()
	_noise_label.text = "ШУМ: ТИХО"
	_noise_label.add_theme_font_size_override("font_size", 14)
	_noise_label.add_theme_color_override("font_color", Color(0.45, 0.85, 0.95))
	blv.add_child(_noise_label)

	_noise_bar = ProgressBar.new()
	_noise_bar.min_value = 0.0
	_noise_bar.max_value = 100.0
	_noise_bar.value = 0.0
	_noise_bar.show_percentage = false
	_noise_bar.custom_minimum_size = Vector2(280, 12)
	var n_fill := StyleBoxFlat.new()
	n_fill.bg_color = Color(0.28, 0.84, 0.98)
	n_fill.set_corner_radius_all(4)
	_noise_bar.add_theme_stylebox_override("fill", n_fill)
	blv.add_child(_noise_bar)

	_status_label = Label.new()
	_status_label.text = "РОСТ: 1.2 м | ФОНАРИК [F]: ВКЛ"
	_status_label.add_theme_font_size_override("font_size", 13)
	_status_label.add_theme_color_override("font_color", Color(0.84, 0.90, 0.96))
	blv.add_child(_status_label)

	_stamina_bar = ProgressBar.new()
	_stamina_bar.min_value = 0.0
	_stamina_bar.max_value = 100.0
	_stamina_bar.value = 100.0
	_stamina_bar.show_percentage = false
	_stamina_bar.custom_minimum_size = Vector2(280, 12)
	blv.add_child(_stamina_bar)

	# Top-right compact controls hint
	var tr := PanelContainer.new()
	tr.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	tr.offset_left = -450
	tr.offset_right = -18
	tr.offset_top = 16
	tr.offset_bottom = 178
	tr.add_theme_stylebox_override("panel", bl_sb)
	root_ctrl.add_child(tr)

	var hint := Label.new()
	hint.text = "WASD — движение | Shift — бег | Пробел — прыжок\nCtrl (зажать) — сжатие (0.5 м) | Q — кувырок\nЛКМ — грави-луч | Колёсико — ближе/дальше | R — вращать\nF — фонарик | E — кнопка / радио | 1-4 — тест монстров\nC — свободная камера | Tab/Esc — курсор"
	hint.add_theme_font_size_override("font_size", 13)
	hint.add_theme_color_override("font_color", Color(0.82, 0.86, 0.92))
	tr.add_child(hint)


func _unhandled_input(event: InputEvent) -> void:
	if not _cam.current:
		if event is InputEventKey and event.pressed and event.keycode == KEY_C:
			_toggle_free_camera()
		return

	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if not _mouse_captured and DisplayServer.get_name() != "headless":
				_mouse_captured = true
				Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
				return
			if event.pressed:
				_try_grab_or_interact()
			else:
				_release_grab()
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:
			_grab_distance = clampf(_grab_distance + 0.28, 1.0, BEAM_MAX_RANGE)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:
			_grab_distance = clampf(_grab_distance - 0.28, 1.0, BEAM_MAX_RANGE)

	elif event is InputEventMouseMotion and _mouse_captured:
		_yaw -= event.relative.x * 0.0024
		_pitch = clampf(_pitch - event.relative.y * 0.0024, deg_to_rad(-86.0), deg_to_rad(86.0))
		_head.rotation.y = _yaw
		_cam.rotation.x = _pitch

	elif event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_ESCAPE or event.keycode == KEY_TAB:
			_mouse_captured = not _mouse_captured
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if _mouse_captured else Input.MOUSE_MODE_VISIBLE
		elif event.keycode == KEY_F:
			_flashlight_on = not _flashlight_on
			_flashlight.visible = _flashlight_on
			_play_sfx("flashlight")
		elif event.keycode == KEY_Q:
			_try_tumble()
		elif event.keycode == KEY_E:
			_try_press_button_near_aim()
		elif event.keycode == KEY_C:
			_toggle_free_camera()
		elif event.keycode == KEY_1:
			_spawn_test_monster(1)
		elif event.keycode == KEY_2:
			_spawn_test_monster(2)
		elif event.keycode == KEY_3:
			_spawn_test_monster(3)
		elif event.keycode == KEY_4:
			_spawn_test_monster(4)


func _toggle_free_camera() -> void:
	if _free_cam_ref == null:
		return
	var use_free := _cam.current
	_cam.current = not use_free
	_free_cam_ref.current = use_free
	_hud_layer.visible = not use_free
	_grabber_root.visible = not use_free
	if use_free:
		_free_cam_ref.global_transform = _cam.global_transform


func _play_sfx(key: String) -> void:
	_sfx_audio.stream = SoundFX.get_stream(key)
	_sfx_audio.play()


func _try_tumble() -> void:
	if _tumble_timer > 0.0 or _tumble_cooldown > 0.0 or _stamina < 12.0:
		return
	_stamina = maxf(0.0, _stamina - 15.0)
	_stamina_regen_delay = 0.7
	_tumble_timer = 0.45
	_tumble_cooldown = 0.95
	var fwd := -_head.global_transform.basis.z
	fwd.y = 0.0
	if fwd.length_squared() < 0.001:
		fwd = Vector3.FORWARD
	_tumble_dir = fwd.normalized()
	velocity.x = _tumble_dir.x * 8.2
	velocity.z = _tumble_dir.z * 8.2
	if is_on_floor():
		velocity.y = 2.1
	_play_sfx("tumble")
	NoiseSystem.emit_noise(global_position, 11.0, 0.55, "tumble", true)


func _can_stand_up() -> bool:
	var space := get_world_3d().direct_space_state
	if space == null:
		return true
	var params := PhysicsShapeQueryParameters3D.new()
	var sph := SphereShape3D.new()
	sph.radius = STAND_RADIUS * 0.86
	params.shape = sph
	params.collision_mask = 1 | 8
	params.exclude = [get_rid()]
	params.transform = Transform3D(Basis.IDENTITY, global_position + Vector3(0.0, STAND_HEIGHT - STAND_RADIUS, 0.0))
	return space.intersect_shape(params, 1).is_empty()


func _physics_process(delta: float) -> void:
	if not _cam.current:
		return

	_beam_time += delta
	if _tumble_cooldown > 0.0:
		_tumble_cooldown -= delta

	# 1. Shrink / Crouch & Tumble height interpolation
	var want_crouch := Input.is_key_pressed(KEY_CTRL) or (_tumble_timer > 0.0)
	var target_h := CROUCH_HEIGHT if want_crouch else STAND_HEIGHT
	var target_r := CROUCH_RADIUS if want_crouch else STAND_RADIUS
	var target_eye := CROUCH_EYE_Y if want_crouch else STAND_EYE_Y
	if not want_crouch and _cur_height < STAND_HEIGHT - 0.05 and not _can_stand_up():
		target_h = CROUCH_HEIGHT
		target_r = CROUCH_RADIUS
		target_eye = CROUCH_EYE_Y

	_cur_height = lerpf(_cur_height, target_h, clampf(delta * 13.0, 0.0, 1.0))
	_cur_eye_y = lerpf(_cur_eye_y, target_eye, clampf(delta * 13.0, 0.0, 1.0))
	_capsule.height = _cur_height
	_capsule.radius = lerpf(_capsule.radius, target_r, clampf(delta * 13.0, 0.0, 1.0))
	_col_shape.position.y = _cur_height * 0.5
	_head.position.y = _cur_eye_y

	# Tumble camera roll/pitch dive tilt
	if _tumble_timer > 0.0:
		_tumble_timer -= delta
		var u := 1.0 - clampf(_tumble_timer / 0.45, 0.0, 1.0)
		_cam.rotation.z = sin(u * PI) * 0.24
		_cam.rotation.x = _pitch - sin(u * PI) * 0.28
	else:
		_cam.rotation.z = lerpf(_cam.rotation.z, 0.0, clampf(delta * 12.0, 0.0, 1.0))
		_cam.rotation.x = _pitch

	# 2. Movement, Sprint, Stamina, & Heavy-Carry Speed Penalty
	if not is_on_floor():
		velocity.y -= gravity * delta

	var input_vec := Vector2.ZERO
	if Input.is_key_pressed(KEY_W):
		input_vec.y -= 1.0
	if Input.is_key_pressed(KEY_S):
		input_vec.y += 1.0
	if Input.is_key_pressed(KEY_A):
		input_vec.x -= 1.0
	if Input.is_key_pressed(KEY_D):
		input_vec.x += 1.0

	var move_dir := (_head.global_transform.basis * Vector3(input_vec.x, 0.0, input_vec.y))
	move_dir.y = 0.0
	if move_dir.length_squared() > 0.001:
		move_dir = move_dir.normalized()

	var is_shrunk := _cur_height < 0.72
	var want_sprint := Input.is_key_pressed(KEY_SHIFT) and not is_shrunk and move_dir.length_squared() > 0.1 and _stamina > 2.0
	var speed := CROUCH_SPEED if is_shrunk else (SPRINT_SPEED if want_sprint else WALK_SPEED)

	if want_sprint:
		_stamina = maxf(0.0, _stamina - 26.0 * delta)
		_stamina_regen_delay = 0.85
	else:
		if _stamina_regen_delay > 0.0:
			_stamina_regen_delay -= delta
		else:
			_stamina = minf(100.0, _stamina + 22.0 * delta)

	# Heavy item slows player proportionally (60kg piano slows to ~42%)
	if is_instance_valid(_grabbed_body):
		var m := _grabbed_body.mass
		var penalty := clampf(1.0 - maxf(0.0, m - 4.0) / 96.0, 0.42, 1.0)
		speed *= penalty

	if _tumble_timer <= 0.0:
		var accel := 12.0 if is_on_floor() else 4.0
		velocity.x = lerpf(velocity.x, move_dir.x * speed, clampf(delta * accel, 0.0, 1.0))
		velocity.z = lerpf(velocity.z, move_dir.z * speed, clampf(delta * accel, 0.0, 1.0))

	var was_floor := _was_on_floor
	if Input.is_key_pressed(KEY_SPACE) and is_on_floor() and _tumble_timer <= 0.0:
		velocity.y = 3.8 if is_shrunk else JUMP_SPEED
		NoiseSystem.emit_noise(global_position, 7.5 if is_shrunk else 11.5, 0.45 if is_shrunk else 0.62, "jump", true)

	move_and_slide()
	var now_floor := is_on_floor()
	if not was_floor and now_floor:
		NoiseSystem.emit_noise(global_position, 9.0 if is_shrunk else 13.0, 0.42 if is_shrunk else 0.66, "land", true)
	_was_on_floor = now_floor

	# 3. Noise emission from sprinting, beam, & hurt flash fade
	if _sprint_noise_cd > 0.0:
		_sprint_noise_cd -= delta
	if _beam_noise_cd > 0.0:
		_beam_noise_cd -= delta
	if want_sprint and now_floor and _sprint_noise_cd <= 0.0:
		_sprint_noise_cd = 0.28
		NoiseSystem.emit_noise(global_position, 15.0, 0.72, "sprint", true)
	if is_instance_valid(_grabbed_body) and _beam_noise_cd <= 0.0:
		_beam_noise_cd = 0.35
		NoiseSystem.emit_noise(global_position, 10.5, 0.40, "beam", true)

	NoiseSystem.tick_player_noise(delta)
	if _hurt_overlay:
		_hurt_flash = maxf(0.0, _hurt_flash - delta * 2.2)
		_hurt_overlay.color.a = _hurt_flash * 0.42

	# 4. Viewmodel bobbing
	var horiz_speed := Vector2(velocity.x, velocity.z).length()
	if is_on_floor() and horiz_speed > 0.25:
		_bob_phase += delta * horiz_speed * 2.2
	var bob_x := cos(_bob_phase) * 0.008
	var bob_y := absf(sin(_bob_phase)) * 0.010
	var recoil_z := 0.035 if is_instance_valid(_grabbed_body) else 0.0
	_grabber_root.position = _grabber_root.position.lerp(Vector3(0.28 + bob_x, -0.27 - bob_y, -0.45 + recoil_z), clampf(delta * 14.0, 0.0, 1.0))

	# 5. Gravity Beam Forces & Visuals
	_update_gravity_beam(delta)
	_update_hover_and_hud()


func _raycast_interact(max_dist: float) -> Dictionary:
	var space := get_world_3d().direct_space_state
	if space == null:
		return {}
	var origin := _cam.global_position
	var end := origin - _cam.global_transform.basis.z * max_dist
	var params := PhysicsRayQueryParameters3D.create(origin, end, 4 | 8 | 16 | 32)
	params.exclude = [get_rid()]
	return space.intersect_ray(params)


func _try_press_button_near_aim() -> bool:
	var hit := _raycast_interact(3.6)
	if hit.is_empty():
		return false
	var col: Object = hit.get("collider")
	if col is Node and col.is_in_group("extraction_button") and col.has_meta("station"):
		var st := col.get_meta("station") as ExtractionStation
		if st:
			st.trigger_press()
			return true
	elif col is LootItem and (col as LootItem).item_kind == "retro_radio":
		(col as LootItem).toggle_radio()
		return true
	return false


func _try_grab_or_interact() -> void:
	if _try_press_button_near_aim():
		return
	var hit := _raycast_interact(BEAM_MAX_RANGE)
	if hit.is_empty():
		return
	var col: Object = hit.get("collider")
	if col is MonsterBase and (col as MonsterBase).is_disguised_duck():
		(col as MonsterBase).on_beam_grabbed()
		return
	if col is LootItem or col is LootCart:
		grab_target(col as RigidBody3D, hit["position"])


func grab_target(body: RigidBody3D, world_hit_pos: Vector3 = Vector3.ZERO) -> void:
	if is_instance_valid(_grabbed_body):
		_release_grab()
	_grabbed_body = body
	_grabbed_body.sleeping = false
	_grabbed_body.add_collision_exception_with(self)

	if body is LootItem:
		body.is_grabbed = true
		if world_hit_pos == Vector3.ZERO:
			world_hit_pos = body.global_position + Vector3(0, body.collider_height * 0.5, 0)
		_grab_local_offset = body.to_local(world_hit_pos)
	elif body is LootCart:
		_grab_local_offset = body.to_local(body.get_handle_world_pos())

	_grab_distance = clampf(_cam.global_position.distance_to(body.to_global(_grab_local_offset)), 1.0, BEAM_MAX_RANGE)
	_grab_target_basis = body.global_transform.basis
	_play_sfx("beam_grab")
	if not _beam_audio.playing:
		_beam_audio.play()


func _release_grab() -> void:
	if is_instance_valid(_grabbed_body):
		_grabbed_body.remove_collision_exception_with(self)
		if _grabbed_body is LootItem:
			_grabbed_body.is_grabbed = false
		_play_sfx("beam_release")
	_grabbed_body = null
	if _beam_audio.playing:
		_beam_audio.stop()
	_beam_imm.clear_surfaces()
	_muzzle_light.light_energy = 0.0


func _update_gravity_beam(delta: float) -> void:
	if _grabbed_body == null or not is_instance_valid(_grabbed_body):
		if _beam_audio.playing:
			_beam_audio.stop()
		_beam_imm.clear_surfaces()
		_muzzle_light.light_energy = 0.0
		_grabbed_body = null
		return

	var cam_fwd := -_cam.global_transform.basis.z
	var target_point := _cam.global_position + cam_fwd * _grab_distance
	var grab_world := _grabbed_body.to_global(_grab_local_offset)

	# Break beam if stretched way too far
	if grab_world.distance_to(target_point) > 4.2:
		_release_grab()
		return

	_muzzle_light.light_energy = 2.6 + 0.6 * sin(_beam_time * 16.0)

	if _grabbed_body is LootCart:
		# Pull cart smoothly by its handle along the floor
		var target_xz := Vector3(target_point.x, maxf(0.88, target_point.y), target_point.z)
		var diff := target_xz - grab_world
		diff.y = clampf(diff.y, -0.3, 0.3)
		var pull := diff * 260.0 - _grabbed_body.linear_velocity * 48.0
		pull.y = clampf(pull.y, -40.0, 95.0)
		_grabbed_body.apply_central_force(pull)

		# Align cart handle smoothly toward player pull direction
		var to_player := Vector3(global_position.x - _grabbed_body.global_position.x, 0.0, global_position.z - _grabbed_body.global_position.z)
		if to_player.length_squared() > 0.16:
			var desired_yaw := atan2(-to_player.x, -to_player.z)
			var yaw_err := wrapf(desired_yaw - _grabbed_body.rotation.y, -PI, PI)
			_grabbed_body.apply_torque(Vector3(0.0, yaw_err * 32.0 - _grabbed_body.angular_velocity.y * 12.0, 0.0))
	else:
		# LootItem honest weight physics!
		var m := _grabbed_body.mass
		var stiffness := clampf(48.0 + m * 6.5, 48.0, 140.0)
		var damping := clampf(8.5 + m * 1.45, 8.5, 32.0)

		var diff := target_point - grab_world
		# Compensate gravity up to MAX_LIFT_FORCE (~355N) -> light/medium float, 60kg piano drags!
		var hover_lift := minf(m * gravity, MAX_LIFT_FORCE)
		var spring_f := diff * stiffness - _grabbed_body.linear_velocity * damping
		spring_f.y = clampf(spring_f.y + hover_lift, -200.0, MAX_LIFT_FORCE + 35.0)
		if m > 35.0:
			# Heavy piano drags on floor rather than leaping upward
			spring_f.x = clampf(spring_f.x, -340.0, 340.0)
			spring_f.z = clampf(spring_f.z, -340.0, 340.0)
		_grabbed_body.apply_central_force(spring_f)

		# Rotate smoothly on R key
		if Input.is_key_pressed(KEY_R):
			_grab_target_basis = _grab_target_basis.rotated(Vector3.UP, delta * 2.2)

		var cur_q := _grabbed_body.global_transform.basis.get_rotation_quaternion()
		var tgt_q := _grab_target_basis.get_rotation_quaternion()
		if cur_q.dot(tgt_q) < 0.0:
			tgt_q = -tgt_q
		var q_err := tgt_q * cur_q.inverse()
		var ang := q_err.get_angle()
		var axis := q_err.get_axis() if ang > 0.001 else Vector3.UP
		var ang_gain := clampf(14.0 - m * 0.14, 4.0, 14.0)
		_grabbed_body.angular_velocity = _grabbed_body.angular_velocity.lerp(axis * ang * ang_gain, clampf(delta * 8.0, 0.0, 1.0))

	_draw_elastic_beam(_muzzle.global_position, grab_world, _grabbed_body.mass)


func _draw_elastic_beam(p0: Vector3, p2: Vector3, target_mass: float) -> void:
	_beam_imm.clear_surfaces()
	var sag := clampf(target_mass * 0.015, 0.02, 0.34)
	var mid := (p0 + p2) * 0.5 + Vector3(0.0, -sag, 0.0)
	var steps := 14

	var cam_pos := _cam.global_position
	var pts: Array[Vector3] = []
	for i in range(steps + 1):
		var t := float(i) / float(steps)
		var omt := 1.0 - t
		var pt := omt * omt * p0 + 2.0 * omt * t * mid + t * t * p2
		var wave := sin(t * PI) * sin(_beam_time * 18.0 + t * 9.0) * 0.016
		pt += Vector3(0.0, wave, 0.0)
		pts.append(pt)

	_beam_imm.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i in range(pts.size()):
		var t := float(i) / float(steps)
		var tang := (pts[mini(i + 1, steps)] - pts[maxi(i - 1, 0)]).normalized()
		var to_cam := (cam_pos - pts[i]).normalized()
		var side := tang.cross(to_cam).normalized() * lerpf(0.018, 0.030, sin(t * PI))
		_beam_imm.surface_add_vertex(pts[i] - side)
		_beam_imm.surface_add_vertex(pts[i] + side)
	_beam_imm.surface_end()


func _update_hover_and_hud() -> void:
	var is_shrunk := _cur_height < 0.72
	_status_label.text = "РОСТ: %.1f м %s | ФОНАРИК [F]: %s" % [
		_cur_height,
		"(СКРЫТ)" if is_shrunk else "",
		"ВКЛ" if _flashlight_on else "ВЫКЛ",
	]
	_stamina_bar.value = _stamina
	_extracted_label.text = "СДАНО: $ %d" % _total_extracted_cash

	if _hp_bar:
		_hp_bar.value = hp
		_hp_label.text = "ЗДОРОВЬЕ: %d / %d" % [hp, max_hp]
	if _noise_bar:
		var nl := NoiseSystem.player_noise_level
		_noise_bar.value = nl * 100.0
		var noise_word := "ТИХО"
		var ncol := Color(0.45, 0.85, 0.95)
		if nl > 0.70:
			noise_word = "ОЧЕНЬ ГРОМКО (%.0f м)" % NoiseSystem.player_noise_radius
			ncol = Color(1.0, 0.30, 0.28)
		elif nl > 0.28:
			noise_word = "СЛЫШНО (%.0f м)" % NoiseSystem.player_noise_radius
			ncol = Color(1.0, 0.76, 0.28)
		elif nl > 0.05:
			noise_word = "ШОРОХ (%.0f м)" % NoiseSystem.player_noise_radius
			ncol = Color(0.60, 0.92, 0.80)
		_noise_label.text = "ШУМ: %s" % noise_word
		_noise_label.add_theme_color_override("font_color", ncol)

	var focus_node: Node = _grabbed_body
	if focus_node == null:
		var hit := _raycast_interact(BEAM_MAX_RANGE)
		if not hit.is_empty():
			focus_node = hit.get("collider") as Node
	_hovered_node = focus_node

	if focus_node is LootItem:
		var it := focus_node as LootItem
		_crosshair.color = Color(0.25, 0.95, 1.0, 0.95)
		_price_panel.visible = true
		_price_title.text = it.display_name
		_price_dollars.text = "$ %d" % it.current_value
		var pct := int(round(100.0 * float(it.current_value) / float(maxi(1, it.base_value))))
		var extra := " | [E] Радио ВКЛ/ВЫКЛ" if it.item_kind == "retro_radio" else ""
		_price_meta.text = "Вес: %.1f кг | Состояние: %d%%%s" % [it.mass, pct, extra]
	elif focus_node is MonsterBase and (focus_node as MonsterBase).is_disguised_duck():
		_crosshair.color = Color(0.25, 0.95, 1.0, 0.95)
		_price_panel.visible = true
		_price_title.text = "Золотая утка"
		_price_dollars.text = "$ 2500"
		_price_meta.text = "Вес: 2.0 кг | Состояние: 100%"
	elif focus_node is LootCart:
		_crosshair.color = Color(0.25, 0.95, 1.0, 0.95)
		_price_panel.visible = true
		_price_title.text = "Тележка для добычи"
		_price_dollars.text = "[ЛКМ] Катить за ручку"
		_price_meta.text = "Грузите предметы внутрь кузова"
	elif focus_node != null and focus_node.is_in_group("extraction_button"):
		_crosshair.color = Color(1.0, 0.72, 0.22, 0.95)
		_price_panel.visible = true
		_price_title.text = "Станция сдачи добычи"
		_price_dollars.text = "[E / ЛКМ] Запустить пресс"
		var st := focus_node.get_meta("station") as ExtractionStation
		_price_meta.text = "На платформе: $ %d" % (st.get_pad_value() if st else 0)
	else:
		_crosshair.color = Color(1.0, 1.0, 1.0, 0.75)
		_price_panel.visible = false


# --- AUTOMATED STEP 3 PHYSICS VERIFICATION SCREENSHOTS ---
func _run_step3_verification() -> void:
	var out_dir := ProjectSettings.globalize_path("res://checks/step-3")
	DirAccess.make_dir_recursive_absolute(out_dir)

	var cart := get_tree().get_first_node_in_group("loot_cart") as LootCart
	var station := get_tree().get_first_node_in_group("extraction_station") as ExtractionStation

	# Wait initial settle
	for _i in range(15):
		await get_tree().physics_frame

	# Helper to place player at position looking at world target
	var place_player := func(pos: Vector3, look_target: Vector3, crouch: bool = false) -> void:
		global_position = pos
		velocity = Vector3.ZERO
		var dir := (look_target - (pos + Vector3(0, CROUCH_EYE_Y if crouch else STAND_EYE_Y, 0))).normalized()
		_yaw = atan2(-dir.x, -dir.z)
		_pitch = clampf(asin(clampf(dir.y, -0.95, 0.95)), deg_to_rad(-82.0), deg_to_rad(82.0))
		_head.rotation.y = _yaw
		_cam.rotation.x = _pitch
		_cur_height = CROUCH_HEIGHT if crouch else STAND_HEIGHT
		_cur_eye_y = CROUCH_EYE_Y if crouch else STAND_EYE_Y
		_capsule.height = _cur_height
		_head.position.y = _cur_eye_y
		_col_shape.position.y = _cur_height * 0.5

	# SHOT 1: Player at Grand Hall side table with Grabber viewmodel + Price Tag HUD
	var vase := get_tree().current_scene.get_node_or_null("LootItems/Loot_Hall_Vase") as LootItem
	if vase:
		place_player.call(Vector3(-6.2, 0.0, 5.8), vase.global_position + Vector3(0, 0.2, 0), false)
		for _i in range(6):
			await get_tree().physics_frame
		await _save_shot(out_dir, "01_player_hud_grabber_price_tag.png")

		# SHOT 2: Gravity Beam lifting vase high into mid-air
		grab_target(vase, vase.global_position + Vector3(0, 0.22, 0))
		place_player.call(Vector3(-6.2, 0.0, 5.8), vase.global_position + Vector3(0, 0.78, 0), false)
		_grab_distance = 1.75
		for _i in range(28):
			await get_tree().physics_frame
		await _save_shot(out_dir, "02_gravity_beam_holding_loot.png")

		# SHOT 3: Impact triggers sparks + red -$ popup!
		_release_grab()
		vase.in_extraction_zone = false
		place_player.call(Vector3(-6.0, 0.0, 5.8), vase.global_position + Vector3(0, 0.35, 0), false)
		vase.apply_impact_damage(4.2, vase.global_position + Vector3(0, 0.25, 0))
		for _i in range(4):
			await get_tree().physics_frame
		await _save_shot(out_dir, "03_loot_impact_sparks_loss.png")

	# SHOT 4: Player shrunk (0.48m) hiding under Dining Table looking across Dining Room!
	place_player.call(Vector3(-19.5, 0.0, 0.0), Vector3(-26.5, 0.35, 0.0), true)
	for _i in range(10):
		await get_tree().physics_frame
	await _save_shot(out_dir, "04_player_shrunk_under_table.png")

	# SHOT 5: Loot Cart loaded with crown & cup, pulled by Gravity Beam on its handle!
	if cart:
		cart.global_position = Vector3(-5.0, 0.02, 12.0)
		cart.rotation = Vector3(0.0, deg_to_rad(90.0), 0.0)
		cart.linear_velocity = Vector3.ZERO
		var cup := get_tree().current_scene.get_node_or_null("LootItems/Loot_Dining_Cup1") as LootItem
		var crown := get_tree().current_scene.get_node_or_null("LootItems/Loot_Lib_Crown") as LootItem
		if cup:
			cup.global_position = cart.global_position + Vector3(0.0, 0.24, -0.14)
			cup.linear_velocity = Vector3.ZERO
		if crown:
			crown.global_position = cart.global_position + Vector3(0.0, 0.24, 0.14)
			crown.linear_velocity = Vector3.ZERO
		place_player.call(Vector3(-7.4, 0.0, 12.0), cart.get_handle_world_pos(), false)
		for _i in range(10):
			await get_tree().physics_frame
		grab_target(cart, cart.get_handle_world_pos())
		_grab_distance = 1.9
		for _i in range(25):
			await get_tree().physics_frame
		await _save_shot(out_dir, "05_loot_cart_loaded_beam.png")
		_release_grab()

	# SHOT 6: Extraction Platform with loot on it + live electronic dollar display showing total
	if station:
		var radio := get_tree().current_scene.get_node_or_null("LootItems/Loot_Kitchen_Radio") as LootItem
		var tv := get_tree().current_scene.get_node_or_null("LootItems/Loot_Living_TV") as LootItem
		var clock := get_tree().current_scene.get_node_or_null("LootItems/Loot_Lib_Clock") as LootItem
		if radio:
			radio.global_position = Vector3(-16.0, 0.30, 11.4)
			radio.linear_velocity = Vector3.ZERO
		if tv:
			tv.global_position = Vector3(-16.2, 0.30, 12.6)
			tv.linear_velocity = Vector3.ZERO
		if clock:
			clock.global_position = Vector3(-15.4, 0.30, 12.0)
			clock.linear_velocity = Vector3.ZERO

		place_player.call(Vector3(-12.2, 0.0, 14.2), Vector3(-16.9, 1.35, 10.6), false)
		for _i in range(24):
			await get_tree().physics_frame
		await _save_shot(out_dir, "06_extraction_platform_counter.png")

		# SHOT 7: Trigger Extraction Press -> capture press slammed down with sparks!
		station.trigger_press()
		for _i in range(36):
			await get_tree().physics_frame
		await _save_shot(out_dir, "07_extraction_press_slam.png")

		# SHOT 8: Press risen back up -> physical Money Bag resting on platform!
		for _i in range(95):
			await get_tree().physics_frame
		place_player.call(Vector3(-12.6, 0.0, 13.8), Vector3(-16.2, 0.55, 12.0), false)
		for _i in range(6):
			await get_tree().physics_frame
		await _save_shot(out_dir, "08_extraction_press_money_bag.png")

	get_tree().quit()


func _save_shot(out_dir: String, fname: String) -> void:
	for _i in range(3):
		await get_tree().process_frame
	var img := get_viewport().get_texture().get_image()
	var err := img.save_png(out_dir.path_join(fname))
	print("Verification shot ", fname, " err=", err)


func take_damage(amount: int, knockback: Vector3 = Vector3.ZERO) -> void:
	hp = maxi(0, hp - amount)
	_hurt_flash = 1.0
	velocity += knockback
	if hp <= 0:
		# Respawn safely back at the start van after blacking out
		_release_grab()
		hp = max_hp
		global_position = _spawn_pos
		velocity = Vector3.ZERO
		NoiseSystem.player_noise_level = 0.0
		NoiseSystem.player_noise_radius = 0.0


func is_hidden_under_furniture() -> bool:
	if _cur_height >= 0.72:
		return false
	var space := get_world_3d().direct_space_state
	if space == null:
		return false
	var from := global_position + Vector3(0.0, 0.28, 0.0)
	var to := from + Vector3(0.0, 1.15, 0.0)
	var params := PhysicsRayQueryParameters3D.create(from, to, 1 | 8)
	params.exclude = [get_rid()]
	var hit := space.intersect_ray(params)
	if hit.is_empty():
		return false
	var col: Object = hit.get("collider")
	return col is Node and col.is_in_group("furniture")


func _spawn_test_monster(idx: int) -> void:
	var host := get_tree().current_scene.get_node_or_null("Monsters")
	if host == null:
		host = get_tree().current_scene
	var fwd := -_head.global_transform.basis.z
	fwd.y = 0.0
	if fwd.length_squared() < 0.001:
		fwd = Vector3.FORWARD
	fwd = fwd.normalized()
	var pos := global_position + fwd * 4.5 + Vector3(0.0, 0.05, 0.0)
	var mtype := MonsterBase.MonsterType.BLIND_HUNTER
	var disguised := false
	match idx:
		1:
			mtype = MonsterBase.MonsterType.BLIND_HUNTER
		2:
			mtype = MonsterBase.MonsterType.ROBE_SHADOW
		3:
			mtype = MonsterBase.MonsterType.FLOATING_HEAD
		4:
			mtype = MonsterBase.MonsterType.TRAP_DUCK
			disguised = false
	var m := MonsterBase.spawn_monster(host, mtype, pos, rad_to_deg(_yaw) + 180.0, disguised)
	print("Spawned test monster ", m.display_name, " at ", pos)


func _run_step4_verification() -> void:
	var out_dir := ProjectSettings.globalize_path("res://checks/step-4")
	DirAccess.make_dir_recursive_absolute(out_dir)

	var host := get_tree().current_scene.get_node_or_null("Monsters")
	if host == null:
		host = get_tree().current_scene

	for _i in range(18):
		await get_tree().physics_frame

	var place_player := func(pos: Vector3, look_target: Vector3, crouch: bool = false) -> void:
		global_position = pos
		velocity = Vector3.ZERO
		var dir := (look_target - (pos + Vector3(0, CROUCH_EYE_Y if crouch else STAND_EYE_Y, 0))).normalized()
		_yaw = atan2(-dir.x, -dir.z)
		_pitch = clampf(asin(clampf(dir.y, -0.95, 0.95)), deg_to_rad(-82.0), deg_to_rad(82.0))
		_head.rotation.y = _yaw
		_cam.rotation.x = _pitch
		_cur_height = CROUCH_HEIGHT if crouch else STAND_HEIGHT
		_cur_eye_y = CROUCH_EYE_Y if crouch else STAND_EYE_Y
		_capsule.height = _cur_height
		_col_shape.position.y = _cur_height * 0.5
		_head.position.y = _cur_eye_y

	# Pause ambient wandering monsters during staged shots so shots don't photobomb
	var initial_monsters: Array[Node] = get_tree().get_nodes_in_group("monsters")
	var lib_duck := get_tree().current_scene.get_node_or_null("Monsters/Monster_TrapDuck_Library") as MonsterBase
	for m in initial_monsters:
		if m != lib_duck and m is Node3D:
			(m as Node3D).visible = false
			m.process_mode = Node.PROCESS_MODE_DISABLED

	# SHOT 1: Blind Huntsman raising & firing shotgun toward loud player noise!
	var hunter := MonsterBase.spawn_monster(host, MonsterBase.MonsterType.BLIND_HUNTER, Vector3(0.5, 0.05, 8.5), 0.0)
	place_player.call(Vector3(-2.4, 0.0, 11.4), Vector3(0.5, 1.15, 8.5), false)
	for _i in range(8):
		await get_tree().physics_frame
	NoiseSystem.emit_noise(Vector3(-1.8, 0.4, 11.0), 24.0, 1.0, "shatter", true)
	for _i in range(4):
		await get_tree().physics_frame
	await _save_shot(out_dir, "01_blind_hunter_shotgun.png")
	hunter.queue_free()

	# SHOT 2: Robe Shadow bending down to peek under Dining Table!
	var shadow := MonsterBase.spawn_monster(host, MonsterBase.MonsterType.ROBE_SHADOW, Vector3(-17.7, 0.05, 0.0), 90.0)
	place_player.call(Vector3(-22.2, 0.0, 1.35), Vector3(-18.6, 0.72, 0.0), true)
	shadow._saw_player_recently = 5.0
	shadow._known_room_name = "Dining"
	shadow._begin_room_peek_search("Dining")
	for _i in range(24):
		await get_tree().physics_frame
	_face_target_helper(shadow.global_position + Vector3(0.0, 0.85, 0.0))
	await _save_shot(out_dir, "02_robe_shadow_peeking_under_table.png")
	shadow.queue_free()

	# SHOT 3: Floating Head swooping forward to bite in Grand Hall!
	var fhead := MonsterBase.spawn_monster(host, MonsterBase.MonsterType.FLOATING_HEAD, Vector3(2.2, 0.05, 9.6), 0.0)
	place_player.call(Vector3(2.2, 0.0, 12.4), Vector3(2.2, 1.25, 10.6), false)
	for _i in range(26):
		await get_tree().physics_frame
	await _save_shot(out_dir, "03_floating_head_attack.png")
	fhead.queue_free()

	# SHOT 4: Trap Duck disguised on Library bookshelf as $2500 valuable!
	if lib_duck:
		place_player.call(Vector3(-8.5, 0.0, -29.8), lib_duck.global_position + Vector3(0.0, 0.22, 0.0), false)
		for _i in range(16):
			await get_tree().physics_frame
		_face_target_helper(lib_duck.global_position + Vector3(0.0, 0.22, 0.0))
		await _save_shot(out_dir, "04_trap_duck_disguised_loot.png")

		# SHOT 5: Grabbed Trap Duck snaps open toothed beak and lunges off shelf at player!
		lib_duck.on_beam_grabbed()
		place_player.call(Vector3(-8.5, 0.0, -29.5), lib_duck.global_position + Vector3(0.0, 0.16, 0.0), false)
		for _i in range(20):
			await get_tree().physics_frame
		_face_target_helper(lib_duck.global_position + Vector3(0.0, 0.20, 0.0))
		await _save_shot(out_dir, "05_trap_duck_awakened_bite.png")
		lib_duck.queue_free()

	# SHOT 6 & 7: Heavy Loot Hit -> Stuns Monster, Second Hit Drops $3000 Energy Orb!
	var stun_target := MonsterBase.spawn_monster(host, MonsterBase.MonsterType.BLIND_HUNTER, Vector3(-1.5, 0.05, 14.5), 0.0)
	var tv := get_tree().current_scene.get_node_or_null("LootItems/Loot_Living_TV") as LootItem
	if tv:
		tv.global_position = Vector3(-1.1, 1.15, 15.0)
		tv.linear_velocity = Vector3(0.0, 0.0, -5.5)
	place_player.call(Vector3(-3.4, 0.0, 16.5), Vector3(-1.5, 0.65, 14.5), false)
	for _i in range(8):
		await get_tree().physics_frame
	if tv:
		stun_target.on_hit_by_loot(tv, 8.0, stun_target.global_position + Vector3(0, 1.0, 0))
	for _i in range(18):
		await get_tree().physics_frame
	_face_target_helper(stun_target.global_position + Vector3(0.0, 0.45, 0.0))
	await _save_shot(out_dir, "06_monster_stunned.png")

	# Finishing blow drops glowing $3000 Energy Orb on the floor!
	if tv and is_instance_valid(stun_target):
		stun_target.on_hit_by_loot(tv, 8.0, stun_target.global_position + Vector3(0, 0.6, 0))
	for _i in range(28):
		await get_tree().physics_frame
	var orb := get_tree().current_scene.get_node_or_null("LootItems/MonsterEnergyOrb") as LootItem
	if orb:
		place_player.call(orb.global_position + Vector3(0.0, 0.0, 1.65), orb.global_position + Vector3(0.0, 0.16, 0.0), false)
		for _i in range(12):
			await get_tree().physics_frame
		_face_target_helper(orb.global_position + Vector3(0.0, 0.16, 0.0))
		for _i in range(6):
			await get_tree().physics_frame
	await _save_shot(out_dir, "07_energy_orb_drop.png")

	get_tree().quit()


func _face_target_helper(look_target: Vector3) -> void:
	var eye := global_position + Vector3(0, _cur_eye_y, 0)
	var dir := (look_target - eye).normalized()
	_yaw = atan2(-dir.x, -dir.z)
	_pitch = clampf(asin(clampf(dir.y, -0.95, 0.95)), deg_to_rad(-82.0), deg_to_rad(82.0))
	_head.rotation.y = _yaw
	_cam.rotation.x = _pitch

