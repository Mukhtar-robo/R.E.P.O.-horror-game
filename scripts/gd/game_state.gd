extends Node

signal stats_changed
signal quota_just_met

const QUOTAS := {
	1: 3000,
	2: 7000,
	3: 12000,
}

const SHOP_PRICES := {
	"beam": 650,
	"hp": 600,
	"speed": 600,
	"medkit": 350,
	"baton": 800,
}

var master_volume: float = 0.85
var mouse_sensitivity: float = 1.0

var current_level: int = 1
var team_bank: int = 0
var level_extracted: int = 0
var total_money_collected: int = 0
var items_broken: int = 0
var damage_cash_lost: int = 0

var beam_level: int = 0
var max_hp_bonus: int = 0
var speed_level: int = 0
var medkit_count: int = 0
var has_shock_baton: bool = false
var player_hp: int = 100

var discovered_rooms: Dictionary = {"Courtyard": true}
var _quota_announced: bool = false
var victory_reached: bool = false


func _ready() -> void:
	apply_audio_settings()


func apply_audio_settings() -> void:
	var bus := AudioServer.get_bus_index("Master")
	if bus >= 0:
		if master_volume <= 0.01:
			AudioServer.set_bus_mute(bus, true)
		else:
			AudioServer.set_bus_mute(bus, false)
			AudioServer.set_bus_volume_db(bus, linear_to_db(master_volume))


func get_quota(lvl: int = current_level) -> int:
	return int(QUOTAS.get(clampi(lvl, 1, 3), 12000))


func get_max_hp() -> int:
	return 100 + max_hp_bonus * 35


func is_quota_met() -> bool:
	return level_extracted >= get_quota()


func get_surplus() -> int:
	return maxi(0, level_extracted - get_quota())


func get_beam_lift_force() -> float:
	return 355.0 * (1.0 + 0.48 * float(beam_level))


func get_speed_multiplier() -> float:
	return 1.0 + 0.18 * float(speed_level)


func start_new_game() -> void:
	current_level = 1
	team_bank = 0
	level_extracted = 0
	total_money_collected = 0
	items_broken = 0
	damage_cash_lost = 0
	beam_level = 0
	max_hp_bonus = 0
	speed_level = 0
	medkit_count = 0
	has_shock_baton = false
	player_hp = 100
	victory_reached = false
	_quota_announced = false
	discovered_rooms = {"Courtyard": true}
	get_tree().paused = false
	get_tree().change_scene_to_file("res://scenes/mansion_lab.tscn")


func restart_current_level() -> void:
	level_extracted = 0
	_quota_announced = false
	player_hp = get_max_hp()
	discovered_rooms = {"Courtyard": true}
	get_tree().paused = false
	get_tree().change_scene_to_file("res://scenes/mansion_lab.tscn")


func start_next_level() -> void:
	current_level = clampi(current_level + 1, 1, 3)
	level_extracted = 0
	_quota_announced = false
	player_hp = clampi(player_hp, 45, get_max_hp())
	discovered_rooms = {"Courtyard": true}
	get_tree().paused = false
	get_tree().change_scene_to_file("res://scenes/mansion_lab.tscn")


func record_extraction(amount: int) -> void:
	var was_met := is_quota_met()
	level_extracted += amount
	total_money_collected += amount
	stats_changed.emit()
	if not was_met and is_quota_met() and not _quota_announced:
		_quota_announced = true
		quota_just_met.emit()


func record_item_damage(lost: int, shattered: bool) -> void:
	if lost > 0:
		damage_cash_lost += lost
	if shattered:
		items_broken += 1
	stats_changed.emit()


func mark_room_discovered(room_id: String) -> void:
	if room_id != "" and not discovered_rooms.has(room_id):
		discovered_rooms[room_id] = true


func complete_level_and_evacuate() -> void:
	var surplus := get_surplus()
	team_bank += surplus
	if current_level >= 3:
		victory_reached = true
		# Player script shows victory screen overlay cleanly; fallback if needed
	else:
		get_tree().paused = false
		get_tree().change_scene_to_file("res://scenes/shop_bunker.tscn")


func buy_item(kind: String) -> bool:
	var price := int(SHOP_PRICES.get(kind, 999999))
	if team_bank < price:
		return false
	match kind:
		"beam":
			beam_level += 1
		"hp":
			max_hp_bonus += 1
			player_hp = get_max_hp()
		"speed":
			speed_level += 1
		"medkit":
			medkit_count += 1
		"baton":
			if has_shock_baton:
				return false
			has_shock_baton = true
		_:
			return false
	team_bank -= price
	stats_changed.emit()
	return true
