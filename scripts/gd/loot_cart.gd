class_name LootCart
extends RigidBody3D

@export var cargo_pull_strength: float = 16.0

var handle_point: Marker3D
var cargo_area: Area3D
var _wheel_audio: AudioStreamPlayer3D
var _cargo_items: Array[LootItem] = []
var _prev_pos: Vector3 = Vector3.ZERO
var _prev_yaw: float = 0.0


func _ready() -> void:
	add_to_group("loot_cart")
	collision_layer = 8
	collision_mask = 1 | 2 | 4
	mass = 24.0
	linear_damp = 1.65
	angular_damp = 3.8
	axis_lock_angular_x = true
	axis_lock_angular_z = true

	var pmat := PhysicsMaterial.new()
	pmat.friction = 0.08
	pmat.bounce = 0.0
	physics_material_override = pmat

	handle_point = get_node_or_null("HandlePoint") as Marker3D
	if handle_point == null:
		handle_point = Marker3D.new()
		handle_point.name = "HandlePoint"
		handle_point.position = Vector3(0.0, 0.915, -0.565)
		add_child(handle_point)

	cargo_area = get_node_or_null("CargoBay") as Area3D
	if cargo_area:
		cargo_area.body_entered.connect(_on_cargo_entered)
		cargo_area.body_exited.connect(_on_cargo_exited)

	_wheel_audio = AudioStreamPlayer3D.new()
	_wheel_audio.stream = SoundFX.get_stream("cart_roll")
	_wheel_audio.max_distance = 18.0
	_wheel_audio.volume_db = -60.0
	add_child(_wheel_audio)

	_prev_pos = global_position
	_prev_yaw = rotation.y


func get_handle_world_pos() -> Vector3:
	return handle_point.global_position if handle_point else global_position + Vector3(0, 0.9, 0)


func _on_cargo_entered(body: Node) -> void:
	if body is LootItem:
		if not _cargo_items.has(body):
			_cargo_items.append(body)
		body.in_cart = true


func _on_cargo_exited(body: Node) -> void:
	if body is LootItem:
		_cargo_items.erase(body)
		body.in_cart = false


func _physics_process(delta: float) -> void:
	var horiz_vel := Vector3(linear_velocity.x, 0.0, linear_velocity.z)
	var speed := horiz_vel.length()

	# Wheel rolling audio modulated by cart horizontal speed
	if speed > 0.15:
		if not _wheel_audio.playing:
			_wheel_audio.play()
		_wheel_audio.volume_db = lerpf(-26.0, -4.0, clampf(speed / 4.5, 0.0, 1.0))
		_wheel_audio.pitch_scale = lerpf(0.75, 1.35, clampf(speed / 5.0, 0.0, 1.0))
	elif _wheel_audio.playing:
		_wheel_audio.volume_db = -60.0
		_wheel_audio.stop()

	# Carry items inside the cart bed smoothly without clipping through rails
	var delta_pos := global_position - _prev_pos
	var delta_yaw := wrapf(rotation.y - _prev_yaw, -PI, PI)

	for i in range(_cargo_items.size() - 1, -1, -1):
		var item := _cargo_items[i]
		if not is_instance_valid(item):
			_cargo_items.remove_at(i)
			continue
		if item.is_grabbed:
			continue

		# Rotate item offset around cart center + translate with cart so it rides together
		var rel := item.global_position - _prev_pos
		var rot_rel := rel.rotated(Vector3.UP, delta_yaw)
		var target_item_pos := global_position + rot_rel
		# Gentle lateral & height clamping inside the cart interior (half-width 0.23, half-len 0.40)
		var local_p := to_local(target_item_pos)
		local_p.x = clampf(local_p.x, -0.22, 0.22)
		local_p.z = clampf(local_p.z, -0.39, 0.39)
		local_p.y = maxf(local_p.y, 0.19)
		var clamped_world := to_global(local_p)

		# Smoothly match cart horizontal velocity & keep inside cage
		var corr := clamped_world - item.global_position
		item.global_position += Vector3(corr.x, 0.0, corr.z) * 0.65
		if item.global_position.y < global_position.y + 0.185:
			item.global_position.y = global_position.y + 0.185
		item.linear_velocity.x = lerpf(item.linear_velocity.x, linear_velocity.x, clampf(delta * cargo_pull_strength, 0.0, 1.0))
		item.linear_velocity.z = lerpf(item.linear_velocity.z, linear_velocity.z, clampf(delta * cargo_pull_strength, 0.0, 1.0))
		item.angular_velocity.y = lerpf(item.angular_velocity.y, angular_velocity.y, clampf(delta * 8.0, 0.0, 1.0))

	_prev_pos = global_position
	_prev_yaw = rotation.y
