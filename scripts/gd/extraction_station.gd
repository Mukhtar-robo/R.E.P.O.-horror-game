class_name ExtractionStation
extends Node3D

signal extracted(amount: int, total_extracted: int)

var platform_node: Node3D
var press_node: Node3D
var button_node: Node3D
var display_node: Node3D

var zone_area: Area3D
var total_extracted: int = 0

var _items_on_pad: Array[LootItem] = []
var _last_displayed_sum: int = -1
var _is_pressing: bool = false
var _press_rest_y: float = 2.55
var _led_label: Label
var _sub_label: Label
var _audio: AudioStreamPlayer3D
var _press_audio: AudioStreamPlayer3D


func _ready() -> void:
	add_to_group("extraction_station")
	platform_node = get_node_or_null("Extraction_Platform")
	press_node = get_node_or_null("Extraction_Press")
	button_node = get_node_or_null("Extraction_Button")
	display_node = get_node_or_null("Extraction_Display")

	if press_node:
		_press_rest_y = press_node.position.y

	_setup_audio()
	_setup_zone_area()
	_setup_button_trigger()
	_setup_live_display()
	_update_display_sum(0)


func _setup_audio() -> void:
	_audio = AudioStreamPlayer3D.new()
	_audio.max_distance = 25.0
	add_child(_audio)

	_press_audio = AudioStreamPlayer3D.new()
	_press_audio.max_distance = 32.0
	if press_node:
		_press_audio.position = press_node.position
	add_child(_press_audio)


func _setup_zone_area() -> void:
	if platform_node == null:
		return
	zone_area = Area3D.new()
	zone_area.name = "ExtractionZone"
	zone_area.collision_layer = 0
	zone_area.collision_mask = 4
	zone_area.position = Vector3(0.0, 1.15, 0.0)

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(3.8, 2.0, 3.8)
	cs.shape = box
	zone_area.add_child(cs)
	platform_node.add_child(zone_area)

	zone_area.body_entered.connect(_on_zone_entered)
	zone_area.body_exited.connect(_on_zone_exited)


func _setup_button_trigger() -> void:
	if button_node == null:
		return
	var trig := StaticBody3D.new()
	trig.name = "ExtractionButtonTrigger"
	trig.collision_layer = 16
	trig.collision_mask = 0
	trig.add_to_group("extraction_button")
	trig.set_meta("station", self)

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.55, 1.35, 0.55)
	cs.shape = box
	cs.position = Vector3(0.0, 0.68, 0.0)
	trig.add_child(cs)
	button_node.add_child(trig)


func _setup_live_display() -> void:
	if display_node == null:
		return
	var svp := SubViewport.new()
	svp.name = "DisplayViewport"
	svp.size = Vector2i(640, 224)
	svp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	svp.transparent_bg = false
	display_node.add_child(svp)

	var bg := ColorRect.new()
	bg.color = Color(0.02, 0.05, 0.03, 1.0)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	svp.add_child(bg)

	var vbox := VBoxContainer.new()
	vbox.set_anchors_preset(Control.PRESET_FULL_RECT)
	vbox.alignment = BoxContainer.ALIGNMENT_CENTER
	svp.add_child(vbox)

	_sub_label = Label.new()
	_sub_label.text = "НА ПЛАТФОРМЕ:"
	_sub_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_sub_label.add_theme_font_size_override("font_size", 28)
	_sub_label.add_theme_color_override("font_color", Color(0.35, 0.85, 0.50))
	vbox.add_child(_sub_label)

	_led_label = Label.new()
	_led_label.text = "$ 0"
	_led_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_led_label.add_theme_font_size_override("font_size", 96)
	_led_label.add_theme_color_override("font_color", Color(0.22, 1.0, 0.45))
	vbox.add_child(_led_label)

	var quad := MeshInstance3D.new()
	quad.name = "LiveLEDScreen"
	var qm := QuadMesh.new()
	qm.size = Vector2(2.34, 0.75)
	quad.mesh = qm
	quad.position = Vector3(0.0, 0.48, 0.132)

	var mat := StandardMaterial3D.new()
	var vtex := svp.get_texture()
	mat.albedo_texture = vtex
	mat.emission_enabled = true
	mat.emission_texture = vtex
	mat.emission_energy_multiplier = 2.6
	mat.roughness = 0.25
	quad.material_override = mat
	display_node.add_child(quad)


func _on_zone_entered(body: Node) -> void:
	if body is LootItem:
		body.in_extraction_zone = true
		if body.item_kind != "money_bag" and not _items_on_pad.has(body):
			_items_on_pad.append(body)


func _on_zone_exited(body: Node) -> void:
	if body is LootItem:
		body.in_extraction_zone = false
		_items_on_pad.erase(body)


func _process(_delta: float) -> void:
	var pad_sum := 0
	for i in range(_items_on_pad.size() - 1, -1, -1):
		var it := _items_on_pad[i]
		if not is_instance_valid(it):
			_items_on_pad.remove_at(i)
			continue
		pad_sum += it.current_value

	if pad_sum != _last_displayed_sum and not _is_pressing:
		_update_display_sum(pad_sum)


func _format_dollars(val: int) -> String:
	var s := str(val)
	var out := ""
	var count := 0
	for idx in range(s.length() - 1, -1, -1):
		if count > 0 and count % 3 == 0:
			out = "," + out
		out = s[idx] + out
		count += 1
	return "$ " + out


func _update_display_sum(val: int) -> void:
	_last_displayed_sum = val
	if _led_label:
		_led_label.text = _format_dollars(val)


