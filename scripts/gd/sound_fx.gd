class_name SoundFX
extends Object

const MIX_RATE := 22050
static var _cache := {}


static func get_stream(key: String) -> AudioStreamWAV:
	if _cache.has(key):
		return _cache[key]
	var wav: AudioStreamWAV
	match key:
		"beam_loop":
			wav = _gen_beam_loop()
		"beam_grab":
			wav = _gen_chirp(0.14, 340.0, 780.0, 0.35)
		"beam_release":
			wav = _gen_chirp(0.12, 620.0, 240.0, 0.28)
		"impact_heavy":
			wav = _gen_impact_heavy()
		"impact_ceramic":
			wav = _gen_impact_ceramic()
		"shatter_glass":
			wav = _gen_shatter_glass()
		"cart_roll":
			wav = _gen_cart_roll_loop()
		"press_slam":
			wav = _gen_press_slam()
		"button_click":
			wav = _gen_button_click()
		"cash_chime":
			wav = _gen_cash_chime()
		"flashlight":
			wav = _gen_flashlight_click()
		"tumble":
			wav = _gen_tumble_whoosh()
		"shotgun_blast":
			wav = _gen_shotgun_blast()
		"monster_bite":
			wav = _gen_monster_bite()
		"monster_groan":
			wav = _gen_monster_groan()
		"duck_snap":
			wav = _gen_duck_snap()
		"monster_stun":
			wav = _gen_chirp(0.28, 320.0, 90.0, 0.50)
		"monster_death":
			wav = _gen_monster_death()
		"radio_music":
			wav = _gen_radio_loop()
		"medkit_heal":
			wav = _gen_cash_chime()
		"shock_zap":
			wav = _gen_shock_zap()
		"van_door":
			wav = _gen_press_slam()
		"bot_chirp":
			wav = _gen_bot_chirp()
		"shop_buy":
			wav = _gen_cash_chime()
		_:
			wav = _gen_chirp(0.08, 440.0, 440.0, 0.2)
	_cache[key] = wav
	return wav


static func _make_wav(samples: PackedFloat32Array, loop: bool = false) -> AudioStreamWAV:
	var pcm := PackedByteArray()
	pcm.resize(samples.size() * 2)
	for i in range(samples.size()):
		var v: int = clampi(int(samples[i] * 32767.0), -32768, 32767)
		pcm.encode_s16(i * 2, v)
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = MIX_RATE
	wav.stereo = false
	wav.data = pcm
	if loop:
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		wav.loop_end = samples.size()
	return wav


static func _gen_beam_loop() -> AudioStreamWAV:
	var dur := 1.0
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var lfo := 0.78 + 0.22 * sin(TAU * 6.0 * t)
		var s := sin(TAU * 110.0 * t) * 0.45 + sin(TAU * 220.0 * t) * 0.30 + sin(TAU * 330.0 * t + sin(TAU * 9.0 * t) * 0.6) * 0.20
		buf[i] = s * lfo * 0.22
	return _make_wav(buf, true)


