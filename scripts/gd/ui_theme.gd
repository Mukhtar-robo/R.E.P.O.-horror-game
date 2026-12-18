class_name UITheme
extends RefCounted

const BG_DARK := Color(0.075, 0.085, 0.11, 1.0)
const BG_PANEL := Color(0.11, 0.125, 0.16, 1.0)
const BG_HEADER := Color(0.15, 0.17, 0.21, 1.0)
const BG_TRACK := Color(0.035, 0.04, 0.055, 1.0)

const BORDER_STEEL := Color(0.32, 0.36, 0.44, 1.0)
const ACCENT_AMBER := Color(0.96, 0.66, 0.14, 1.0)
const ACCENT_CYAN := Color(0.22, 0.85, 0.98, 1.0)
const ACCENT_GREEN := Color(0.22, 0.92, 0.44, 1.0)
const ACCENT_RED := Color(0.94, 0.22, 0.24, 1.0)
const TEXT_MAIN := Color(0.94, 0.96, 0.98, 1.0)
const TEXT_MUTED := Color(0.68, 0.74, 0.82, 1.0)


static func make_panel_box(bg: Color = BG_PANEL, border: Color = BORDER_STEEL, border_w: int = 3, pad_h: int = 12, pad_v: int = 10) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_w)
	sb.set_corner_radius_all(2)
	sb.content_margin_left = pad_h
	sb.content_margin_right = pad_h
	sb.content_margin_top = pad_v
	sb.content_margin_bottom = pad_v
	return sb


static func style_button(btn: Button, accent: Color = ACCENT_AMBER) -> void:
	var normal := make_panel_box(BG_HEADER, accent, 2, 16, 10)
	var hover := make_panel_box(Color(0.20, 0.23, 0.29, 1.0), accent.lightened(0.2), 3, 16, 10)
	var pressed := make_panel_box(accent.darkened(0.55), Color.WHITE, 3, 16, 10)
	var disabled := make_panel_box(Color(0.08, 0.09, 0.11, 1.0), Color(0.24, 0.26, 0.30, 1.0), 2, 16, 10)
	btn.add_theme_stylebox_override("normal", normal)
	btn.add_theme_stylebox_override("hover", hover)
	btn.add_theme_stylebox_override("pressed", pressed)
	btn.add_theme_stylebox_override("focus", hover)
	btn.add_theme_stylebox_override("disabled", disabled)
	btn.add_theme_color_override("font_color", TEXT_MAIN)
	btn.add_theme_color_override("font_hover_color", Color.WHITE)
	btn.add_theme_color_override("font_pressed_color", accent)
	btn.add_theme_color_override("font_disabled_color", Color(0.45, 0.48, 0.54, 1.0))


static func style_bar(bar: ProgressBar, fill_col: Color, border_col: Color = BORDER_STEEL) -> void:
	var bg := StyleBoxFlat.new()
	bg.bg_color = BG_TRACK
	bg.border_color = border_col
	bg.set_border_width_all(2)
	bg.set_corner_radius_all(1)
	var fill := StyleBoxFlat.new()
	fill.bg_color = fill_col
	fill.set_corner_radius_all(1)
	bar.add_theme_stylebox_override("background", bg)
	bar.add_theme_stylebox_override("fill", fill)


static func format_dollars(val: int) -> String:
	var neg := val < 0
	var s := str(absi(val))
	var out := ""
	var count := 0
	for i in range(s.length() - 1, -1, -1):
		if count > 0 and count % 3 == 0:
			out = " " + out
		out = s[i] + out
		count += 1
	return ("- $ " if neg else "$ ") + out