func get_pad_value() -> int:
	var s := 0
	for it in _items_on_pad:
		if is_instance_valid(it):
			s += it.current_value
	return s


func trigger_press() -> void:
	if _is_pressing or press_node == null or platform_node == null:
		return
	_is_pressing = true

	if button_node:
		_audio.position = button_node.position
	_audio.stream = SoundFX.get_stream("button_click")
	_audio.play()

	_press_audio.stream = SoundFX.get_stream("press_slam")
	_press_audio.play()

	if _sub_label:
		_sub_label.text = "ПЕРЕРАБОТКА..."

	var tw := create_tween()
	tw.tween_property(press_node, "position:y", platform_node.position.y + 0.22, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(_process_pad_loot)
	tw.tween_interval(0.32)
	tw.tween_property(press_node, "position:y", _press_rest_y, 0.65).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tw.tween_callback(_finish_press_cycle)


var _pending_bag_amount: int = 0


func _process_pad_loot() -> void:
	var batch_sum := 0
	for i in range(_items_on_pad.size() - 1, -1, -1):
		var it := _items_on_pad[i]
		if is_instance_valid(it):
			batch_sum += it.current_value
			it.queue_free()
		_items_on_pad.remove_at(i)

	# Burst of golden extraction sparks on platform
	_spawn_extract_sparks(platform_node.global_position + Vector3(0, 0.4, 0))
	_pending_bag_amount = batch_sum

	if batch_sum > 0:
		total_extracted += batch_sum
		if _led_label:
			_led_label.text = "+" + _format_dollars(batch_sum)
		_audio.position = platform_node.position + Vector3(0, 0.8, 0)
		_audio.stream = SoundFX.get_stream("cash_chime")
		_audio.play()
		extracted.emit(batch_sum, total_extracted)
	else:
		if _led_label:
			_led_label.text = "$ 0"


func _finish_press_cycle() -> void:
	if _pending_bag_amount > 0:
		_spawn_money_bag(_pending_bag_amount)
		_pending_bag_amount = 0
	_is_pressing = false
	if _sub_label:
		_sub_label.text = "НА ПЛАТФОРМЕ:"
	_last_displayed_sum = -1


func _spawn_extract_sparks(pos: Vector3) -> void:
	var pts := CPUParticles3D.new()
	pts.position = pos
	pts.emitting = true
	pts.one_shot = true
	pts.explosiveness = 1.0
	pts.amount = 32
	pts.lifetime = 0.65
	pts.direction = Vector3(0, 1, 0)
	pts.spread = 150.0
	pts.initial_velocity_min = 3.0
	pts.initial_velocity_max = 7.0
	pts.gravity = Vector3(0, -9.8, 0)

	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.05, 0.05, 0.05)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.3, 1.0, 0.5)
	mat.emission_enabled = true
	mat.emission = Color(0.25, 1.0, 0.45)
	mat.emission_energy_multiplier = 4.5
	mesh.material = mat
	pts.mesh = mesh
	add_child(pts)
	get_tree().create_timer(1.0).timeout.connect(func():
		if is_instance_valid(pts):
			pts.queue_free()
	)


func _spawn_money_bag(amount: int) -> void:
	var bag := LootItem.new()
	bag.name = "MoneyBag_%d" % amount
	bag.item_kind = "money_bag"
	bag.display_name = "Мешок с деньгами"
	bag.base_value = amount
	bag.current_value = amount
	bag.mass = 4.5
	bag.fragility = 0.0
	bag.is_fragile_glass = false
	bag.collider_height = 0.44
	bag.position = platform_node.position + Vector3(0.0, 0.25, 0.0)

	var cs := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.26
	cs.shape = sph
	cs.position = Vector3(0.0, 0.25, 0.0)
	bag.add_child(cs)

	# Visual canvas money pouch + gold tie + $ label
	var pouch := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.26
	sm.height = 0.42
	pouch.mesh = sm
	pouch.position = Vector3(0.0, 0.21, 0.0)
	var pmat := StandardMaterial3D.new()
	pmat.albedo_color = Color(0.72, 0.60, 0.36)
	pmat.roughness = 0.85
	pouch.material_override = pmat
	bag.add_child(pouch)

	var neck := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 0.15
	cm.bottom_radius = 0.07
	cm.height = 0.14
	neck.mesh = cm
	neck.position = Vector3(0.0, 0.42, 0.0)
	neck.material_override = pmat
	bag.add_child(neck)

	var tie := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.065
	tm.outer_radius = 0.095
	tie.mesh = tm
	tie.position = Vector3(0.0, 0.37, 0.0)
	var tmat := StandardMaterial3D.new()
	tmat.albedo_color = Color(0.92, 0.74, 0.18)
	tmat.metallic = 0.85
	tmat.roughness = 0.3
	tie.material_override = tmat
	bag.add_child(tie)

	var lbl := Label3D.new()
	lbl.text = _format_dollars(amount)
	lbl.position = Vector3(0.0, 0.68, 0.0)
	lbl.font_size = 56
	lbl.pixel_size = 0.005
	lbl.modulate = Color(0.28, 1.0, 0.45)
	lbl.outline_modulate = Color(0.02, 0.08, 0.03)
	lbl.outline_size = 10
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	bag.add_child(lbl)

	var host := get_parent() if get_parent() else get_tree().current_scene
	host.add_child(bag)
	bag.apply_central_impulse(Vector3(0.4, 5.5, 0.1))