static func _gen_chirp(dur: float, f0: float, f1: float, amp: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var phase := 0.0
	for i in range(n):
		var u := float(i) / float(n)
		var f := lerpf(f0, f1, u)
		phase += TAU * f / MIX_RATE
		var env := sin(PI * u)
		buf[i] = sin(phase) * env * amp
	return _make_wav(buf, false)


static func _gen_impact_heavy() -> AudioStreamWAV:
	var dur := 0.26
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 41
	for i in range(n):
		var t := float(i) / MIX_RATE
		var env := exp(-t * 18.0)
		var thud := sin(TAU * (120.0 * exp(-t * 10.0) + 45.0) * t) * 0.70
		var knock := rng.randf_range(-1.0, 1.0) * exp(-t * 45.0) * 0.45
		buf[i] = (thud + knock) * env * 0.55
	return _make_wav(buf, false)


static func _gen_impact_ceramic() -> AudioStreamWAV:
	var dur := 0.28
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 52
	for i in range(n):
		var t := float(i) / MIX_RATE
		var env := exp(-t * 16.0)
		var ping := (sin(TAU * 1380.0 * t) * 0.45 + sin(TAU * 2240.0 * t) * 0.35 + sin(TAU * 3190.0 * t) * 0.25)
		var crack := rng.randf_range(-1.0, 1.0) * exp(-t * 55.0) * 0.45
		buf[i] = (ping * env + crack) * 0.42
	return _make_wav(buf, false)


static func _gen_shatter_glass() -> AudioStreamWAV:
	var dur := 0.72
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 77
	var freqs := [1820.0, 2490.0, 3340.0, 4120.0, 5210.0]
	for i in range(n):
		var t := float(i) / MIX_RATE
		var burst := rng.randf_range(-1.0, 1.0) * exp(-t * 10.0) * 0.48
		var tinkle := 0.0
		for k in range(freqs.size()):
			var delay := float(k) * 0.045
			if t >= delay:
				var dt := t - delay
				tinkle += sin(TAU * freqs[k] * dt) * exp(-dt * 14.0) * 0.22
		buf[i] = clampf((burst + tinkle) * 0.55, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_cart_roll_loop() -> AudioStreamWAV:
	var dur := 0.6
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 93
	var lp := 0.0
	for i in range(n):
		var t := float(i) / MIX_RATE
		var raw := rng.randf_range(-1.0, 1.0)
		lp = lp * 0.86 + raw * 0.14
		var rattle := sin(TAU * 14.0 * t) * 0.35 + 0.65
		var rumble := sin(TAU * 54.0 * t) * 0.25
		buf[i] = (lp * 0.8 + rumble) * rattle * 0.35
	return _make_wav(buf, true)


static func _gen_press_slam() -> AudioStreamWAV:
	var dur := 1.45
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 108
	for i in range(n):
		var t := float(i) / MIX_RATE
		var out := 0.0
		if t < 0.55:
			# Hydraulic motor whine + rumble descending
			var u := t / 0.55
			out += sin(TAU * lerpf(90.0, 58.0, u) * t) * 0.35
			out += rng.randf_range(-1.0, 1.0) * 0.14
		else:
			# Heavy metallic impact slam + steam hiss
			var dt := t - 0.55
			out += sin(TAU * (85.0 * exp(-dt * 8.0) + 32.0) * dt) * exp(-dt * 5.0) * 0.85
			out += rng.randf_range(-1.0, 1.0) * exp(-dt * 3.8) * 0.45
		buf[i] = clampf(out * 0.60, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_button_click() -> AudioStreamWAV:
	var dur := 0.16
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var click := sin(TAU * 880.0 * t) * exp(-t * 28.0) * 0.45
		var beep := (sin(TAU * 1320.0 * t) if t > 0.04 else 0.0) * exp(-maxf(0.0, t - 0.04) * 20.0) * 0.35
		buf[i] = click + beep
	return _make_wav(buf, false)


static func _gen_cash_chime() -> AudioStreamWAV:
	var dur := 0.55
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var note1 := sin(TAU * 1046.5 * t) * exp(-t * 10.0) * 0.40
		var note2 := (sin(TAU * 1567.98 * (t - 0.10)) if t > 0.10 else 0.0) * exp(-maxf(0.0, t - 0.10) * 7.5) * 0.45
		buf[i] = note1 + note2
	return _make_wav(buf, false)


static func _gen_flashlight_click() -> AudioStreamWAV:
	var dur := 0.05
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 204
	for i in range(n):
		var t := float(i) / MIX_RATE
		buf[i] = (sin(TAU * 1900.0 * t) * 0.5 + rng.randf_range(-1.0, 1.0) * 0.5) * exp(-t * 85.0) * 0.45
	return _make_wav(buf, false)


static func _gen_tumble_whoosh() -> AudioStreamWAV:
	var dur := 0.28
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 307
	var lp := 0.0
	for i in range(n):
		var u := float(i) / float(n)
		lp = lp * 0.78 + rng.randf_range(-1.0, 1.0) * 0.22
		buf[i] = lp * sin(PI * u) * 0.55
	return _make_wav(buf, false)


static func _gen_shotgun_blast() -> AudioStreamWAV:
	var dur := 0.65
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 409
	for i in range(n):
		var t := float(i) / MIX_RATE
		var boom := sin(TAU * (150.0 * exp(-t * 14.0) + 38.0) * t) * exp(-t * 7.5) * 0.85
		var crack := rng.randf_range(-1.0, 1.0) * exp(-t * 6.5) * 0.75
		buf[i] = clampf((boom + crack) * 0.72, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_monster_bite() -> AudioStreamWAV:
	var dur := 0.25
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 512
	for i in range(n):
		var t := float(i) / MIX_RATE
		var snap := sin(TAU * lerpf(580.0, 120.0, minf(t * 6.0, 1.0)) * t) * exp(-t * 18.0) * 0.65
		var crunch := rng.randf_range(-1.0, 1.0) * exp(-t * 24.0) * 0.55
		buf[i] = clampf(snap + crunch, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_monster_groan() -> AudioStreamWAV:
	var dur := 0.55
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var u := float(i) / float(n)
		var f := lerpf(135.0, 88.0, u) + sin(TAU * 16.0 * t) * 8.0
		var s := sin(TAU * f * t) * 0.5 + sin(TAU * f * 1.5 * t) * 0.3
		buf[i] = s * sin(PI * u) * 0.45
	return _make_wav(buf, false)


static func _gen_duck_snap() -> AudioStreamWAV:
	var dur := 0.38
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 618
	for i in range(n):
		var t := float(i) / MIX_RATE
		var wind := sin(TAU * 920.0 * t) * (0.5 + 0.5 * sin(TAU * 24.0 * t)) * exp(-t * 6.0) * 0.35
		var quack := sin(TAU * lerpf(640.0, 410.0, minf(t * 5.0, 1.0)) * t) * exp(-t * 11.0) * 0.55
		var crack := rng.randf_range(-1.0, 1.0) * exp(-t * 36.0) * 0.50
		buf[i] = clampf(wind + quack + crack, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_monster_death() -> AudioStreamWAV:
	var dur := 0.50
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var u := float(i) / float(n)
		var pop := sin(TAU * lerpf(260.0, 920.0, u) * t) * exp(-t * 7.0) * 0.55
		var shimmer := sin(TAU * 1380.0 * t) * exp(-t * 8.0) * 0.25
		buf[i] = clampf(pop + shimmer, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_radio_loop() -> AudioStreamWAV:
	var dur := 1.6
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 777
	var notes := [392.0, 440.0, 523.25, 493.88, 392.0, 329.63, 392.0, 440.0]
	for i in range(n):
		var t := float(i) / MIX_RATE
		var step := int(floor(t / 0.2)) % notes.size()
		var local_t := fmod(t, 0.2)
		var tone := sin(TAU * notes[step] * t) * exp(-local_t * 6.0) * 0.26
		var crackle := rng.randf_range(-1.0, 1.0) * 0.08
		buf[i] = tone + crackle
	return _make_wav(buf, true)


static func _gen_shock_zap() -> AudioStreamWAV:
	var dur := 0.34
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 808
	for i in range(n):
		var t := float(i) / MIX_RATE
		var arc := sin(TAU * (120.0 + 950.0 * sin(t * 95.0)) * t) * exp(-t * 9.0) * 0.55
		var crack := rng.randf_range(-1.0, 1.0) * exp(-t * 14.0) * 0.52
		buf[i] = clampf(arc + crack, -0.95, 0.95)
	return _make_wav(buf, false)


static func _gen_bot_chirp() -> AudioStreamWAV:
	var dur := 0.22
	var n := int(dur * MIX_RATE)
	var buf := PackedFloat32Array()
	buf.resize(n)
	for i in range(n):
		var t := float(i) / MIX_RATE
		var f := lerpf(420.0, 760.0, minf(t / 0.11, 1.0)) if t < 0.11 else lerpf(760.0, 560.0, (t - 0.11) / 0.11)
		buf[i] = sin(TAU * f * t) * exp(-t * 7.0) * 0.34
	return _make_wav(buf, false)

