class_name MonsterBase
extends CharacterBody3D

enum MonsterType {
	BLIND_HUNTER,
	ROBE_SHADOW,
	FLOATING_HEAD,
	TRAP_DUCK,
}

enum State {
	IDLE,
	PATROL,
	INVESTIGATE,
	CHASE,
	SEARCH_UNDER,
	ATTACK,
	STUNNED,
	DEAD,
}

@export var monster_type: MonsterType = MonsterType.BLIND_HUNTER
@export var start_disguised: bool = false

var display_name: String = "Монстр"
var max_hp: float = 100.0
var hp: float = 100.0
var state: State = State.PATROL

var _vis_root: Node3D
var _anim: AnimationPlayer
var _col_shape: CollisionShape3D
var _audio: AudioStreamPlayer3D
var _muzzle_flash: OmniLight3D

var _player: Node3D = null
var _patrol_points: Array[Vector3] = []
var _patrol_idx: int = 0
var _target_pos: Vector3 = Vector3.ZERO
var _state_timer: float = 0.0
var _attack_cooldown: float = 0.0
var _hit_cooldown: float = 0.0
var _stun_timer: float = 0.0
var _groan_timer: float = 2.0

# Robe Shadow room-peek tracking
var _saw_player_recently: float = 0.0
var _known_room_name: String = ""
var _peek_targets: Array[Node3D] = []
var _peek_idx: int = 0
var _current_peek_node: Node3D = null

# Trap Duck disguise state
var _duck_disguised: bool = false
var _duck_angry_timer: float = 0.0
var _duck_home_pos: Vector3 = Vector3.ZERO

var _cur_anim: String = ""
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


static func get_room_for_pos(p: Vector3) -> String:
	if p.z > 18.0:
		return "Courtyard"
	if p.x >= -11.0 and p.x <= 11.0 and p.z >= -6.0 and p.z <= 18.0:
		return "GrandHall"
	if p.x >= -21.0 and p.x < -11.0 and p.z >= 6.0 and p.z <= 18.0:
		return "Extraction"
	if p.x >= -34.0 and p.x < -11.0 and p.z >= -6.0 and p.z < 6.0:
		return "Dining"
	if p.x >= -34.0 and p.x < -12.0 and p.z >= -34.0 and p.z <= -12.0:
		return "Living"
	if p.x >= -12.0 and p.x <= 12.0 and p.z >= -34.0 and p.z <= -12.0:
		return "Library"
	if p.x > 12.0 and p.x <= 34.0 and p.z >= -34.0 and p.z <= -12.0:
		return "LabStorage"
	if p.x >= 16.0 and p.x <= 34.0 and p.z >= -6.0 and p.z <= 18.0:
		return "Kitchen"
	return "Corridor"


static func get_glb_path(mtype: MonsterType) -> String:
	match mtype:
		MonsterType.BLIND_HUNTER:
			return "res://models/monsters/blind_hunter.glb"
		MonsterType.ROBE_SHADOW:
			return "res://models/monsters/robe_shadow.glb"
		MonsterType.FLOATING_HEAD:
			return "res://models/monsters/floating_head.glb"
		MonsterType.TRAP_DUCK:
			return "res://models/monsters/trap_duck.glb"
	return "res://models/monsters/blind_hunter.glb"


static func spawn_monster(parent: Node, mtype: MonsterType, pos: Vector3, rot_y_deg: float = 0.0, disguised: bool = false) -> MonsterBase:
	var m := MonsterBase.new()
	m.monster_type = mtype
	m.position = pos
	m.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	if mtype == MonsterType.TRAP_DUCK:
		m.start_disguised = disguised
		m._duck_disguised = disguised
		m._duck_home_pos = pos
	parent.add_child(m)
	return m


