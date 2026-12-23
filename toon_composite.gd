# Toon composite: realistic background plate + hand-drawn figure shot on chroma-key green, matched like a VFX comp.
# Usage:
#   godot --headless -s toon_composite.gd -- <plate> <green_figure> <out.png> [key=value ...]
# Options (all optional):
#   height=0.55      figure height as a fraction of the plate height
#   x=0.5 y=0.95     where the figure's feet land (fractions of plate width/height)
#   light=-0.6       light direction along x (-1 = light from the left, shadow falls right; +1 the opposite)
#   shadow=0.55      contact-shadow strength (0..1)
#   grade=0.35       how far the figure's colours move toward the plate's average colour and brightness
#   wrap=0.35        light-wrap strength (plate light bleeding over the figure's edges)
#   grain=0.035      film-grain amount applied to the whole frame
#   flip=0           1 mirrors the figure
# Steps: chroma key with soft edge and green despill -> crop to the figure -> scale and place -> soft contact shadow
# (alpha squashed, offset away from the light, blurred, multiplied) -> colour grade toward the plate mean ->
# light wrap from a blurred plate at the edges -> one film-grain pass over everything.
extends SceneTree

func _opt(args: PackedStringArray, key: String, def: float) -> float:
	for a in args:
		if a.begins_with(key + "="):
			return float(a.split("=")[1])
	return def

