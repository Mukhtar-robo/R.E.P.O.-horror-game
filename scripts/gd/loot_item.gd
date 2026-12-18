class_name LootItem
extends RigidBody3D

signal value_changed(item: LootItem)
signal shattered(item: LootItem)

@export var item_kind: String = "porcelain_cup"
@export var display_name: String = "Фарфоровая чашка"
@export var base_value: int = 400
@export var current_value: int = 400
@export var fragility: float = 1.0
@export var is_fragile_glass: bool = false
@export var collider_height: float = 0.25

var in_extraction_zone: bool = false
var in_cart: bool = false
var is_grabbed: bool = false
var radio_on: bool = false

var _prev_vel: Vector3 = Vector3.ZERO
var _grace_timer: float = 1.25
var _hit_cooldown: float = 0.0
var _radio_noise_timer: float = 0.0
var _audio: AudioStreamPlayer3D
var _radio_audio: AudioStreamPlayer3D


static func get_specs(kind: String) -> Dictionary:
	match kind:
		"porcelain_cup":
			return {"name": "Фарфоровая чашка", "value": 400, "mass": 1.2, "fragility": 1.45, "glass": true, "size": Vector3(0.18, 0.145, 0.18)}
		"golden_crown":
			return {"name": "Золотая корона", "value": 3500, "mass": 2.0, "fragility": 0.55, "glass": false, "size": Vector3(0.25, 0.14, 0.25)}
		"table_clock":
			return {"name": "Настольные часы", "value": 900, "mass": 2.8, "fragility": 1.05, "glass": true, "size": Vector3(0.29, 0.31, 0.14)}
		"painted_vase":
			return {"name": "Расписная ваза", "value": 1800, "mass": 6.5, "fragility": 1.40, "glass": true, "size": Vector3(0.19, 0.42, 0.19)}
		"retro_radio":
			return {"name": "Ретро-радио", "value": 1200, "mass": 8.0, "fragility": 0.90, "glass": false, "size": Vector3(0.36, 0.25, 0.16)}
		"gramophone":
			return {"name": "Граммофон", "value": 2600, "mass": 11.5, "fragility": 0.95, "glass": false, "size": Vector3(0.36, 0.57, 0.39)}
		"crt_tv":
			return {"name": "Пузатый телевизор", "value": 2200, "mass": 15.0, "fragility": 1.15, "glass": true, "size": Vector3(0.51, 0.54, 0.42)}
		"wooden_piano":
			return {"name": "Деревянное пианино", "value": 6000, "mass": 60.0, "fragility": 0.70, "glass": false, "size": Vector3(1.44, 1.20, 0.62)}
		"energy_orb":
			return {"name": "Энергетическая сфера", "value": 3000, "mass": 4.2, "fragility": 1.35, "glass": true, "size": Vector3(0.34, 0.34, 0.34)}
		"money_bag":
			return {"name": "Мешок с деньгами", "value": 1000, "mass": 4.5, "fragility": 0.0, "glass": false, "size": Vector3(0.36, 0.36, 0.36)}
		_:
			return {"name": "Ценность", "value": 500, "mass": 4.0, "fragility": 1.0, "glass": false, "size": Vector3(0.30, 0.30, 0.30)}


func _ready() -> void:
	add_to_group("loot_items")
	collision_layer = 4
	collision_mask = 1 | 4 | 8 | 32
	contact_monitor = true
	max_contacts_reported = 6
	linear_damp = 0.25
	angular_damp = 0.65

	_audio = AudioStreamPlayer3D.new()
	_audio.max_distance = 22.0
	_audio.unit_size = 3.0
	add_child(_audio)

	if item_kind == "retro_radio":
		_radio_audio = AudioStreamPlayer3D.new()
		_radio_audio.stream = SoundFX.get_stream("radio_music")
		_radio_audio.max_distance = 24.0
		_radio_audio.volume_db = -8.0
		add_child(_radio_audio)
		if radio_on:
			_radio_audio.play()

	_prev_vel = linear_velocity


func toggle_radio() -> void:
	if item_kind != "retro_radio":
		return
	radio_on = not radio_on
	if _radio_audio:
		if radio_on:
			if not _radio_audio.playing:
				_radio_audio.play()
		else:
			_radio_audio.stop()
	if radio_on:
		NoiseSystem.emit_noise(global_position, 17.5, 0.72, "radio", false)


func _physics_process(delta: float) -> void:
	if item_kind == "retro_radio" and radio_on:
		_radio_noise_timer -= delta
		if _radio_noise_timer <= 0.0:
			_radio_noise_timer = 0.45
			NoiseSystem.emit_noise(global_position, 18.0, 0.70, "radio", false)

	if _grace_timer > 0.0:
		_grace_timer -= delta
		_prev_vel = linear_velocity
		return
	if _hit_cooldown > 0.0:
		_hit_cooldown -= delta

	# Check high-speed hits against monsters for stun/kill!
	var speed := maxf(_prev_vel.length(), linear_velocity.length())
	if speed > 1.85 and get_contact_count() > 0:
		for body in get_colliding_bodies():
			if body is Node and body.has_method("on_hit_by_loot"):
				body.call("on_hit_by_loot", self, speed, global_position + Vector3(0, collider_height * 0.5, 0))

	var dv := (_prev_vel - linear_velocity).length()
	if _hit_cooldown <= 0.0 and fragility > 0.0 and not in_extraction_zone and get_contact_count() > 0:
		var threshold := 2.45 / maxf(0.35, fragility)
		if in_cart:
			threshold *= 1.65
		if dv > threshold:
			apply_impact_damage(dv - threshold, global_position + Vector3(0, collider_height * 0.5, 0))
	_prev_vel = linear_velocity