func _ready() -> void:
	add_to_group("monsters")
	collision_layer = 32
	collision_mask = 1 | 4 | 8

	if monster_type == MonsterType.TRAP_DUCK:
		_duck_disguised = _duck_disguised or start_disguised
		if _duck_home_pos == Vector3.ZERO:
			_duck_home_pos = position

	_setup_stats_and_visuals()
	_setup_patrol_routes()

	_audio = AudioStreamPlayer3D.new()
	_audio.max_distance = 28.0
	_audio.unit_size = 4.0
	add_child(_audio)

	_player = get_tree().get_first_node_in_group("player") as Node3D

	if monster_type == MonsterType.TRAP_DUCK and _duck_disguised:
		add_to_group("duck_loot")
		state = State.IDLE
		_play_anim("idle")
	else:
		state = State.PATROL
		_play_anim("walk")


func _setup_stats_and_visuals() -> void:
	var cap := CapsuleShape3D.new()
	_col_shape = CollisionShape3D.new()

	match monster_type:
		MonsterType.BLIND_HUNTER:
			display_name = "Слепой сторож"
			max_hp = 120.0
			cap.radius = 0.36
			cap.height = 1.85
			_col_shape.position = Vector3(0, 0.92, 0)
		MonsterType.ROBE_SHADOW:
			display_name = "Тень в балахоне"
			max_hp = 100.0
			cap.radius = 0.34
			cap.height = 2.15
			_col_shape.position = Vector3(0, 1.07, 0)
		MonsterType.FLOATING_HEAD:
			display_name = "Парящая голова"
			max_hp = 75.0
			cap.radius = 0.34
			cap.height = 0.72
			_col_shape.position = Vector3(0, 1.28, 0)
		MonsterType.TRAP_DUCK:
			display_name = "Заводная утка"
			max_hp = 60.0
			cap.radius = 0.21
			cap.height = 0.48
			_col_shape.position = Vector3(0, 0.24, 0)

	hp = max_hp
	_col_shape.shape = cap
	add_child(_col_shape)

	var scene := ResourceLoader.load(get_glb_path(monster_type)) as PackedScene
	if scene:
		_vis_root = scene.instantiate() as Node3D
		_vis_root.name = "Model"
		# GLB faces +Z in Godot; rotate 180 deg so local -Z is forward
		_vis_root.rotation_degrees = Vector3(0.0, 180.0, 0.0)
		add_child(_vis_root)
		_anim = _find_anim_player(_vis_root)

	if monster_type == MonsterType.BLIND_HUNTER:
		_muzzle_flash = OmniLight3D.new()
		_muzzle_flash.position = Vector3(0.08, 1.05, -0.82)
		_muzzle_flash.light_color = Color(1.0, 0.72, 0.25)
		_muzzle_flash.light_energy = 0.0
		_muzzle_flash.omni_range = 12.0
		_muzzle_flash.visible = false
		var burst := MeshInstance3D.new()
		var bmesh := SphereMesh.new()
		bmesh.radius = 0.14
		bmesh.height = 0.28
		burst.mesh = bmesh
		var bmat := StandardMaterial3D.new()
		bmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		bmat.albedo_color = Color(1.0, 0.85, 0.38)
		burst.material_override = bmat
		_muzzle_flash.add_child(burst)
		add_child(_muzzle_flash)