func _blur(img: Image, factor: int) -> Image:
	var b := img.duplicate() as Image
	var w := img.get_width()
	var h := img.get_height()
	b.resize(max(1, w / factor), max(1, h / factor), Image.INTERPOLATE_BILINEAR)
	b.resize(w, h, Image.INTERPOLATE_CUBIC)
	return b

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() < 3:
		printerr("usage: <plate> <green_figure> <out.png> [key=value ...]")
		quit(1)
		return
	var plate := Image.load_from_file(a[0])
	var fig := Image.load_from_file(a[1])
	plate.convert(Image.FORMAT_RGBA8)
	fig.convert(Image.FORMAT_RGBA8)
	var H := _opt(a, "height", 0.55)
	var X := _opt(a, "x", 0.5)
	var Y := _opt(a, "y", 0.95)
	var L := _opt(a, "light", -0.6)
	var SH := _opt(a, "shadow", 0.55)
	var GR := _opt(a, "grade", 0.35)
	var WR := _opt(a, "wrap", 0.35)
	var GN := _opt(a, "grain", 0.035)
	var FLIP := _opt(a, "flip", 0.0) > 0.5

	# 1. chroma key + despill
	var fw := fig.get_width()
	var fh := fig.get_height()
	var minx := fw
	var miny := fh
	var maxx := 0
	var maxy := 0
	for yy in fh:
		for xx in fw:
			var c := fig.get_pixel(xx, yy)
			var g_dom := c.g - max(c.r, c.b)
			var alpha := clampf(1.0 - (g_dom - 0.08) / 0.22, 0.0, 1.0)
			if alpha < 1.0:
				c.g = min(c.g, max(c.r, c.b))  # despill
			c.a = alpha
			fig.set_pixel(xx, yy, c)
			if alpha > 0.5:
				minx = min(minx, xx)
				maxx = max(maxx, xx)
				miny = min(miny, yy)
				maxy = max(maxy, yy)
	if maxx <= minx or maxy <= miny:
		printerr("no figure found after keying")
		quit(1)
		return
	fig = fig.get_region(Rect2i(minx, miny, maxx - minx + 1, maxy - miny + 1))
	if FLIP:
		fig.flip_x()

	# 2. scale and place
	var pw := plate.get_width()
	var ph := plate.get_height()
	var th := int(ph * H)
	var tw := int(round(th * float(fig.get_width()) / float(fig.get_height())))
	fig.resize(tw, th, Image.INTERPOLATE_LANCZOS)
	var ox := int(pw * X - tw / 2.0)
	var oy := int(ph * Y - th)

	# plate statistics for grading
	var mean := Color(0, 0, 0)
	var n := 0
	for yy in range(0, ph, 4):
		for xx in range(0, pw, 4):
			var p := plate.get_pixel(xx, yy)
			mean.r += p.r
			mean.g += p.g
			mean.b += p.b
			n += 1
	mean.r /= n
	mean.g /= n
	mean.b /= n
	var mean_l := (mean.r + mean.g + mean.b) / 3.0

	# 3. contact shadow: squash the alpha to a ground ellipse, shift away from the light, blur, multiply
	var shadow := Image.create(pw, ph, false, Image.FORMAT_RGBA8)
	shadow.fill(Color(1, 1, 1, 1))
	var sh_h := int(th * 0.12)
	var shift := int(-L * tw * 0.35)
	for yy in sh_h:
		var src_y := int(float(yy) / sh_h * th)
		for xx in tw:
			var al := fig.get_pixel(xx, clampi(src_y, 0, th - 1)).a
			if al <= 0.01:
				continue
			var dx := ox + xx + int(shift * (1.0 - float(yy) / sh_h))
			var dy := oy + th - sh_h + yy
			if dx >= 0 and dx < pw and dy >= 0 and dy < ph:
				var v := 1.0 - SH * al
				shadow.set_pixel(dx, dy, Color(v, v, v, 1))
	shadow = _blur(shadow, 12)
	for yy in ph:
		for xx in pw:
			var s := shadow.get_pixel(xx, yy).r
			if s < 0.999:
				var p := plate.get_pixel(xx, yy)
				plate.set_pixel(xx, yy, Color(p.r * s, p.g * s, p.b * s, 1))

	# 4. grade + light wrap + over
	var plate_blur := _blur(plate, 16)
	var fig_alpha_blur := Image.create(tw, th, false, Image.FORMAT_RGBA8)
	for yy in th:
		for xx in tw:
			var al := fig.get_pixel(xx, yy).a
			fig_alpha_blur.set_pixel(xx, yy, Color(al, al, al, 1))
	fig_alpha_blur = _blur(fig_alpha_blur, 10)
	for yy in th:
		for xx in tw:
			var c := fig.get_pixel(xx, yy)
			if c.a <= 0.0:
				continue
			var px := ox + xx
			var py := oy + yy
			if px < 0 or px >= pw or py < 0 or py >= ph:
				continue
			var lum := (c.r + c.g + c.b) / 3.0
			# grade: tint toward the plate mean colour, and pull brightness toward the plate level
			var tint := Color(mean.r / max(mean_l, 0.01), mean.g / max(mean_l, 0.01), mean.b / max(mean_l, 0.01))
			var k := lerpf(1.0, mean_l / max(0.5, 0.0001), GR * 0.5)
			var r := lerpf(c.r, c.r * tint.r * k, GR)
			var g := lerpf(c.g, c.g * tint.g * k, GR)
			var b := lerpf(c.b, c.b * tint.b * k, GR)
			# light wrap: near the figure's edge, mix in the blurred plate light
			var edge := clampf(1.0 - fig_alpha_blur.get_pixel(xx, yy).r, 0.0, 1.0) * 2.0
			var bg := plate_blur.get_pixel(px, py)
			r = lerpf(r, max(r, bg.r), WR * edge)
			g = lerpf(g, max(g, bg.g), WR * edge)
			b = lerpf(b, max(b, bg.b), WR * edge)
			var base := plate.get_pixel(px, py)
			plate.set_pixel(px, py, Color(lerpf(base.r, r, c.a), lerpf(base.g, g, c.a), lerpf(base.b, b, c.a), 1))

	# 5. shared film grain
	var rng := RandomNumberGenerator.new()
	rng.seed = 19960412
	for yy in ph:
		for xx in pw:
			var p := plate.get_pixel(xx, yy)
			var nz := rng.randfn(0.0, GN)
			plate.set_pixel(xx, yy, Color(clampf(p.r + nz, 0, 1), clampf(p.g + nz, 0, 1), clampf(p.b + nz, 0, 1), 1))
	var err := plate.save_png(a[2])
	print("saved ", a[2], " ", pw, "x", ph, " figure ", tw, "x", th, " at ", ox, ",", oy, " err=", err)
	quit(err)