func apply_impact_damage(excess_speed: float, hit_pos: Vector3) -> void:
	if in_extraction_zone or fragility <= 0.0 or current_value <= 0:
		return
	_hit_cooldown = 0.22

	var raw_loss := int(round((excess_speed * 135.0 * fragility * (float(base_value) / 1400.0 + 0.45)) / 10.0)) * 10
	var loss: int = clampi(maxi(raw_loss, 30), 10, current_value)
	current_value = maxi(0, current_value - loss)
	value_changed.emit(self)
	if has_node("/root/GameState"):
		get_node("/root/GameState").call("record_item_damage", loss, current_value <= 0)

	_spawn_sparks(hit_pos)
	_spawn_damage_popup(hit_pos + Vector3(0, 0.22, 0), loss)

	if current_value <= 0:
		_shatter(hit_pos)
	else:
		NoiseSystem.emit_noise(hit_pos, 18.0 + minf(mass, 25.0) * 0.4, 0.85, "impact", false)
		_audio.stream = SoundFX.get_stream("impact_ceramic" if is_fragile_glass else "impact_heavy")
		_audio.pitch_scale = randf_range(0.92, 1.12)
		_audio.play()


func _spawn_sparks(pos: Vector3) -> void:
	var host := get_tree().current_scene if get_tree() and get_tree().current_scene else get_parent()
	if host == null:
		return
	var pts := CPUParticles3D.new()
	pts.position = pos
	pts.emitting = true
	pts.one_shot = true
	pts.explosiveness = 1.0
	pts.amount = 18
	pts.lifetime = 0.45
	pts.direction = Vector3(0, 1, 0)
	pts.spread = 115.0
	pts.initial_velocity_min = 2.4
	pts.initial_velocity_max = 5.5
	pts.gravity = Vector3(0, -11.0, 0)
	pts.scale_amount_min = 0.03
	pts.scale_amount_max = 0.065

	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.035, 0.035, 0.035)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1.0, 0.72, 0.22)
	mat.emission_enabled = true
	mat.emission = Color(1.0, 0.58, 0.12)
	mat.emission_energy_multiplier = 5.0
	mesh.material = mat
	pts.mesh = mesh

	host.add_child(pts)
	get_tree().create_timer(0.8).timeout.connect(func():
		if is_instance_valid(pts):
			pts.queue_free()
	)


func _spawn_damage_popup(pos: Vector3, loss: int) -> void:
	var host := get_tree().current_scene if get_tree() and get_tree().current_scene else get_parent()
	if host == null:
		return
	var lbl := Label3D.new()
	lbl.position = pos
	lbl.text = "-%d $" % loss
	lbl.font_size = 44
	lbl.pixel_size = 0.0045
	lbl.modulate = Color(1.0, 0.20, 0.16, 1.0)
	lbl.outline_modulate = Color(0.05, 0.0, 0.0, 0.95)
	lbl.outline_size = 10
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.no_depth_test = true
	host.add_child(lbl)

	var tw := lbl.create_tween()
	tw.set_parallel(true)
	tw.tween_property(lbl, "position:y", pos.y + 0.65, 1.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(lbl, "modulate:a", 0.0, 1.15).set_delay(0.25)
	tw.chain().tween_callback(func():
		if is_instance_valid(lbl):
			lbl.queue_free()
	)


func _shatter(pos: Vector3) -> void:
	shattered.emit(self)
	NoiseSystem.emit_noise(pos, 28.0, 1.0, "shatter", false)
	var host := get_tree().current_scene if get_tree() and get_tree().current_scene else get_parent()
	if host:
		var sfx := AudioStreamPlayer3D.new()
		sfx.position = pos
		sfx.stream = SoundFX.get_stream("shatter_glass")
		sfx.volume_db = 3.0
		host.add_child(sfx)
		sfx.play()
		get_tree().create_timer(1.2).timeout.connect(func():
			if is_instance_valid(sfx):
				sfx.queue_free()
		)

		var shards := CPUParticles3D.new()
		shards.position = pos
		shards.emitting = true
		shards.one_shot = true
		shards.explosiveness = 1.0
		shards.amount = 24
		shards.lifetime = 0.95
		shards.direction = Vector3(0, 1, 0)
		shards.spread = 140.0
		shards.initial_velocity_min = 2.0
		shards.initial_velocity_max = 5.2
		shards.angular_velocity_min = -180.0
		shards.angular_velocity_max = 180.0
		shards.gravity = Vector3(0, -12.0, 0)
		shards.scale_amount_min = 0.4
		shards.scale_amount_max = 1.1

		var smesh := BoxMesh.new()
		smesh.size = Vector3(0.055, 0.025, 0.065)
		var smat := StandardMaterial3D.new()
		smat.albedo_color = Color(0.86, 0.88, 0.90) if is_fragile_glass else Color(0.32, 0.22, 0.14)
		smat.roughness = 0.18 if is_fragile_glass else 0.55
		smesh.material = smat
		shards.mesh = smesh
		host.add_child(shards)
		get_tree().create_timer(1.3).timeout.connect(func():
			if is_instance_valid(shards):
				shards.queue_free()
		)

	queue_free()