func _find_anim_player(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n as AnimationPlayer
	for c in n.get_children():
		var res := _find_anim_player(c)
		if res:
			return res
	return null


func _play_anim(anim_name: String, force: bool = false) -> void:
	if _anim == null:
		return
	var target := anim_name
	if not _anim.has_animation(target):
		if target == "fly" and _anim.has_animation("walk"):
			target = "walk"
		else:
			return
	if _cur_anim == target and not force:
		return
	_cur_anim = target
	var a := _anim.get_animation(target)
	if a:
		a.loop_mode = Animation.LOOP_LINEAR if target in ["idle", "walk", "search"] else Animation.LOOP_NONE
	_anim.play(target, 0.14)


func _setup_patrol_routes() -> void:
	match monster_type:
		MonsterType.BLIND_HUNTER:
			_patrol_points = [
				Vector3(-23.0, 0.0, -23.0),
				Vector3(-18.0, 0.0, -9.0),
				Vector3(-23.0, 0.0, 2.0),
				Vector3(0.0, 0.0, -9.0),
				Vector3(23.0, 0.0, -9.0),
				Vector3(23.0, 0.0, -23.0),
			]
		MonsterType.ROBE_SHADOW:
			_patrol_points = [
				Vector3(-18.0, 0.0, -9.0),
				Vector3(0.0, 0.0, -9.0),
				Vector3(14.0, 0.0, -9.0),
				Vector3(14.0, 0.0, 6.0),
				Vector3(0.0, 0.0, 8.0),
				Vector3(-6.0, 0.0, -9.0),
			]
		MonsterType.FLOATING_HEAD:
			_patrol_points = [
				Vector3(0.0, 0.0, 6.0),
				Vector3(0.0, 0.0, -9.0),
				Vector3(0.0, 0.0, -21.0),
				Vector3(13.5, 0.0, 6.0),
				Vector3(25.0, 0.0, 6.0),
				Vector3(-6.0, 0.0, 8.0),
			]
		MonsterType.TRAP_DUCK:
			_patrol_points = [_duck_home_pos]

	# Pick closest waypoint to start
	var best_d := 1e9
	for i in range(_patrol_points.size()):
		var d := global_position.distance_to(_patrol_points[i])
		if d < best_d:
			best_d = d
			_patrol_idx = i
	_target_pos = _patrol_points[_patrol_idx]


func is_disguised_duck() -> bool:
	return monster_type == MonsterType.TRAP_DUCK and _duck_disguised and state != State.STUNNED and state != State.DEAD


func on_beam_grabbed() -> void:
	if is_disguised_duck():
		_wake_trap_duck()


func on_disturbed() -> void:
	if is_disguised_duck():
		_wake_trap_duck()


func _wake_trap_duck() -> void:
	if not _duck_disguised:
		return
	_duck_disguised = false
	remove_from_group("duck_loot")
	_duck_angry_timer = 10.0
	state = State.CHASE
	_play_anim("walk", true)
	_play_sfx("duck_snap")
	NoiseSystem.emit_noise(global_position, 14.0, 0.72, "duck", false)


func _play_sfx(key: String) -> void:
	if _audio == null:
		return
	_audio.stream = SoundFX.get_stream(key)
	_audio.pitch_scale = randf_range(0.94, 1.08)
	_audio.play()


func _physics_process(delta: float) -> void:
	if state == State.DEAD:
		return

	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player") as Node3D

	if _attack_cooldown > 0.0:
		_attack_cooldown -= delta
	if _hit_cooldown > 0.0:
		_hit_cooldown -= delta
	if _saw_player_recently > 0.0:
		_saw_player_recently -= delta
	if _muzzle_flash and _muzzle_flash.light_energy > 0.0:
		_muzzle_flash.light_energy = move_toward(_muzzle_flash.light_energy, 0.0, delta * 55.0)
		_muzzle_flash.visible = _muzzle_flash.light_energy > 0.8

	if is_disguised_duck():
		velocity = Vector3.ZERO
		_play_anim("idle")
		return

	if _vis_root and monster_type == MonsterType.ROBE_SHADOW:
		var target_pitch := 42.0 if state == State.SEARCH_UNDER else 0.0
		_vis_root.rotation_degrees.x = lerpf(_vis_root.rotation_degrees.x, target_pitch, clampf(delta * 8.0, 0.0, 1.0))

	# Gravity for grounded monsters (Floating Head hovers!)
	if monster_type != MonsterType.FLOATING_HEAD:
		if not is_on_floor():
			velocity.y -= _gravity * delta
	else:
		velocity.y = 0.0
		global_position.y = lerpf(global_position.y, 0.12 + 0.10 * sin(Time.get_ticks_msec() * 0.004), clampf(delta * 5.0, 0.0, 1.0))

	if state == State.STUNNED:
		if _muzzle_flash:
			_muzzle_flash.light_energy = 0.0
			_muzzle_flash.visible = false
		_stun_timer -= delta
		velocity.x = lerpf(velocity.x, 0.0, clampf(delta * 6.0, 0.0, 1.0))
		velocity.z = lerpf(velocity.z, 0.0, clampf(delta * 6.0, 0.0, 1.0))
		move_and_slide()
		if _stun_timer <= 0.0:
			state = State.PATROL
			_play_anim("walk", true)
		return

	if state == State.ATTACK:
		_state_timer -= delta
		velocity.x = lerpf(velocity.x, 0.0, clampf(delta * 8.0, 0.0, 1.0))
		velocity.z = lerpf(velocity.z, 0.0, clampf(delta * 8.0, 0.0, 1.0))
		move_and_slide()
		if _state_timer <= 0.0:
			state = State.CHASE if _can_see_player() else State.PATROL
		return

	match monster_type:
		MonsterType.BLIND_HUNTER:
			_tick_blind_hunter(delta)
		MonsterType.ROBE_SHADOW:
			_tick_robe_shadow(delta)
		MonsterType.FLOATING_HEAD:
			_tick_floating_head(delta)
		MonsterType.TRAP_DUCK:
			_tick_trap_duck(delta)

	move_and_slide()


# --- 1. BLIND HUNTSMAN AI (Zero Vision, Pure Hearing + Shotgun) ---
func _tick_blind_hunter(delta: float) -> void:
	var noise := NoiseSystem.get_best_noise_for_listener(global_position, 3.0, 1.15)
	if not noise.is_empty():
		var npos: Vector3 = noise["pos"]
		var loud: float = float(noise["loudness"])
		var dist := global_position.distance_to(npos)
		_target_pos = npos
		_face_point(npos, delta, 10.0)

		# Loud bang/shatter/sprint nearby -> raise shotgun & blast toward sound!
		if loud >= 0.70 and dist <= 15.0 and _attack_cooldown <= 0.0:
			_fire_shotgun_toward(npos)
			return
		state = State.INVESTIGATE
		_state_timer = 5.5

	if state == State.INVESTIGATE:
		_state_timer -= delta
		_move_toward_xz(_target_pos, 3.7, delta)
		_play_anim("walk")
		if Vector2(global_position.x - _target_pos.x, global_position.z - _target_pos.z).length() < 1.35 or _state_timer <= 0.0:
			state = State.IDLE
			_state_timer = 2.0
			_play_anim("search")
	elif state == State.IDLE:
		velocity.x = lerpf(velocity.x, 0.0, clampf(delta * 6.0, 0.0, 1.0))
		velocity.z = lerpf(velocity.z, 0.0, clampf(delta * 6.0, 0.0, 1.0))
		_state_timer -= delta
		_play_anim("search")
		if _state_timer <= 0.0:
			state = State.PATROL
	else:
		_advance_patrol(2.0, delta)
		_play_anim("walk")


func _fire_shotgun_toward(aim_pos: Vector3) -> void:
	state = State.ATTACK
	_state_timer = 0.75
	_attack_cooldown = 2.4
	_face_point(aim_pos, 1.0, 99.0)
	_play_anim("attack", true)
	_play_sfx("shotgun_blast")
	if _muzzle_flash:
		_muzzle_flash.light_energy = 14.0
		_muzzle_flash.visible = true
	NoiseSystem.emit_noise(global_position, 24.0, 0.95, "shotgun", false)

	# Raycast shot in the direction of the sound (can hit player if in line of fire!)
	var space := get_world_3d().direct_space_state
	if space == null:
		return
	var origin := global_position + Vector3(0.0, 1.15, 0.0)
	var dir := (aim_pos + Vector3(0.0, 0.7, 0.0) - origin).normalized()
	for pellet_off: Vector3 in [Vector3.ZERO, Vector3(0.06, 0.02, 0.0), Vector3(-0.06, -0.02, 0.0)]:
		var pdir: Vector3 = (dir + pellet_off).normalized()
		var params := PhysicsRayQueryParameters3D.create(origin, origin + pdir * 18.0, 1 | 2 | 4)
		params.exclude = [get_rid()]
		var hit := space.intersect_ray(params)
		if not hit.is_empty():
			var col: Object = hit.get("collider")
			if col is Node and col.has_method("take_damage"):
				col.call("take_damage", 38, pdir * 7.5)
				break


# --- 2. ROBE SHADOW AI (Line-of-Sight + Peeks Under Tables/Beds If Seen Entering Room) ---
func _tick_robe_shadow(delta: float) -> void:
	var sees_player := _can_see_player()
	if sees_player and _player:
		var p_hidden := _player.has_method("is_hidden_under_furniture") and bool(_player.call("is_hidden_under_furniture"))
		var p_room := get_room_for_pos(_player.global_position)
		if not p_hidden:
			_saw_player_recently = 7.0
			_known_room_name = p_room
			_target_pos = _player.global_position
			state = State.CHASE
		elif _saw_player_recently > 0.0:
			# Shadow saw player run into this room and hide -> check under furniture!
			_known_room_name = p_room
			if state != State.SEARCH_UNDER:
				_begin_room_peek_search(_known_room_name)

	if state == State.CHASE:
		if _player == null:
			state = State.PATROL
			return
		var p_hidden_now := _player.has_method("is_hidden_under_furniture") and bool(_player.call("is_hidden_under_furniture"))
		if p_hidden_now and _saw_player_recently > 0.0:
			_begin_room_peek_search(get_room_for_pos(_player.global_position))
			return
		if sees_player:
			_target_pos = _player.global_position
		_move_toward_xz(_target_pos, 4.3, delta)
		_play_anim("walk")
		var d_p := global_position.distance_to(_player.global_position)
		if d_p < 1.85 and _attack_cooldown <= 0.0:
			_melee_attack_player(28, 6.0)
			return
		if not sees_player and Vector2(global_position.x - _target_pos.x, global_position.z - _target_pos.z).length() < 1.2:
			if _saw_player_recently > 0.0:
				_begin_room_peek_search(_known_room_name)
			else:
				state = State.PATROL
	elif state == State.SEARCH_UNDER:
		if _peek_idx >= _peek_targets.size():
			state = State.PATROL
			_play_anim("walk")
			return
		_current_peek_node = _peek_targets[_peek_idx]
		if not is_instance_valid(_current_peek_node):
			_peek_idx += 1
			return
		var spot_pos := _current_peek_node.global_position
		var dist_spot := Vector2(global_position.x - spot_pos.x, global_position.z - spot_pos.z).length()
		if dist_spot > 1.75:
			_move_toward_xz(spot_pos, 3.2, delta)
			_play_anim("walk")
		else:
			# Bend down and peek under this table/bed!
			velocity.x = 0.0
			velocity.z = 0.0
			_face_point(spot_pos, delta, 8.0)
			_play_anim("search")
			_state_timer -= delta
			# If player is hiding under THIS furniture while Shadow peeks -> spot & attack!
			if _player and Vector2(_player.global_position.x - spot_pos.x, _player.global_position.z - spot_pos.z).length() < 2.2:
				_melee_attack_player(30, 7.0)
				return
			if _state_timer <= 0.0:
				_peek_idx += 1
				_state_timer = 2.1
	else:
		# Normal patrol (if player hid beforehand, Shadow passes right by!)
		_advance_patrol(2.6, delta)
		_play_anim("walk")


func _begin_room_peek_search(room_name: String) -> void:
	_peek_targets.clear()
	for node in get_tree().get_nodes_in_group("hiding_spots"):
		if node is Node3D and get_room_for_pos(node.global_position) == room_name:
			_peek_targets.append(node)
	_peek_targets.sort_custom(func(a: Node3D, b: Node3D):
		return global_position.distance_squared_to(a.global_position) < global_position.distance_squared_to(b.global_position)
	)
	if _peek_targets.size() > 3:
		_peek_targets.resize(3)
	if _peek_targets.is_empty():
		state = State.PATROL
	else:
		_peek_idx = 0
		_state_timer = 2.1
		state = State.SEARCH_UNDER


# --- 3. FLOATING HEAD AI (Hovers, Chases on Sight, Charge-Bites with Knockback) ---
func _tick_floating_head(delta: float) -> void:
	var sees := _can_see_player()
	if sees and _player and not (_player.has_method("is_hidden_under_furniture") and bool(_player.call("is_hidden_under_furniture"))):
		state = State.CHASE
		_target_pos = _player.global_position
		_state_timer = 4.0
	elif state == State.CHASE:
		_state_timer -= delta
		if _state_timer <= 0.0:
			state = State.PATROL

	if state == State.CHASE and _player:
		_move_toward_xz(_target_pos, 5.8, delta)
		_play_anim("walk")
		var d := Vector2(global_position.x - _player.global_position.x, global_position.z - _player.global_position.z).length()
		if d < 1.65 and _attack_cooldown <= 0.0:
			_melee_attack_player(24, 11.5)
	else:
		_advance_patrol(2.8, delta)
		_play_anim("idle")


# --- 4. CLOCKWORK TRAP DUCK AI (Disguised as $2500 Loot -> Snaps & Hops for 10s) ---
func _tick_trap_duck(delta: float) -> void:
	if _duck_disguised:
		velocity.x = 0.0
		velocity.z = 0.0
		_play_anim("idle")
		return

	_duck_angry_timer -= delta
	if _duck_angry_timer <= 0.0:
		# Wind down back to disguised state
		_duck_disguised = true
		add_to_group("duck_loot")
		state = State.IDLE
		_play_anim("idle", true)
		velocity.x = 0.0
		velocity.z = 0.0
		return

	if _player:
		_move_toward_xz(_player.global_position, 5.2, delta)
		_play_anim("walk")
		if is_on_floor():
			velocity.y = 3.2
		var d := global_position.distance_to(_player.global_position)
		if d < 1.35 and _attack_cooldown <= 0.0:
			_melee_attack_player(16, 4.5)


func _melee_attack_player(dmg: int, knockback: float) -> void:
	state = State.ATTACK
	_state_timer = 0.60
	_attack_cooldown = 1.45
	_play_anim("attack", true)
	_play_sfx("monster_bite")
	if _player and _player.has_method("take_damage"):
		var dir := (_player.global_position - global_position)
		dir.y = 0.25
		if dir.length_squared() < 0.001:
			dir = Vector3.FORWARD
		_player.call("take_damage", dmg, dir.normalized() * knockback)


# --- STUN & KILL BY HEAVY LOOT HIT -> DROP $3000 ENERGY ORB ---
func on_hit_by_loot(item: LootItem, speed: float, hit_pos: Vector3) -> void:
	if state == State.DEAD or _hit_cooldown > 0.0:
		return
	var momentum := item.mass * speed
	if momentum < 9.5:
		return
	_hit_cooldown = 0.45

	if is_disguised_duck():
		_wake_trap_duck()

	var was_stunned := (state == State.STUNNED)
	var dmg := clampf(momentum * 2.2, 28.0, 85.0)
	hp -= dmg
	if not was_stunned and hp <= 0.0:
		hp = 15.0
	_play_sfx("monster_stun")

	if was_stunned or hp <= 0.0:
		_die_and_drop_orb(hit_pos)
	else:
		state = State.STUNNED
		_stun_timer = 4.5
		_play_anim("stun", true)
		var push := (global_position - item.global_position)
		push.y = 0.0
		if push.length_squared() > 0.001:
			velocity += push.normalized() * 3.5


func _die_and_drop_orb(pos: Vector3) -> void:
	state = State.DEAD
	_play_sfx("monster_death")
	NoiseSystem.emit_noise(global_position, 16.0, 0.75, "monster_death", false)

	var host := get_tree().current_scene.get_node_or_null("LootItems")
	if host == null:
		host = get_parent()

	var specs := LootItem.get_specs("energy_orb")
	var orb := LootItem.new()
	orb.name = "MonsterEnergyOrb"
	orb.item_kind = "energy_orb"
	orb.display_name = specs["name"]
	orb.base_value = specs["value"]
	orb.current_value = specs["value"]
	orb.mass = specs["mass"]
	orb.fragility = specs["fragility"]
	orb.is_fragile_glass = specs["glass"]
	orb.collider_height = specs["size"].y
	orb.position = global_position + Vector3(0.0, 0.55, 0.0)
	host.add_child(orb)

	var orb_scene := ResourceLoader.load("res://models/loot/energy_orb.glb") as PackedScene
	if orb_scene:
		var vis := orb_scene.instantiate() as Node3D
		orb.add_child(vis)

	var cs := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.17
	cs.shape = sph
	cs.position = Vector3(0.0, 0.16, 0.0)
	orb.add_child(cs)
	orb.apply_central_impulse(Vector3(randf_range(-1.2, 1.2), 3.6, randf_range(-1.2, 1.2)))

	queue_free()


# --- SENSING & STEERING HELPERS ---
func _can_see_player() -> bool:
	if monster_type == MonsterType.BLIND_HUNTER:
		return false
	if _player == null or not is_instance_valid(_player):
		return false
	var eye_from := global_position + Vector3(0.0, 1.45 if monster_type != MonsterType.TRAP_DUCK else 0.35, 0.0)
	var eye_to := _player.global_position + Vector3(0.0, 0.45, 0.0)
	var dist := eye_from.distance_to(eye_to)
	if dist > 17.5:
		return false
	var space := get_world_3d().direct_space_state
	if space == null:
		return false
	var params := PhysicsRayQueryParameters3D.create(eye_from, eye_to, 1 | 2 | 8)
	params.exclude = [get_rid()]
	var hit := space.intersect_ray(params)
	if hit.is_empty():
		return true
	return hit.get("collider") == _player


func _advance_patrol(spd: float, delta: float) -> void:
	if _patrol_points.is_empty():
		return
	var tgt := _patrol_points[_patrol_idx]
	_move_toward_xz(tgt, spd, delta)
	if Vector2(global_position.x - tgt.x, global_position.z - tgt.z).length() < 1.35:
		_patrol_idx = (_patrol_idx + 1) % _patrol_points.size()


func _move_toward_xz(target: Vector3, spd: float, delta: float) -> void:
	var to := Vector3(target.x - global_position.x, 0.0, target.z - global_position.z)
	if to.length_squared() < 0.04:
		velocity.x = lerpf(velocity.x, 0.0, clampf(delta * 8.0, 0.0, 1.0))
		velocity.z = lerpf(velocity.z, 0.0, clampf(delta * 8.0, 0.0, 1.0))
		return
	var dir := to.normalized()
	if is_on_wall():
		# Slight lateral slide around corners/furniture
		var side := Vector3(-dir.z, 0.0, dir.x)
		dir = (dir * 0.4 + side * 0.85).normalized()
	_face_point(global_position + dir, delta, 8.5)
	velocity.x = lerpf(velocity.x, dir.x * spd, clampf(delta * 7.5, 0.0, 1.0))
	velocity.z = lerpf(velocity.z, dir.z * spd, clampf(delta * 7.5, 0.0, 1.0))


func _face_point(pt: Vector3, delta: float, turn_speed: float) -> void:
	var d := Vector3(pt.x - global_position.x, 0.0, pt.z - global_position.z)
	if d.length_squared() < 0.001:
		return
	var desired_yaw := atan2(-d.x, -d.z)
	rotation.y = lerp_angle(rotation.y, desired_yaw, clampf(delta * turn_speed, 0.0, 1.0))
