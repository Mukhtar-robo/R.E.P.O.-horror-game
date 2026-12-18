class_name NoiseSystem
extends Object

# Ring buffer of recent world noise events: {pos, radius, loudness, time, tag}
static var _events: Array[Dictionary] = []
static var player_noise_level: float = 0.0
static var player_noise_radius: float = 0.0
static var _last_player_emit_ms: int = 0


static func emit_noise(world_pos: Vector3, radius: float, loudness: float, tag: String = "generic", from_player: bool = false) -> void:
	var now := Time.get_ticks_msec()
	_events.append({
		"pos": world_pos,
		"radius": radius,
		"loudness": clampf(loudness, 0.05, 1.0),
		"time": now,
		"tag": tag,
	})
	if _events.size() > 48:
		_events.pop_front()

	if from_player:
		player_noise_level = maxf(player_noise_level, clampf(loudness, 0.0, 1.0))
		player_noise_radius = maxf(player_noise_radius, radius)
		_last_player_emit_ms = now


static func tick_player_noise(delta: float) -> void:
	var elapsed := (Time.get_ticks_msec() - _last_player_emit_ms) * 0.001
	if elapsed > 0.18:
		player_noise_level = move_toward(player_noise_level, 0.0, delta * 1.45)
		player_noise_radius = move_toward(player_noise_radius, 0.0, delta * 18.0)


static func get_best_noise_for_listener(listener_pos: Vector3, max_age_sec: float = 2.5, hearing_mult: float = 1.0) -> Dictionary:
	var now := Time.get_ticks_msec()
	var best := {}
	var best_score := 0.0
	for i in range(_events.size() - 1, -1, -1):
		var ev: Dictionary = _events[i]
		var age := (now - int(ev["time"])) * 0.001
		if age > max_age_sec:
			continue
		var dist := listener_pos.distance_to(ev["pos"])
		var eff_radius := float(ev["radius"]) * hearing_mult
		if dist <= eff_radius:
			var score := float(ev["loudness"]) * (1.0 - dist / maxf(eff_radius, 0.1)) * (1.0 - age / max_age_sec)
			if score > best_score:
				best_score = score
				best = ev
	return best
