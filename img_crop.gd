# Crop (and optionally resize) one image with headless Godot, no Pillow needed.
# Usage:
#   godot --headless -s img_crop.gd -- <in> <out.png|out.jpg> <ratio_w:ratio_h> [anchor] [out_width]
#   anchor: top (default), center or bottom. Keeps the full width when the image is taller than the ratio,
#   the full height when it is wider. Example (3:4 avatar with the head kept):
#   godot --headless -s img_crop.gd -- portrait.webp portrait_3x4.png 3:4 top 900
extends SceneTree

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() < 3:
		printerr("usage: <in> <out> <ratio_w:ratio_h> [top|center|bottom] [out_width]")
		quit(1)
		return
	var img := Image.load_from_file(a[0])
	if img == null or img.is_empty():
		printerr("cannot load ", a[0])
		quit(1)
		return
	var r := a[2].split(":")
	var rw := float(r[0])
	var rh := float(r[1])
	var anchor := a[3] if a.size() > 3 else "top"
	var w := img.get_width()
	var h := img.get_height()
	var cw := w
	var ch := int(round(w * rh / rw))
	if ch > h:
		ch = h
		cw = int(round(h * rw / rh))
	var x := int((w - cw) / 2)
	var y := 0
	if anchor == "center":
		y = int((h - ch) / 2)
	elif anchor == "bottom":
		y = h - ch
	var out := img.get_region(Rect2i(x, y, cw, ch))
	if a.size() > 4:
		var ow := int(a[4])
		out.resize(ow, int(round(ow * float(ch) / float(cw))), Image.INTERPOLATE_LANCZOS)
	var err: int
	if a[1].to_lower().ends_with(".jpg") or a[1].to_lower().ends_with(".jpeg"):
		err = out.save_jpg(a[1], 0.92)
	else:
		err = out.save_png(a[1])
	print("saved ", a[1], " ", out.get_width(), "x", out.get_height(), " from ", w, "x", h, " err=", err)
	quit(err)
